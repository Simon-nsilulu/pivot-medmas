"""Rule-based control modules: A7 (conflicts), A9 (aggregation, ranking, score), A10 (referral threshold), signals."""
import math
from collections import Counter


# ---------------------------------------------------------------- A7: conflict detector
def a7_conflit(panel, seuil_confiance=60):
    reps = [a["answer"] for a in panel if a.get("answer")]
    if len(set(reps)) > 1 or len(reps) < len(panel):
        return "REPONSE"          # disagreement on the option (or an unreadable opinion)
    confs = [a["confidence"] for a in panel if a.get("confidence") is not None]
    if confs and min(confs) < seuil_confiance:
        return "CONFIANCE"        # unanimous, but at least one agent has low confidence
    return "AUCUN"


# ---------------------------------------------------------------- simple votes (reference configurations)
def vote(avis):
    """Majority; tie -> sum of confidences; then alphabetical order (deterministic)."""
    c = Counter(a["answer"] for a in avis if a.get("answer"))
    if not c:
        return None
    conf = Counter()
    for a in avis:
        if a.get("answer"):
            conf[a["answer"]] += a.get("confidence") or 0
    return sorted(c, key=lambda k: (-c[k], -conf[k], k))[0]


def classement(options, panel, arbitre=None):
    """Score per option: +1 an agent's answer, +0.3 its second choice, +0.3 A6's alternative, +1.5 the arbiter.
    Used to designate the second candidate (V_A7, V_A10)."""
    s = {k: 0.0 for k in options}
    for a in panel:
        if a.get("answer"):
            s[a["answer"]] += 1 + (a.get("confidence") or 50) / 1000
        if len(a.get("ranking", [])) > 1:
            s[a["ranking"][1]] += 0.3
        if a.get("alternative"):
            s[a["alternative"]] += 0.3
    if arbitre and arbitre.get("answer"):
        s[arbitre["answer"]] += 1.5
    return sorted(s, key=lambda k: (-s[k], k))


def decision_s6(panel, arbitre):
    """S6 rule: unanimity -> that answer; conflict on the answer -> the arbiter (if readable, otherwise the vote)."""
    if arbitre is not None and arbitre.get("answer"):
        return arbitre["answer"]
    return vote(panel)


def deuxieme(options, panel, arbitre, decision):
    for k in classement(options, panel, arbitre):
        if k != decision:
            return k


# ---------------------------------------------------------------- signals available at each control point
def signaux_a2(br):
    n = max(1, len(br["fiche"]["faits"]))
    d = br["drapeaux"]
    return {"n_faits": len(br["fiche"]["faits"]), "n_drapeaux": len(d), "part_drapeaux": len(d) / n,
            "fiche_vide": int(len(br["fiche"]["faits"]) == 0),
            "n_citation_absente": sum(x["drapeau"] == "citation_absente" for x in d),
            "n_negation": sum(x["drapeau"] == "negation_incoherente" for x in d)}


def signaux_a7(br):
    p = br["panel"]
    confs = [a["confidence"] for a in p if a.get("confidence") is not None] or [0]
    reps = [a.get("answer") for a in p]
    alt = next((a.get("alternative") for a in p if a.get("role") == "A6"), None)
    arb = br.get("arbitre") or {}
    return signaux_a2(br) | {
        "n_options_distinctes": len(set(r for r in reps if r)), "avis_illisible": int(any(r is None for r in reps)),
        "conf_min": min(confs) / 100, "conf_moy": sum(confs) / len(confs) / 100,
        "conflit_reponse": int(br["conflit"] == "REPONSE"), "conflit_confiance": int(br["conflit"] == "CONFIANCE"),
        "alt_a6_soutenue": int(alt is not None and alt in reps),
        "arbitre_appele": int(bool(arb)), "arbitre_conf": (arb.get("confidence") or 0) / 100 if arb else 0.0,
        "arbitre_hors_panel": int(bool(arb.get("answer")) and arb.get("answer") not in reps)}


def signaux_a10(br, a7_fait, v7):
    s = signaux_a7(br) | {"a7_verifie": int(a7_fait)}
    s["a7_a_change"] = int(bool(a7_fait and v7 is not None and v7.get("answer") and v7["answer"] != br["decision_base"]))
    s["a7_conf"] = ((v7 or {}).get("confidence") or 0) / 100 if a7_fait else 0.0
    return s


# ---------------------------------------------------------------- A9: calibrated reliability score (conditional logit)
def lignes_options(options, panel, arbitre, finale, v7=None):
    """One feature row per option. The weights learned on the calibration set account for agent redundancy
    (two correlated agents jointly receive less weight than two independent agents)."""
    L = []
    for o in options:
        f = {}
        for a in panel:
            r = a.get("role", "?")
            f["vote_" + r] = int(a.get("answer") == o)
            f["confvote_" + r] = (a.get("confidence") or 0) / 100 * int(a.get("answer") == o)
            f["second_" + r] = int(len(a.get("ranking", [])) > 1 and a["ranking"][1] == o)
        f["alt_A6"] = int(any(a.get("alternative") == o for a in panel))
        f["arbitre"] = int(bool(arbitre) and arbitre.get("answer") == o)
        f["v7"] = int(bool(v7) and v7.get("answer") == o)
        f["finale"] = int(finale == o)
        L.append(f)
    return L


class A9:
    """Logistic regression on (option, case) rows; probabilities renormalised over the options of the case."""

    def __init__(self):
        self.cles, self.m = None, None

    def ajuster(self, exemples):
        """exemples: list of (option_rows, index_of_the_correct_option)."""
        from sklearn.linear_model import LogisticRegression
        self.cles = sorted({k for L, _ in exemples for l in L for k in l})
        X, y = [], []
        for L, j in exemples:
            for i, l in enumerate(L):
                X.append([l.get(k, 0) for k in self.cles])
                y.append(int(i == j))
        self.m = LogisticRegression(C=1.0, max_iter=2000).fit(X, y)
        return self

    def probas(self, L):
        if self.m is None:  # before calibration: share of votes
            v = [sum(x for k, x in l.items() if k.startswith("vote_")) + 0.5 * l.get("arbitre", 0) + 1e-3 for l in L]
        else:
            v = list(self.m.predict_proba([[l.get(k, 0) for k in self.cles] for l in L])[:, 1])
        s = sum(v)
        return [x / s for x in v]


# ---------------------------------------------------------------- A10: referral-to-physician threshold
def borne_sup_cp(k, n, alpha=0.05):
    """One-sided Clopper-Pearson upper bound."""
    if n == 0:
        return 1.0
    if k >= n:
        return 1.0
    from scipy.stats import beta
    return float(beta.ppf(1 - alpha, k + 1, n - k))


def seuil_renvoi(scores, justes, taux_max=0.10, alpha=0.05):
    """Smallest threshold t such that the 95% upper bound of the error rate among cases with score >= t is <= taux_max.
    Cases with score < t are referred to the physician. The guarantee holds only if deployment cases resemble the calibration set."""
    paires = sorted(zip(scores, justes))
    for i in range(len(paires)):
        t = paires[i][0]
        garde = [j for s, j in paires if s >= t]
        if borne_sup_cp(len(garde) - sum(garde), len(garde), alpha) <= taux_max:
            return t
    return float("inf")


def alerte_decalage(taux_ref, n_ref, taux_obs, n_obs):
    """Two-proportion test (panel unanimity): z statistic and alert if |z| > 3."""
    p = (taux_ref * n_ref + taux_obs * n_obs) / (n_ref + n_obs)
    se = math.sqrt(max(p * (1 - p) * (1 / n_ref + 1 / n_obs), 1e-12))
    z = (taux_obs - taux_ref) / se
    return {"z": z, "alerte": abs(z) > 3}
