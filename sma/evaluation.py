"""Loading of runs and shared statistics (Wilson, paired bootstrap, exact McNemar, Holm)."""
import glob, json, math, os
import numpy as np
from . import controle as ct


def charger(sortie):
    recs = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(sortie, "cas", "*.json")))]
    jour = os.path.join(sortie, "journal_appels.jsonl")
    journal = [json.loads(l) for l in open(jour, encoding="utf-8")] if os.path.exists(jour) else []
    return recs, journal


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, c - h, c + h


def reponses(rec, k_s1=None):
    """Final answer of each configuration for one case (None = unreadable -> counted as wrong)."""
    r = {}
    if "S0" in rec:
        for m, a in rec["S0"].items():
            r["S0_" + m] = a.get("answer")
    if "S1" in rec:
        ech = rec["S1"][:k_s1] if k_s1 else rec["S1"]
        r[f"S1_k{len(ech)}"] = ct.vote(ech)
    for c in ("S2", "S3"):
        if c in rec:
            r[c] = ct.vote(rec[c])
    if "branches" in rec:
        b0 = rec["branches"]["a2=0"]
        r["S4"] = b0["decision_s4"]
        r["S6"] = b0["decision_base"]
        if "S5" in rec:
            r["S5"] = rec["S5"]["decision"]
        if "a2=1" in rec["branches"]:
            for a2 in (0, 1):
                f = rec["branches"][f"a2={a2}"]["finales"]
                for a7 in (0, 1):
                    for a10 in (0, 1):
                        r[f"chemin_{a2}{a7}{a10}"] = f[f"a7={a7}"][f"a10={a10}"]
    return r


def matrice(recs, k_s1=None):
    """Dictionary configuration -> 0/1 vector (correct) aligned with recs."""
    cles = sorted({k for rec in recs for k in reponses(rec, k_s1)})
    M = {}
    for k in cles:
        M[k] = np.array([int(reponses(rec, k_s1).get(k) == rec["reponse_ref"]) for rec in recs])
    return M


def bootstrap_apparie(x, y, n=10000, graine=2026):
    """Bootstrap distribution of mean(x) - mean(y), resampling questions with replacement."""
    rg = np.random.default_rng(graine)
    x, y = np.asarray(x), np.asarray(y)
    idx = rg.integers(0, len(x), size=(n, len(x)))
    return (x[idx].mean(1) - y[idx].mean(1))


def mcnemar_exact(x, y):
    """Exact one-sided (x better than y) and two-sided test on the discordant pairs."""
    from scipy.stats import binomtest
    x, y = np.asarray(x), np.asarray(y)
    b = int(((x == 1) & (y == 0)).sum())
    c = int(((x == 0) & (y == 1)).sum())
    if b + c == 0:
        return {"x_seul": b, "y_seul": c, "p_unilateral": 1.0, "p_bilateral": 1.0}
    return {"x_seul": b, "y_seul": c, "p_unilateral": binomtest(b, b + c, 0.5, alternative="greater").pvalue,
            "p_bilateral": binomtest(b, b + c, 0.5).pvalue}


def holm(pvals):
    """Holm correction; returns the adjusted p-values in input order."""
    ordre = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj, m, courant = [0.0] * len(pvals), len(pvals), 0.0
    for r, i in enumerate(ordre):
        courant = max(courant, min(1.0, (m - r) * pvals[i]))
        adj[i] = courant
    return adj


def pct(x):
    return f"{100 * x:.1f}"
