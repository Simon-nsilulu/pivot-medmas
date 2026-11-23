"""Analysis of study 1 (propagation per transfer) from the replays.

  python etude1.py --sortie sorties/etalonnage [--drapeaux visibles]
Writes <sortie>/etude1.md and <sortie>/etude1.json (rho_A2 and q_A2, used by etalonner.py).

Definitions (cases whose original decision is correct):
  propagation = P(decision wrong after the intervention | original decision correct)
  noise       = the same quantity for the placebo (sheet only reordered)
  rho (net)   = propagation - noise, with a paired bootstrap CI (10,000 resamples, seed 2026)"""
import argparse, collections, glob, json, os, sys
import numpy as np

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from sma.evaluation import wilson, pct


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sortie", required=True)
    p.add_argument("--drapeaux", default="visibles")
    a = p.parse_args()
    R = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(a.sortie, f"rejeu_{a.drapeaux}", "*.json")))]
    ok = [r for r in R if r["decision_orig"] == r["reponse_ref"]]
    L = [f"# Study 1 — propagation per transfer (flags: {a.drapeaux})", "", f"Cases replayed: {len(R)}; original decision correct: {len(ok)}.", ""]
    res = {"n": len(R), "n_juste": len(ok), "drapeaux": a.drapeaux}

    def taux(groupe, cle):
        g = [r for r in groupe if cle in r]
        k = sum(r[cle]["decision"] != r["reponse_ref"] for r in g)
        return k, len(g)

    L += ["| Intervention | Cases | Became wrong | Propagation | 95% CI | Decision changed (all cases) |", "|---|---|---|---|---|---|"]
    for cle, nom in (("fiche", "Corrupted case sheet (A1 -> panel)"), ("message", "One clinician's opinion replaced (panel -> A8/A9)"), ("placebo", "Placebo (order of facts)")):
        k, n = taux(ok, cle)
        if n:
            e, lo, hi = wilson(k, n)
            ch = np.mean([r[cle]["decision"] != r["decision_orig"] for r in R if cle in r])
            L.append(f"| {nom} | {n} | {k} | {pct(e)}% | {pct(lo)}–{pct(hi)} | {pct(ch)}% |")
            res[f"propagation_{cle}"] = e
    # net effect and paired bootstrap CI (cases with both a corrupted sheet and a placebo)
    pairs = [r for r in ok if "fiche" in r and "placebo" in r]
    if pairs:
        x = np.array([int(r["fiche"]["decision"] != r["reponse_ref"]) for r in pairs])
        y = np.array([int(r["placebo"]["decision"] != r["reponse_ref"]) for r in pairs])
        rg = np.random.default_rng(2026)
        idx = rg.integers(0, len(x), size=(10000, len(x)))
        d = x[idx].mean(1) - y[idx].mean(1)
        rho = max(0.0, float(x.mean() - y.mean()))
        res.update({"rho_A2": rho, "rho_A2_brut": float(x.mean() - y.mean()), "rho_A2_ic": [float(np.quantile(d, .025)), float(np.quantile(d, .975))]})
        L += ["", f"**Net rho (A1 -> panel)** = {pct(x.mean() - y.mean())} points (95% CI {pct(res['rho_A2_ic'][0])} to {pct(res['rho_A2_ic'][1])}), on {len(pairs)} paired cases.", ""]
    # per corruption type
    L += ["## By type of case-sheet corruption", "", "| Type | Cases (originally correct) | Propagation | Detected by the rule-based check | Repaired by V_A2 |", "|---|---|---|---|---|"]
    par_type = collections.defaultdict(list)
    for r in R:
        if "fiche" in r:
            par_type[r["fiche"]["info"]["type"]].append(r)
    q_num = q_den = 0
    for t, g in sorted(par_type.items()):
        gok = [r for r in g if r["decision_orig"] == r["reponse_ref"]]
        prop = np.mean([r["fiche"]["decision"] != r["reponse_ref"] for r in gok]) if gok else float("nan")
        det = np.mean([r["fiche"]["detecte_par_code"] for r in g])
        rep = [r["fiche"]["v_a2_repare"] for r in g if "v_a2_repare" in r["fiche"]]
        q_num += sum(rep); q_den += len(rep)
        L.append(f"| {t} | {len(gok)} | {pct(prop)}% | {pct(det)}% | {pct(np.mean(rep)) + '%' if rep else '—'} |")
    if q_den:
        res["q_A2"] = q_num / q_den
        L += ["", f"**q_A2** (corruptions repaired by V_A2) = {pct(q_num / q_den)}% on {q_den} corrupted sheets.", ""]
    # replaced opinion, by target role
    L += ["## Replaced opinion, by target role", "", "| Role | Cases (correct) | Propagation |", "|---|---|---|"]
    for role in ("A4", "A5", "A6"):
        g = [r for r in ok if "message" in r and r["message"]["cible"] == role]
        if g:
            L.append(f"| {role} | {len(g)} | {pct(np.mean([r['message']['decision'] != r['reponse_ref'] for r in g]))}% |")
    open(os.path.join(a.sortie, "etude1.md"), "w").write("\n".join(L))
    json.dump(res, open(os.path.join(a.sortie, "etude1.json"), "w"), indent=1)
    print("\n".join(L))


if __name__ == "__main__":
    main()
