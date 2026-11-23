"""Verification policies evaluated on the tree (no model call): V (selective), C-fixe (fixed point), C-risque (risk score).

Order of the points: A2 (case sheet) -> A7 (after the panel and the arbiter) -> A10 (before the output). The decision at each
point uses only the signals available at that moment, on the branch actually followed.

Rule of V at point k (formula of the 02.11.2026 design document; see the note on beta in PROCEDURE):
    gain_k(x) = p_k(x) * rho_k * q_k  -  (1 - p_k(x)) * beta_k  -  lambda * c_k     ; verify if gain_k > 0
  A2  : p = P(sheet contains an error | rule-based flags); rho = net propagation measured by replay (study 1);
        q = share of injected corruptions repaired by V_A2 (study 1); beta = P(correct -> wrong | V_A2) on calibration.
  A7, A10: the verification acts directly on the decision, hence rho = 1;
        p = P(current decision wrong | signals); q = P(wrong -> correct | verification); beta = P(correct -> wrong | verification).
  c_k = 1 call; lambda is tuned on calibration so that the mean number of verifications per case equals B."""
import hashlib, random
import numpy as np
from . import controle as ct

POINTS = ("A2", "A7", "A10")


def _x(sig, cles):
    return [float(sig.get(k, 0.0)) for k in cles]


class ModeleP:
    """Logistic regression on the signals of a control point (or a constant rate if only one class is observed)."""

    def __init__(self, cles):
        self.cles, self.m, self.const = cles, None, None

    def ajuster(self, X, y):
        y = np.asarray(y)
        if len(set(y.tolist())) < 2:
            self.const = float(y.mean()) if len(y) else 0.5
            return self
        from sklearn.linear_model import LogisticRegression
        self.m = LogisticRegression(C=1.0, max_iter=3000).fit(np.asarray(X), y)
        return self

    def p(self, sig):
        if self.m is None:
            return self.const
        return float(self.m.predict_proba([_x(sig, self.cles)])[0, 1])

    def exporter(self):
        if self.m is None:
            return {"cles": self.cles, "constante": self.const}
        return {"cles": self.cles, "coef": self.m.coef_[0].tolist(), "intercept": float(self.m.intercept_[0])}

    @classmethod
    def importer(cls, d):
        o = cls(d["cles"])
        if "constante" in d:
            o.const = d["constante"]
        else:
            from sklearn.linear_model import LogisticRegression
            m = LogisticRegression()
            m.classes_ = np.array([0, 1]); m.coef_ = np.array([d["coef"]]); m.intercept_ = np.array([d["intercept"]])
            o.m = m
        return o


def suivre(rec, decider):
    """Run a policy on the tree of one case. decider(point, signals, rec) -> bool.
    Returns (final answer, number of verifications, path)."""
    br0 = rec["branches"]["a2=0"]
    v2 = bool(decider("A2", ct.signaux_a2(br0), rec))
    br = rec["branches"][f"a2={int(v2)}"]
    v7 = bool(decider("A7", ct.signaux_a7(br), rec)) if br["decision_base"] is not None else False
    v10 = bool(decider("A10", ct.signaux_a10(br, v7, br.get("v7")), rec)) if br["decision_base"] is not None else False
    fin = br["finales"][f"a7={int(v7)}"][f"a10={int(v10)}"]
    return fin, int(v2) + int(v7) + int(v10), (int(v2), int(v7), int(v10))


def politique_v(par, lam, sans=()):
    """par: {'A2': {'p': ModeleP, 'rho', 'q', 'beta'}, ...}. sans: neutralised components (ablations)."""
    def decider(k, sig, rec):
        P = par[k]
        p = P["p"].p(sig)
        rho = 1.0 if "rho" in sans else P["rho"]
        q = 1.0 if "q" in sans else P["q"]
        beta = 0.0 if "beta" in sans else P["beta"]
        return p * rho * q - (1 - p) * beta - lam > 0
    return decider


def politique_fixe(point, part=1.0, graine=2026):
    """Always at the same point; if part < 1, on a random subset of cases (fixed seed)."""
    def decider(k, sig, rec):
        if k != point:
            return False
        if part >= 1:
            return True
        return random.Random(int(hashlib.md5((rec["id"] + str(graine)).encode()).hexdigest(), 16)).random() < part
    return decider


def allocation_risque(recs, modele_risque, budget_moyen, ordre_points):
    """C-risque: cases are ranked by decreasing risk; each case receives up to 3 verifications, in the order
    ordre_points (from the best single point to the worst, on calibration), until N x B verifications are used."""
    risques = sorted(((modele_risque.p(ct.signaux_a7(r["branches"]["a2=0"])), r["id"]) for r in recs), reverse=True)
    reste = int(round(budget_moyen * len(recs)))
    alloc = {}
    for _, i in risques:
        m = min(3, reste)
        alloc[i] = set(ordre_points[:m])
        reste -= m
    return alloc


def politique_risque(alloc):
    def decider(k, sig, rec):
        return k in alloc.get(rec["id"], set())
    return decider


def evaluer(recs, decider):
    fins, nb, chemins = [], [], []
    for r in recs:
        f, n, c = suivre(r, decider)
        fins.append(int(f == r["reponse_ref"]))
        nb.append(n)
        chemins.append(c)
    return np.array(fins), np.array(nb), chemins


def regler_lambda(recs, par, budget, sans=(), iters=60):
    """Bisection on lambda so that the mean number of verifications on recs is as close as possible to the budget."""
    lo, hi = -1.0, 1.0
    for _ in range(iters):
        mid = (lo + hi) / 2
        _, nb, _ = evaluer(recs, politique_v(par, mid, sans))
        if nb.mean() > budget:
            lo = mid
        else:
            hi = mid
    return hi
