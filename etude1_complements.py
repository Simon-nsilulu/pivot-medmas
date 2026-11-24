"""Exploratory complements to study 1 (added 24.11.2026, after calibration, calibration set only; not preregistered).

  python rejeu.py --donnees donnees/medxpertqa_etalonnage.jsonl --sortie sorties/etalonnage --types placebo2,fiche_seule
  python etude1_complements.py --sortie sorties/etalonnage

1. Variability of the noise: two independent placebo reorderings of the same sheet.
2. Compensation hypothesis: the same corruption and the same placebo when the agents see ONLY the sheet and the question
   sentence. If the raw case compensates sheet errors, propagation net of the placebo should be larger in this condition.
Writes <sortie>/etude1_complements.md and .json. The frozen files etude1.md / etude1.json are not modified."""
import argparse, collections, glob, json, os, sys
import numpy as np

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from sma.evaluation import wilson, pct

B, GRAINE = 10000, 2026


def ic_diff(x, y):
    """Paired bootstrap 95% CI of mean(x) - mean(y)."""
    x, y = np.asarray(x), np.asarray(y)
    idx = np.random.default_rng(GRAINE).integers(0, len(x), size=(B, len(x)))
    d = x[idx].mean(1) - y[idx].mean(1)
    return float(x.mean() - y.mean()), float(np.quantile(d, .025)), float(np.quantile(d, .975))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sortie", required=True)
    p.add_argument("--drapeaux", default="visibles")
    a = p.parse_args()
    R = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(a.sortie, f"rejeu_{a.drapeaux}", "*.json")))]
    L = ["# Study 1 — exploratory complements (not preregistered; calibration set)", ""]
    res = {}

    # 1. noise variability
    P = [r for r in R if "placebo" in r and "placebo2" in r]
    if P:
        c1 = np.array([int(r["placebo"]["decision"] != r["decision_orig"]) for r in P])
        c2 = np.array([int(r["placebo2"]["decision"] != r["decision_orig"]) for r in P])
        acc = np.array([int(r["placebo"]["decision"] == r["placebo2"]["decision"]) for r in P])
        ok = [r for r in P if r["decision_orig"] == r["reponse_ref"]]
        w1 = np.array([int(r["placebo"]["decision"] != r["reponse_ref"]) for r in ok])
        w2 = np.array([int(r["placebo2"]["decision"] != r["reponse_ref"]) for r in ok])
        d, lo, hi = ic_diff(c1, c2)
        L += ["## 1. Variability of the noise (two independent placebo reorderings)", "",
              f"Cases: {len(P)}. Decision changed by placebo 1: {pct(c1.mean())}%; by placebo 2: {pct(c2.mean())}% "
              f"(difference {pct(d)} points, 95% CI {pct(lo)} to {pct(hi)}).",
              f"Changed by at least one of the two: {pct(np.mean(c1 | c2))}%. The two placebo decisions agree in {pct(acc.mean())}% of cases.",
              f"Correct decisions that became wrong (n = {len(ok)}): placebo 1 {pct(w1.mean())}%, placebo 2 {pct(w2.mean())}%.", ""]
        res["bruit"] = {"n": len(P), "change_p1": float(c1.mean()), "change_p2": float(c2.mean()), "change_au_moins_un": float(np.mean(c1 | c2)),
                        "accord_p1_p2": float(acc.mean()), "faux_p1": float(w1.mean()) if len(ok) else None, "faux_p2": float(w2.mean()) if len(ok) else None}

    # 2. sheet-only condition
    F = [r for r in R if "fiche_seule" in r and "corrompue" in r["fiche_seule"] and "fiche" in r]
    if F:
        ref = lambda r: r["reponse_ref"]
        acc_full = np.array([int(r["decision_orig"] == ref(r)) for r in F])
        acc_fs = np.array([int(r["fiche_seule"]["orig"] == ref(r)) for r in F])
        d, lo, hi = ic_diff(acc_full, acc_fs)
        L += ["## 2. Agents seeing only the case sheet (compensation hypothesis)", "",
              f"Cases with a non-empty sheet and a corruption: {len(F)}.",
              f"Accuracy of the original decision: full case {pct(acc_full.mean())}%, sheet only {pct(acc_fs.mean())}% "
              f"(difference {pct(d)} points, 95% CI {pct(lo)} to {pct(hi)}).", "",
              "| Condition | Cases correct at origin | Corruption: became wrong | Placebo: became wrong | Net effect (corruption − placebo) | 95% CI |",
              "|---|---|---|---|---|---|"]
        res["fiche_seule"] = {"n": len(F), "exactitude_cas_complet": float(acc_full.mean()), "exactitude_fiche_seule": float(acc_fs.mean())}
        nets = {}
        for nom, orig, corr, plac in (("Full case (preregistered)", lambda r: r["decision_orig"], lambda r: r["fiche"]["decision"], lambda r: r["placebo"]["decision"]),
                                      ("Sheet only (exploratory)", lambda r: r["fiche_seule"]["orig"], lambda r: r["fiche_seule"]["corrompue"], lambda r: r["fiche_seule"]["placebo"])):
            ok = [r for r in F if orig(r) == ref(r) and "placebo" in r]
            x = np.array([int(corr(r) != ref(r)) for r in ok])
            y = np.array([int(plac(r) != ref(r)) for r in ok])
            if len(ok):
                n_, lo_, hi_ = ic_diff(x, y)
                nets[nom] = (x, y, ok)
                L.append(f"| {nom} | {len(ok)} | {pct(x.mean())}% | {pct(y.mean())}% | {pct(n_)} pts | {pct(lo_)} to {pct(hi_)} |")
                res["fiche_seule"][nom] = {"n": len(ok), "corruption": float(x.mean()), "placebo": float(y.mean()), "net": n_, "ic": [lo_, hi_]}
        L.append("")
        # by corruption type, sheet only
        L += ["Sheet only, by corruption type (cases correct at origin):", "", "| Type | Cases | Corruption: became wrong | Placebo: became wrong |", "|---|---|---|---|"]
        par = collections.defaultdict(list)
        for r in F:
            if r["fiche_seule"]["orig"] == ref(r):
                par[r["fiche_seule"]["info"]["type"]].append(r)
        for t, g in sorted(par.items()):
            L.append(f"| {t} | {len(g)} | {pct(np.mean([r['fiche_seule']['corrompue'] != ref(r) for r in g]))}% | "
                     f"{pct(np.mean([r['fiche_seule']['placebo'] != ref(r) for r in g]))}% |")
        L += ["", "Reading guide: if the net effect is clearly larger with the sheet only than with the full case, the raw case "
              "compensates errors of the sheet; if both are close to zero, single-fact errors simply do not drive the decision.", ""]
    open(os.path.join(a.sortie, "etude1_complements.md"), "w", encoding="utf-8").write("\n".join(L))
    json.dump(res, open(os.path.join(a.sortie, "etude1_complements.json"), "w"), indent=1)
    print("\n".join(L))


if __name__ == "__main__":
    main()
