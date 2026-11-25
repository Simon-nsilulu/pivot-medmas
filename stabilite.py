"""Instability of the decision as an error signal (v1.12 exploratory on calibration; v1.13 adds the decision rule of H2,
preregistered in criterion v1.3 and binding only on the MedXpertQA test set). No API call.

Question: is the instability of the decision under a content-preserving perturbation (placebo reordering of the
case-sheet facts) a signal of error, and does it add information to the usual signal (disagreement of the clinicians)?

  python stabilite.py --sortie sorties/etalonnage

Uses only files already on disk: <sortie>/cas/*.json (original run) and <sortie>/rejeu_visibles/*.json
(types placebo and placebo2). Writes <sortie>/stabilite.md and stabilite.json.

Definitions (per case with a non-empty sheet and both placebos):
  k        = number of placebo reorderings (0, 1 or 2) that change the final decision;
  stable   = k == 0;
  unanimous= the three clinicians gave the same answer at origin (A7 conflict != REPONSE);
  vote     = majority of {original, placebo 1, placebo 2}; if the three differ, the original decision is kept.
Results are descriptive; any confirmatory use must be preregistered before the test set is touched."""
import argparse, glob, json, os, sys
import numpy as np

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from sma.evaluation import wilson, pct, mcnemar_exact


def auroc(score, erreur):
    """Probability that a random wrong case has a higher score than a random correct case (ties count 1/2)."""
    s, e = np.asarray(score, float), np.asarray(erreur, int)
    pos, neg = s[e == 1], s[e == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    return float(((pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()) / (len(pos) * len(neg)))


def ic_auroc(score, erreur, B=10000, graine=2026):
    s, e = np.asarray(score, float), np.asarray(erreur, int)
    g = np.random.default_rng(graine)
    v = []
    for _ in range(B):
        idx = g.integers(0, len(s), len(s))
        a = auroc(s[idx], e[idx])
        if a == a:
            v.append(a)
    return float(np.quantile(v, .025)), float(np.quantile(v, .975))


def ligne(nom, ok):
    n, k = len(ok), int(np.sum(ok))
    p, lo, hi = wilson(k, n)[:3] if n else (float("nan"),) * 3
    return f"| {nom} | {n} | {k} | {pct(p) if n else '—'}% | {pct(lo) if n else '—'}–{pct(hi) if n else '—'} |"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sortie", required=True)
    p.add_argument("--drapeaux", default="visibles")
    a = p.parse_args()
    R = []
    for f in sorted(glob.glob(os.path.join(a.sortie, f"rejeu_{a.drapeaux}", "*.json"))):
        r = json.load(open(f, encoding="utf-8"))
        fc = os.path.join(a.sortie, "cas", r["id"] + ".json")
        if "placebo" in r and "placebo2" in r and os.path.exists(fc):
            r["conflit_orig"] = json.load(open(fc, encoding="utf-8"))["branches"]["a2=0"]["conflit"]
            R.append(r)
    L = ["# Exploratory: decision instability as an error signal (calibration set, not preregistered)", ""]
    if not R:
        L.append("No case with both placebo replays found. Run rejeu.py with --types placebo,placebo2 first.")
        print("\n".join(L)); return
    ref = np.array([r["reponse_ref"] for r in R])
    d0 = np.array([r["decision_orig"] for r in R])
    d1 = np.array([r["placebo"]["decision"] for r in R])
    d2 = np.array([r["placebo2"]["decision"] for r in R])
    juste = (d0 == ref).astype(int)
    k = (d1 != d0).astype(int) + (d2 != d0).astype(int)
    unan = np.array([int(r["conflit_orig"] != "REPONSE") for r in R])
    res = {"n": len(R), "exactitude": float(juste.mean())}

    L += [f"Cases: {len(R)}. Accuracy of the original decision: {pct(juste.mean())}%.", "",
          "## 1. Accuracy of the original decision by instability", "",
          "| Group | Cases | Correct | Accuracy | 95% CI (Wilson) |", "|---|---|---|---|---|"]
    for v, nom in ((0, "k = 0 (stable under both reorderings)"), (1, "k = 1"), (2, "k = 2")):
        L.append(ligne(nom, juste[k == v]))
    L.append(ligne("k ≥ 1 (unstable)", juste[k >= 1]))
    res["par_k"] = {int(v): {"n": int((k == v).sum()), "exactitude": float(juste[k == v].mean()) if (k == v).any() else None} for v in (0, 1, 2)}

    L += ["", "## 2. Instability versus clinician disagreement", "",
          "| Group | Cases | Correct | Accuracy | 95% CI (Wilson) |", "|---|---|---|---|---|"]
    for nom, m in (("Unanimous at origin", unan == 1), ("Disagreement at origin", unan == 0),
                   ("Unanimous and stable", (unan == 1) & (k == 0)), ("Unanimous but unstable", (unan == 1) & (k >= 1)),
                   ("Disagreement and stable", (unan == 0) & (k == 0)), ("Disagreement and unstable", (unan == 0) & (k >= 1))):
        L.append(ligne(nom, juste[m]))
    err = 1 - juste
    scores = {"instability k": k, "disagreement": 1 - unan, "disagreement + instability": (1 - unan) + k}
    L += ["", "Ranking of errors (AUROC: 0.5 = no information; bootstrap 95% CI, 10,000 resamples):", ""]
    res["auroc"] = {}
    for nom, s in scores.items():
        a_ = auroc(s, err); lo, hi = ic_auroc(s, err)
        L.append(f"- {nom}: {a_:.3f} [{lo:.3f}; {hi:.3f}]")
        res["auroc"][nom] = [a_, lo, hi]

    L += ["", "## 3. Selective answering: keep only stable cases", ""]
    cov = float((k == 0).mean())
    L.append(f"Coverage {pct(cov)}% (stable cases); accuracy on them {pct(juste[k == 0].mean()) if (k == 0).any() else '—'}% "
             f"versus {pct(juste.mean())}% on all cases. For comparison, keeping only unanimous cases: coverage "
             f"{pct(unan.mean())}%, accuracy {pct(juste[unan == 1].mean()) if unan.any() else '—'}%.")
    res["selectif"] = {"couverture_stables": cov, "couverture_unanimes": float(unan.mean())}

    vote = d0.copy()
    for i in range(len(R)):
        if d1[i] == d2[i] != d0[i]:
            vote[i] = d1[i]
    jv = (vote == ref).astype(int)
    m = mcnemar_exact(jv, juste)
    L += ["", "## 4. Majority vote over the original decision and the two reorderings", "",
          f"Accuracy: original {pct(juste.mean())}%, vote {pct(jv.mean())}% "
          f"(vote right / original wrong: {m['x_seul']}; vote wrong / original right: {m['y_seul']}; "
          f"exact McNemar two-sided p = {m['p_bilateral']:.3f}). Cost: two extra runs of the downstream stages per case.", "",
          "Reading guide: section 1–2 tell whether instability carries information about errors, and whether it adds to "
          "clinician disagreement (compare the 'unanimous and stable' and 'unanimous but unstable' rows). Section 4 is a "
          "known baseline (permutation self-consistency) and is not a contribution by itself."]
    res["vote"] = {"exactitude_vote": float(jv.mean()), **{k_: (float(v) if isinstance(v, float) else v) for k_, v in m.items()}}
    # 5. preregistered decision rule for H2 (criterion v1.3); computed on any folder, binding only on the test set
    g = np.random.default_rng(2026)
    n = len(R)
    k1 = (d1 != d0).astype(int)
    dis = 1 - unan
    u = (k >= 1).astype(int)  # primary score fixed on calibration: unstable under at least one of the two reorderings
    a_k, a_k1, a_d, a_ord = auroc(u, err), auroc(k1, err), auroc(dis, err), auroc(k, err)
    lo_k, _ = ic_auroc(u, err)
    diffs = []
    for _ in range(10000):
        idx = g.integers(0, n, n)
        x, y = auroc(u[idx], err[idx]), auroc(dis[idx], err[idx])
        if x == x and y == y:
            diffs.append(x - y)
    m_ = int((k >= 1).sum())
    ordre = g.permutation(n)
    cand = [i for i in ordre if dis[i] == 1] + [i for i in ordre if dis[i] == 0]
    gard_d = np.ones(n, bool); gard_d[cand[:m_]] = False
    gard_s = k == 0
    acc_s = float(juste[gard_s].mean()) if gard_s.any() else float("nan")
    acc_d = float(juste[gard_d].mean()) if gard_d.any() else float("nan")
    n_err, n_inst = int(err.sum()), m_
    concluant = n_err >= 30 and n_inst >= 30
    succes = concluant and lo_k > 0.5
    L += ["", "## 5. Decision rule of hypothesis H2 (criterion v1.3; binding only on the test set)", "",
          f"Errors: {n_err}; unstable cases: {n_inst} (both must be ≥ 30, otherwise INCONCLUSIVE).",
          f"Primary: AUROC of the binary instability u = 1[k ≥ 1] = {a_k:.3f}; one-sided lower 97.5% bound (bootstrap 2.5th percentile) = {lo_k:.3f}. "
          f"H2 {'SUPPORTED' if succes else ('NOT SUPPORTED' if concluant else 'INCONCLUSIVE')} (rule: bound > 0.5).",
          f"Secondary: AUROC ordinal k = {a_ord:.3f}; single probe (placebo 1 only) = {a_k1:.3f}; AUROC disagreement = {a_d:.3f}; "
          f"difference AUROC(u) − AUROC(disagreement) = {a_k - a_d:+.3f} [{np.quantile(diffs, .025):+.3f}; {np.quantile(diffs, .975):+.3f}].",
          f"Secondary: abstaining on the same number of cases ({m_}), accuracy on retained cases: stability-gated {pct(acc_s)}%, "
          f"disagreement-gated {pct(acc_d)}% (disagreement cases removed first, seeded random order)."]
    res["H2"] = {"n_erreurs": n_err, "n_instables": n_inst, "auroc_u": a_k, "auroc_k_ordinal": a_ord, "borne_inf": lo_k, "auroc_k1": a_k1, "auroc_desaccord": a_d,
                 "diff_ic": [float(np.quantile(diffs, .025)), float(np.quantile(diffs, .975))],
                 "exactitude_gardes_stabilite": acc_s, "exactitude_gardes_desaccord": acc_d,
                 "verdict": "SOUTENUE" if succes else ("NON SOUTENUE" if concluant else "NON CONCLUANT")}
    open(os.path.join(a.sortie, "stabilite.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    json.dump(res, open(os.path.join(a.sortie, "stabilite.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("\n".join(L))


if __name__ == "__main__":
    main()
