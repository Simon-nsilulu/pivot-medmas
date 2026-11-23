"""Study 3: application of failure criterion v1.1 to the test set (to be run ONCE only, after freezing).

  python etude3.py --gel sorties/etalonnage/gel.json --test sorties/test [--decalage sorties/decalage]
No model call: everything is evaluated on the trees already computed. Writes <test>/etude3.md and <test>/etude3.json."""
import argparse, hashlib, json, os, sys
import numpy as np

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from sma.evaluation import charger, matrice, wilson, pct, bootstrap_apparie, mcnemar_exact, holm
from sma import controle as ct, politique as po


def reconstruire(gel):
    par = {k: {"p": po.ModeleP.importer(v["p"]), "rho": v["rho"], "q": v["q"], "beta": v["beta"]} for k, v in gel["parametres_V"].items()}
    a9 = ct.A9()
    from sklearn.linear_model import LogisticRegression
    m = LogisticRegression(); m.classes_ = np.array([0, 1]); m.coef_ = np.array([gel["A9"]["coef"]]); m.intercept_ = np.array([gel["A9"]["intercept"]])
    a9.cles, a9.m = gel["A9"]["cles"], m
    return par, a9, po.ModeleP.importer(gel["C_risque"]["modele"])


def scores_finaux(recs, decider, a9):
    """(A9 reliability score of the final answer, correct?) for each case under the policy."""
    out = []
    for r in recs:
        fin, _, ch = po.suivre(r, decider)
        br = r["branches"][f"a2={ch[0]}"]
        opts = [chr(65 + i) for i in range(r["n_options"])]
        s = 0.0 if fin is None else a9.probas(ct.lignes_options(opts, br["panel"], br["arbitre"], fin, br.get("v7") if ch[1] else None))[opts.index(fin)]
        out.append((s, int(fin == r["reponse_ref"])))
    return out


def risque_couverture(paires, couvertures=(0.1, 0.2, 0.4, 0.6, 0.8, 1.0)):
    """Exploratory (added 23.11.2026 after calibration, before the test): accuracy on the share c of cases with the
    highest reliability score, for several coverages c. Needs no target error rate."""
    tri = sorted(paires, key=lambda x: -x[0])
    res = {}
    for c in couvertures:
        k = max(1, int(round(c * len(tri))))
        res[c] = (k, sum(j for _, j in tri[:k]) / k)
    return res


def renvoi(recs, decider, a9, seuil):
    garde, justes = 0, 0
    for r in recs:
        fin, _, ch = po.suivre(r, decider)
        br = r["branches"][f"a2={ch[0]}"]
        opts = [chr(65 + i) for i in range(r["n_options"])]
        s = 0.0 if fin is None else a9.probas(ct.lignes_options(opts, br["panel"], br["arbitre"], fin, br.get("v7") if ch[1] else None))[opts.index(fin)]
        if s >= seuil:
            garde += 1; justes += int(fin == r["reponse_ref"])
    return garde, justes


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--gel", required=True)
    p.add_argument("--test", required=True)
    p.add_argument("--decalage", default=None)
    a = p.parse_args()
    attendu = open(a.gel.replace("gel.json", "gel.sha256")).read().split()[0]
    vrai = hashlib.sha256(open(a.gel, "rb").read()).hexdigest()
    if attendu != vrai:
        raise SystemExit("gel.json was modified after freezing: stopping.")
    gel = json.load(open(a.gel, encoding="utf-8"))
    changes = [f for f, h in gel["empreintes_code_consignes"].items()
               if not os.path.exists(os.path.join(RACINE, f)) or hashlib.sha256(open(os.path.join(RACINE, f), "rb").read()).hexdigest() != h]
    par, a9, risque = reconstruire(gel)
    recs, _ = charger(a.test)
    recs = [r for r in recs if "a2=1" in r.get("branches", {})]
    n = len(recs)
    L = ["# Study 3 — result on the test set (criterion v1.1)", "", f"gel.json SHA-256: `{vrai}`; test cases: {n}.", ""]
    if changes:
        L += [f"**WARNING: files modified since freezing: {', '.join(changes)}. To be declared in the paper.**", ""]
    s6 = np.array([int(r["branches"]["a2=0"]["decision_base"] == r["reponse_ref"]) for r in recs])
    res = {"n": n, "fichiers_modifies": changes, "comparaisons": {}}

    def politiques(B):
        lam = gel["lambdas"][f"B={B}|sans=rien"]
        pts = gel["C_fixe"]["point"]
        return {"S7 (V)": po.politique_v(par, lam),
                "C-fixe": po.politique_fixe(pts, part=min(1.0, B)),
                "C-risque": po.politique_risque(po.allocation_risque(recs, risque, B, gel["C_risque"]["ordre_points"]))}

    for B in (gel["budget_principal"], gel["budget_secondaire"]):
        R = {nom: po.evaluer(recs, d) for nom, d in politiques(B).items()}
        L += [f"## Budget B = {B} {'(primary analysis)' if B == gel['budget_principal'] else '(secondary analysis)'}", "",
              "| Policy | Accuracy | 95% CI | Verifications / case | Deviation from budget | Correct answers broken |", "|---|---|---|---|---|---|"]
        for nom, (x, nb, _) in [("S6 (no verification)", (s6, np.zeros(n), None))] + list(R.items()):
            e, lo, hi = wilson(x.sum(), n)
            ab = ((s6 == 1) & (x == 0)).sum() / max(1, s6.sum())
            L.append(f"| {nom} | {pct(e)}% | {pct(lo)}–{pct(hi)} | {nb.mean():.3f} | {pct(nb.mean() / B - 1) if B else '—'}% | {pct(ab)}% |")
        xv = R["S7 (V)"][0]
        comps = ["C-fixe", "C-risque"]
        pv, D, mc = [], {}, {}
        for c in comps:
            d = bootstrap_apparie(xv, R[c][0])
            D[c] = d
            pv.append(float((d <= 0).mean()))
            m = mcnemar_exact(xv, R[c][0])
            mc[c] = m
        p_holm = holm(pv)
        p_mc_holm = holm([mc[c]["p_unilateral"] for c in comps])
        ordre = sorted(range(2), key=lambda i: pv[i])
        L += ["", "| Comparison | D = S7 − C | Lower bound (Holm) | McNemar b / c | One-sided p (Holm) | Discordant | Broken S7 − C-fixe |", "|---|---|---|---|---|---|---|"]
        ab_v = ((s6 == 1) & (xv == 0)).sum() / max(1, s6.sum())
        ab_f = ((s6 == 1) & (R["C-fixe"][0] == 0)).sum() / max(1, s6.sum())
        verdicts = {}
        for rang, i in enumerate(ordre):
            c = comps[i]
            niveau = 0.05 / (2 - rang)                       # Holm: alpha/2 then alpha
            borne = float(np.quantile(D[c], niveau))
            disc = mc[c]["x_seul"] + mc[c]["y_seul"]
            ok_a = borne > 0
            ok_b = mc[c]["x_seul"] > mc[c]["y_seul"] and p_mc_holm[i] < 0.05
            verdicts[c] = {"D": float(xv.mean() - R[c][0].mean()), "borne_inf": borne, "niveau": niveau, "p_boot_holm": p_holm[i],
                           "mcnemar": mc[c], "p_mcnemar_holm": p_mc_holm[i], "discordants": disc, "a": ok_a, "b": ok_b,
                           "non_concluant": disc < 20}
            L.append(f"| S7 vs {c} | {pct(verdicts[c]['D'])} pts | {pct(borne)} (level {niveau:.3f}) | {mc[c]['x_seul']} / {mc[c]['y_seul']} | {p_mc_holm[i]:.4f} | {disc} | {pct(ab_v - ab_f)} pts |")
        ok_c = (ab_v - ab_f) <= 0.02
        budget_ok = abs(R["S7 (V)"][1].mean() - B) <= 0.05 * B
        if B == gel["budget_principal"]:
            if any(v["non_concluant"] for v in verdicts.values()):
                verdict = "INCONCLUSIVE (fewer than 20 discordant questions for at least one comparison, point 8)"
            elif all(v["a"] and v["b"] for v in verdicts.values()) and ok_c:
                verdict = "SUCCESS: conditions (a), (b) and (c) are all met"
            else:
                manque = [f"({k})" for k, ok in (("a", all(v["a"] for v in verdicts.values())), ("b", all(v["b"] for v in verdicts.values())), ("c", ok_c)) if not ok]
                verdict = "FAILURE: algorithmic contribution not demonstrated; unmet condition(s): " + ", ".join(manque)
            L += ["", f"**Verdict (points 6-8 of the criterion): {verdict}.**",
                  f"S7 budget: {R['S7 (V)'][1].mean():.3f} verification(s) per case ({'within' if budget_ok else 'OUTSIDE'} the ±5% tolerance).", ""]
            res["verdict"] = verdict
            res["budget_ok"] = bool(budget_ok)
        res["comparaisons"][f"B={B}"] = {c: {k: (v if not isinstance(v, (np.floating, np.bool_)) else v.item()) for k, v in verdicts[c].items()} for c in verdicts}
        res["comparaisons"][f"B={B}"]["abimees_S7_moins_Cfixe"] = float(ab_v - ab_f)

    # ablations of V (secondary, not confirmatory)
    B = gel["budget_principal"]
    L += ["## Ablations of V (exploratory)", "", "| Variant | Accuracy | Verifications / case |", "|---|---|---|"]
    for sans in ((), ("rho",), ("q",), ("beta",)):
        lam = gel["lambdas"][f"B={B}|sans={'+'.join(sans) or 'rien'}"]
        x, nb, _ = po.evaluer(recs, po.politique_v(par, lam, sans))
        L.append(f"| V {'without ' + sans[0] if sans else 'full'} | {pct(x.mean())}% | {nb.mean():.3f} |")
    # reference configurations
    M = matrice(recs)
    L += ["", "## Reference configurations on the test set", "", "| Configuration | Accuracy | 95% CI |", "|---|---|---|"]
    for k in [k for k in M if not k.startswith("chemin_")]:
        e, lo, hi = wilson(M[k].sum(), n)
        L.append(f"| {k} | {pct(e)}% | {pct(lo)}–{pct(hi)} |")
    # S8: referral to the physician
    lam = gel["lambdas"][f"B={B}|sans=rien"]
    seuil = gel["A10"]["seuil_renvoi"]
    L += ["", f"## S8: referral to the physician (frozen threshold {seuil:.3f}, target error rate <= {pct(gel['A10']['taux_erreur_max'])}%)", "",
          "| Set | Cases | Referred | Error on retained cases | 95% upper bound | Shift alert |", "|---|---|---|---|---|---|"]
    jeux = [("Main test set", recs)]
    if a.decalage:
        rd, _ = charger(a.decalage)
        jeux.append(("Shift set", [r for r in rd if "a2=1" in r.get("branches", {})]))
    res["S8"] = {}
    for nom, R_ in jeux:
        g, j = renvoi(R_, po.politique_v(par, lam), a9, seuil)
        unan = float(np.mean([r["branches"]["a2=0"]["conflit"] != "REPONSE" for r in R_]))
        al = ct.alerte_decalage(gel["A10"]["taux_unanimite_etalonnage"], gel["A10"]["n_etalonnage"], unan, len(R_))
        err = (g - j) / g if g else float("nan")
        L.append(f"| {nom} | {len(R_)} | {pct(1 - g / len(R_))}% | {pct(err)}% | {pct(ct.borne_sup_cp(g - j, g))}% | {'YES' if al['alerte'] else 'no'} (z = {al['z']:.1f}) |")
        res["S8"][nom] = {"n": len(R_), "gardes": g, "justes_gardes": j, "alerte": al}
    # exploratory risk-coverage curve (the frozen target of 10% error may be unattainable on a hard benchmark)
    L += ["", "### Risk-coverage (exploratory, added after calibration and before the test)", "",
          "Accuracy on the cases with the highest reliability score (A9), keeping a share c of the cases.", "",
          "| Set | " + " | ".join(f"c = {int(c * 100)}%" for c in (0.1, 0.2, 0.4, 0.6, 0.8, 1.0)) + " |", "|---|" + "---|" * 6]
    res["risque_couverture"] = {}
    for nom, R_ in jeux:
        rc = risque_couverture(scores_finaux(R_, po.politique_v(par, lam), a9))
        L.append(f"| {nom} | " + " | ".join(f"{pct(v[1])}% (n={v[0]})" for v in rc.values()) + " |")
        res["risque_couverture"][nom] = {str(c): v for c, v in rc.items()}
    open(os.path.join(a.test, "etude3.md"), "w", encoding="utf-8").write("\n".join(L))
    json.dump(res, open(os.path.join(a.test, "etude3.json"), "w"), indent=1, default=str)
    print("\n".join(L))


if __name__ == "__main__":
    main()
