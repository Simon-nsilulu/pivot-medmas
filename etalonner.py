"""Calibration: estimates all parameters on the calibration set and freezes them in gel.json (criterion v1.1, point 5).

  python etalonner.py --sortie sorties/etalonnage --budget 1.0
Prerequisites: lancer.py (configs including 'arbre'), then rejeu.py --v_a2, then etude1.py on the same folder.
Produces: <sortie>/gel.json and <sortie>/gel.sha256. After this, do not modify the code, the prompts or the config."""
import argparse, datetime, glob, hashlib, json, os, sys
import numpy as np

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from sma.evaluation import charger
from sma import controle as ct, politique as po


def sha_fichier(f):
    return hashlib.sha256(open(f, "rb").read()).hexdigest()


def exemples_a9(recs):
    ex = []
    for r in recs:
        for b in ("a2=0", "a2=1"):
            br = r["branches"].get(b)
            if not br or br.get("identique_a2=0") or br["decision_base"] is None:
                continue
            opts = [chr(65 + i) for i in range(r["n_options"])]
            j = opts.index(r["reponse_ref"])
            ex.append((ct.lignes_options(opts, br["panel"], br["arbitre"], br["decision_base"]), j))
            v7 = br.get("v7")
            if v7 and v7.get("answer"):
                ex.append((ct.lignes_options(opts, br["panel"], br["arbitre"], v7["answer"], v7), j))
    return ex


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sortie", required=True)
    p.add_argument("--budget", type=float, default=1.0)
    p.add_argument("--budget_secondaire", type=float, default=0.5)
    p.add_argument("--taux_erreur_max", type=float, default=0.10, help="for referral to the physician (A10, S8)")
    a = p.parse_args()
    recs, journal = charger(a.sortie)
    recs = [r for r in recs if "a2=1" in r.get("branches", {})]
    e1 = json.load(open(os.path.join(a.sortie, "etude1.json")))
    print(f"{len(recs)} calibration cases with a tree")
    juste = lambda x, r: int(x == r["reponse_ref"])

    # --- p_k models
    cles2 = sorted(ct.signaux_a2(recs[0]["branches"]["a2=0"]))
    X2 = [po._x(ct.signaux_a2(r["branches"]["a2=0"]), cles2) for r in recs]
    y2 = [int(bool(r["v_a2"].get("substantielle"))) for r in recs]     # proxy label: V_A2 deleted a fact or changed a negation or a value
    cles7 = sorted(ct.signaux_a7(recs[0]["branches"]["a2=0"]))
    X7, y7, X10, y10 = [], [], [], []
    cles10 = sorted(ct.signaux_a10(recs[0]["branches"]["a2=0"], False, None))
    for r in recs:
        for b in ("a2=0", "a2=1"):
            br = r["branches"][b]
            if br["decision_base"] is None:
                continue
            X7.append(po._x(ct.signaux_a7(br), cles7)); y7.append(1 - juste(br["decision_base"], r))
            for a7 in (0, 1):
                dec = br["finales"][f"a7={a7}"]["a10=0"]
                X10.append(po._x(ct.signaux_a10(br, bool(a7), br.get("v7")), cles10)); y10.append(1 - juste(dec, r))
    P = {"A2": po.ModeleP(cles2).ajuster(X2, y2), "A7": po.ModeleP(cles7).ajuster(X7, y7), "A10": po.ModeleP(cles10).ajuster(X10, y10)}

    # --- q and beta on the tree (each verification alone, starting from path 000)
    def qb(chemin_avant, chemin_apres):
        av = np.array([juste(r["branches"][f"a2={chemin_avant[0]}"]["finales"][f"a7={chemin_avant[1]}"][f"a10={chemin_avant[2]}"], r) for r in recs])
        ap = np.array([juste(r["branches"][f"a2={chemin_apres[0]}"]["finales"][f"a7={chemin_apres[1]}"][f"a10={chemin_apres[2]}"], r) for r in recs])
        q = ((av == 0) & (ap == 1)).sum() / max(1, (av == 0).sum())
        b = ((av == 1) & (ap == 0)).sum() / max(1, (av == 1).sum())
        return float(q), float(b), float(ap.mean())
    q7, b7, acc7 = qb((0, 0, 0), (0, 1, 0))
    q10, b10, acc10 = qb((0, 0, 0), (0, 0, 1))
    _, b2, acc2 = qb((0, 0, 0), (1, 0, 0))
    par = {"A2": {"p": P["A2"], "rho": e1.get("rho_A2", 0.0), "q": e1.get("q_A2", 0.0), "beta": b2},
           "A7": {"p": P["A7"], "rho": 1.0, "q": q7, "beta": b7},
           "A10": {"p": P["A10"], "rho": 1.0, "q": q10, "beta": b10}}

    # --- C-fixe: best single point on calibration
    acc_fixe = {"A2": acc2, "A7": acc7, "A10": acc10}
    k_star = max(acc_fixe, key=acc_fixe.get)
    ordre_points = sorted(acc_fixe, key=lambda k: -acc_fixe[k])

    # --- C-risque: logistic regression of the S6 error risk on the signals available at A7 (branch a2=0)
    Xr = [po._x(ct.signaux_a7(r["branches"]["a2=0"]), cles7) for r in recs]
    yr = [1 - juste(r["branches"]["a2=0"]["decision_base"], r) for r in recs]
    risque = po.ModeleP(cles7).ajuster(Xr, yr)

    # --- lambda for each budget and each ablation
    lambdas = {}
    for B in (a.budget, a.budget_secondaire):
        for sans in ((), ("rho",), ("q",), ("beta",)):
            lambdas[f"B={B}|sans={'+'.join(sans) or 'rien'}"] = po.regler_lambda(recs, par, B, sans)

    # --- A9 (reliability score) and referral threshold (A10, S8)
    a9 = ct.A9().ajuster(exemples_a9(recs))
    lam = lambdas[f"B={a.budget}|sans=rien"]
    scores, justes = [], []
    for r in recs:
        fin, _, ch = po.suivre(r, po.politique_v(par, lam))
        br = r["branches"][f"a2={ch[0]}"]
        opts = [chr(65 + i) for i in range(r["n_options"])]
        if fin is None:
            scores.append(0.0); justes.append(0); continue
        L = ct.lignes_options(opts, br["panel"], br["arbitre"], fin, br.get("v7") if ch[1] else None)
        scores.append(a9.probas(L)[opts.index(fin)]); justes.append(juste(fin, r))
    seuil = ct.seuil_renvoi(scores, justes, a.taux_erreur_max)
    unan = float(np.mean([r["branches"]["a2=0"]["conflit"] != "REPONSE" for r in recs]))

    # --- hashes of everything that must stay frozen
    empreintes = {os.path.relpath(f, RACINE): sha_fichier(f) for f in sorted(glob.glob(os.path.join(RACINE, "prompts", "*.txt"))
                  + glob.glob(os.path.join(RACINE, "sma", "*.py")) + [os.path.join(RACINE, "config", "modeles.json")]
                  + glob.glob(os.path.join(RACINE, "*.py")))}
    servis = sorted({(j["role_modele"], j["modele_demande"], j.get("modele_servi") or "") for j in journal if not j["depuis_cache"]})
    gel = {"date": datetime.datetime.now().isoformat(timespec="seconds"), "critere": "Critere_echec_preenregistre_v1.1.md",
           "critere_sha256": sha_fichier(os.path.join(RACINE, "Critere_echec_preenregistre_v1.1.md")),
           "n_etalonnage": len(recs), "modeles": json.load(open(os.path.join(RACINE, "config", "modeles.json"))),
           "modeles_servis_etalonnage": servis, "empreintes_code_consignes": empreintes,
           "budget_principal": a.budget, "budget_secondaire": a.budget_secondaire,
           "parametres_V": {k: {"p": v["p"].exporter(), "rho": v["rho"], "q": v["q"], "beta": v["beta"]} for k, v in par.items()},
           "lambdas": lambdas,
           "C_fixe": {"point": k_star, "exactitudes_etalonnage": acc_fixe,
                      "definition": "always verify at point k* (best accuracy of a single point on calibration); if B < 1, on a random share B of the cases (seed 2026)"},
           "C_risque": {"modele": risque.exporter(), "ordre_points": ordre_points,
                        "definition": "cases ranked by predicted risk (logistic regression, signals available at A7, branch without verification); up to 3 verifications per case in the order ordre_points, until N x B verifications are used"},
           "A9": {"cles": a9.cles, "coef": a9.m.coef_[0].tolist(), "intercept": float(a9.m.intercept_[0])},
           "A10": {"seuil_renvoi": seuil, "taux_erreur_max": a.taux_erreur_max, "taux_unanimite_etalonnage": unan, "n_etalonnage": len(recs)},
           "interpretation_critere": {
               "a": "one-sided bootstrap lower bounds (10,000 resamples, seed 2026), Holm levels over the 2 comparisons (alpha 0.05)",
               "b": "b > c AND Holm-adjusted exact one-sided McNemar p < 0.05 (strict reading of 'points in the same direction')",
               "c": "broken = cases correct under S6 (no verification) that became wrong; share of the cases correct under S6",
               "budget": "mean number of verifications per case on the test set, tolerance +/- 5% around B"},
           "beta_formule": "gain = p*rho*q - (1-p)*beta - lambda*c (the 02.11 document wrote (1-p)*beta*q; here beta is directly P(correct -> wrong | verification), hence no q)"}
    f = os.path.join(a.sortie, "gel.json")
    json.dump(gel, open(f, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    h = sha_fichier(f)
    open(os.path.join(a.sortie, "gel.sha256"), "w").write(h + "  gel.json\n")
    print(json.dumps({k: gel[k] for k in ("C_fixe", "lambdas", "A10")}, indent=1, ensure_ascii=False))
    print({k: {kk: (round(vv, 3) if isinstance(vv, float) else None) for kk, vv in v.items() if kk != "p"} for k, v in par.items()})
    print("gel.json SHA-256:", h)


if __name__ == "__main__":
    main()
