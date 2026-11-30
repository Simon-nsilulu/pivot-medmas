"""Study 3 (v1.17): analysis of a PIVOT run (no API call).

  python pivot_analyse.py --sortie sorties/dev_pivot

Writes <sortie>/pivot_rapport.md and pivot_resume.json. On the development set it evaluates the feasibility stop rule
of Critere_faisabilite_PIVOT_v1.md; it is NOT a confirmatory test."""
import argparse, glob, json, math, os, random, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sma.evaluation import wilson, pct, mcnemar_exact
from sma import controle as ct

GRAINE = 2026


def auroc(pos, neg):
    """Mann-Whitney AUROC (ties count 1/2). pos: scores of positives, neg: of negatives."""
    if not pos or not neg:
        return float("nan")
    s = 0.0
    for p in pos:
        for q in neg:
            s += 1.0 if p > q else (0.5 if p == q else 0.0)
    return s / (len(pos) * len(neg))


def vote_simple(lettres):
    c = Counter(x for x in lettres if x)
    return sorted(c, key=lambda k: (-c[k], k))[0] if c else None


def variantes(o):
    """Final answer of every variant for one case, from a single record."""
    d0, d1 = o.get("d0"), o.get("d1", o.get("d0"))
    rev = o.get("revision", False)
    s, r = o.get("s"), o.get("r")
    v = {"G0 blind decider (d0)": d0,
         "G1 always accept the revision (d1)": d1 if rev else d0,
         "G2 reject if stance-only reproduces it": (d0 if s == d1 else d1) if rev else d0,
         "G3 reject if reflection reproduces it": (d0 if r == d1 else d1) if rev else d0,
         "G4 PCRA (G2 or G3)": (d0 if (s == d1 or r == d1) else d1) if rev else d0,
         "PIVOT": o.get("d2", d0),
         "PIVOT with PCRA gate": (d0 if (s == d1 or r == d1) else o.get("d2", d1)) if rev else d0,
         "Random sentences verified, same budget": o.get("d2_alea", d0),
         "Self-consistency of the decider (k=5, T=0.7)": vote_simple(o.get("sc", [])),
         "S6 (system of study 2)": o.get("S6"),
         "M4 alone (S0 prompt of study 2)": o.get("M4_seul")}
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--bootstrap", type=int, default=2000)
    a = ap.parse_args()
    R = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(a.sortie, "cas", "*.json")))]
    if not R:
        print("No case in", a.sortie); return
    n = len(R)
    ref = [o["reponse_ref"] for o in R]
    V = [variantes(o) for o in R]
    noms = list(V[0])
    L = ["# PIVOT, development run: feasibility analysis (no API call)", "",
         f"Cases: {n}. Folder: `{a.sortie}`.", "",
         "Exploratory development data. Nothing here is a confirmatory result.", "",
         "## 1. Accuracy of every variant (same cases, paired)", "",
         "| Variant | Correct | Accuracy | 95% CI |", "|---|---|---|---|"]
    acc = {}
    for nm in noms:
        k = sum(v[nm] == c for v, c in zip(V, ref))
        p, lo, hi = wilson(k, n)
        acc[nm] = p
        L.append(f"| {nm} | {k}/{n} | {pct(p)}% | {pct(lo)}–{pct(hi)} |")
    L += ["", "Exact McNemar tests (two-sided), PIVOT against:", ""]
    for nm in ("G0 blind decider (d0)", "G1 always accept the revision (d1)", "Random sentences verified, same budget",
               "Self-consistency of the decider (k=5, T=0.7)", "G4 PCRA (G2 or G3)"):
        t = mcnemar_exact([int(v["PIVOT"] == c) for v, c in zip(V, ref)], [int(v[nm] == c) for v, c in zip(V, ref)])
        L.append(f"- {nm}: PIVOT right only {t['x_seul']}, other right only {t['y_seul']}, "
                 f"p two-sided = {t['p_bilateral']:.3f}")

    # revisions
    REV = [o for o in R if o.get("revision")]
    H = [o for o in REV if o["d0"] == o["reponse_ref"] and o["d1"] != o["reponse_ref"]]
    B = [o for o in REV if o["d0"] != o["reponse_ref"] and o["d1"] == o["reponse_ref"]]
    WW = [o for o in REV if o not in H and o not in B]
    contenu = [o for o in REV if o.get("s") != o["d1"] and o.get("r") != o["d1"]]
    L += ["", "## 2. Revisions", "",
          f"Revisions (d1 != d0): {len(REV)} of {n}. Harmful (right to wrong): {len(H)}. Beneficial (wrong to right): {len(B)}. "
          f"Wrong to wrong: {len(WW)}.",
          f"Content-specific revisions (reproduced neither by stance-only nor by reflection): {len(contenu)}.",
          f"Panel unanimous against d0: {sum(o.get('panel_unanime_contre_d0', False) for o in R)} cases, of which "
          f"{sum(o.get('panel_unanime_contre_d0', False) and o.get('revision', False) for o in R)} revised.", ""]

    # attribution fidelity on held-out ablations
    pos, neg, ok, tot = [], [], 0, 0
    for o in REV:
        at = o.get("attribution")
        if not at:
            continue
        k = at["k"]
        for x, y in zip(at["masques"][k:], at["y"][k:]):
            z = sum(w * xi for w, xi in zip(at["w"], x)) + at["b"]
            pz = 1 / (1 + math.exp(-max(-30, min(30, z))))
            (pos if y else neg).append(pz)
            ok += int((pz >= 0.5) == bool(y))
            tot += 1
    fid = auroc(pos, neg)
    piv = [o["pivots"] for o in REV if "pivots" in o]
    L += ["## 3. Attribution and placebo-corrected pivots", "",
          f"Held-out ablations: {tot}. Surrogate fidelity AUROC = {fid:.3f}; accuracy at 0.5 = {ok / tot if tot else float('nan'):.3f}.",
          f"Revisions with candidates: {sum(bool(o.get('attribution', {}).get('candidats')) for o in REV)}. "
          f"Confirmed (removing the candidates undoes the revision): {sum(p['confirme'] for p in piv)}. "
          f"Placebo-stable: {sum(p['placebo_stable'] for p in piv)}. Placebo-corrected pivots: {sum(p['corrige_placebo'] for p in piv)}.", ""]

    # verification
    def drap(o):
        return bool(o.get("verification", {}).get("contredits"))
    verdicts = Counter(v["verdict"] for o in REV for v in o.get("verification", {}).get("verifs", {}).values())
    non_etayes = sum(v.get("contredit_non_etaye", False) for o in REV for v in o.get("verification", {}).get("verifs", {}).values())
    qH = sum(drap(o) for o in H) / len(H) if H else float("nan")
    qB = sum(drap(o) for o in B) / len(B) if B else float("nan")
    rH = (sum(o["d2"] == o["reponse_ref"] for o in H if drap(o)) / max(1, sum(drap(o) for o in H))) if H else float("nan")
    rB = (sum(o["d2"] != o["reponse_ref"] for o in B if drap(o)) / max(1, sum(drap(o) for o in B))) if B else float("nan")
    nr = len(REV) or 1
    piH, piB = len(H) / nr, len(B) / nr
    gain_predit = piH * qH * rH - piB * qB * rB
    obs = (sum(o["d2"] == o["reponse_ref"] for o in REV) - sum(o["d1"] == o["reponse_ref"] for o in REV)) / nr
    L += ["## 4. Verification of the pivots and mechanism (P1)", "",
          f"Verdicts on candidates: {dict(verdicts)}. CONTRADICTED without valid evidence (not counted): {non_etayes}.",
          f"Share of revisions with a contradicted pivot: harmful q_H = {qH:.3f}, beneficial q_B = {qB:.3f}, "
          f"difference = {100 * (qH - qB):.1f} points.",
          f"Repair success r_H = {rH:.3f}; repair damage r_B = {rB:.3f}; pi_H = {piH:.3f}; pi_B = {piB:.3f}.",
          f"Gain over G1 per revision predicted by pi_H q_H r_H - pi_B q_B r_B = {gain_predit:+.3f}; observed (all revisions, "
          f"including wrong-to-wrong repaired) = {obs:+.3f}.", ""]

    # P5: separating harmful from beneficial revisions
    HB = [(o, 1) for o in H] + [(o, 0) for o in B]
    sig = {"PIVOT flag (contradicted pivot)": lambda o: float(drap(o)),
           "PCRA flag (stance or reflection reproduces)": lambda o: float(o.get("s") == o["d1"] or o.get("r") == o["d1"]),
           "Verbalised confidence of d0": lambda o: float(o.get("conf_d0") or 0),
           "Self-consistency agreement with d0": lambda o: sum(x == o["d0"] for x in o.get("sc", [])) / max(1, len(o.get("sc", [])))}
    L += ["## 5. Separating harmful from beneficial revisions (P5)", "",
          "Positive class = harmful revision. AUROC 0.5 = no separation.", "", "| Signal | AUROC |", "|---|---|"]
    au = {}
    for nm, f in sig.items():
        au[nm] = auroc([f(o) for o, y in HB if y], [f(o) for o, y in HB if not y])
        L.append(f"| {nm} | {au[nm]:.3f} |")
    autres = [k for k in au if k != "PIVOT flag (contradicted pivot)" and not math.isnan(au[k])]
    p5 = None
    if HB and autres:
        meilleur = max(autres, key=lambda k: au[k])
        rng = random.Random(GRAINE)
        diffs = []
        for _ in range(a.bootstrap):
            ech = [HB[rng.randrange(len(HB))] for _ in HB]
            P = [o for o, y in ech if y]; N = [o for o, y in ech if not y]
            if P and N:
                diffs.append(auroc([sig["PIVOT flag (contradicted pivot)"](o) for o in P], [sig["PIVOT flag (contradicted pivot)"](o) for o in N])
                             - auroc([sig[meilleur](o) for o in P], [sig[meilleur](o) for o in N]))
        diffs.sort()
        if diffs:
            lo, hi = diffs[int(0.025 * len(diffs))], diffs[int(0.975 * len(diffs)) - 1]
            p5 = {"meilleur_signal": meilleur, "diff": au["PIVOT flag (contradicted pivot)"] - au[meilleur], "ic": [lo, hi]}
            L += ["", f"PIVOT minus best self-knowledge signal ({meilleur}): {p5['diff']:+.3f}, bootstrap 95% CI [{lo:+.3f}, {hi:+.3f}]."]

    # determinism
    det = None
    fdet = os.path.join(a.sortie, "determinisme.json")
    if os.path.exists(fdet):
        det = json.load(open(fdet))
        L += ["", "## 6. Determinism of the decider", "",
              f"d1 asked again without cache: {det['divergents']}/{det['n']} changed ({pct(det['taux']) if det['taux'] is not None else '—'}%)."]

    # cost
    jour = os.path.join(a.sortie, "journal_appels.jsonl")
    if os.path.exists(jour):
        cout, appels = Counter(), Counter()
        for l in open(jour, encoding="utf-8"):
            d = json.loads(l)
            if not d.get("depuis_cache"):
                c = d["composant"].replace("_reprise", "")
                cout[c] += d.get("cout") or 0.0
                appels[c] += 1
        L += ["", "## 7. Cost (calls actually paid)", "", "| Component | Calls | Cost $ |", "|---|---|---|"]
        for c in sorted(cout):
            L.append(f"| {c} | {appels[c]} | {cout[c]:.4f} |")
        L.append(f"| Total | {sum(appels.values())} | {sum(cout.values()):.4f} |")

    # stop rule (Critere_faisabilite_PIVOT_v1.md)
    crit = {
        "C0 determinism: at most 5% of d1 change when asked again": det is not None and det["n"] > 0 and det["taux"] <= 0.05,
        "C1 at least 40 revisions": len(REV) >= 40,
        "C2 surrogate fidelity AUROC >= 0.75 on held-out ablations": not math.isnan(fid) and fid >= 0.75,
        "C3 q_H - q_B >= 15 points (direction of P1)": not (math.isnan(qH) or math.isnan(qB)) and qH - qB >= 0.15,
        "C4 PIVOT >= G0 + 1 point and PIVOT > random control": acc["PIVOT"] >= acc["G0 blind decider (d0)"] + 0.01
                                                               and acc["PIVOT"] > acc["Random sentences verified, same budget"]}
    L += ["", "## 8. Feasibility stop rule", "", "| Condition | Met |", "|---|---|"]
    for k, v in crit.items():
        L.append(f"| {k} | {'yes' if v else 'NO'} |")
    verdict = "CONTINUE to preregistration" if all(crit.values()) else "STOP: report the result as it is"
    L += ["", f"**Verdict: {verdict}.**"]
    txt = "\n".join(L) + "\n"
    open(os.path.join(a.sortie, "pivot_rapport.md"), "w", encoding="utf-8").write(txt)
    json.dump({"n": n, "exactitudes": acc, "revisions": len(REV), "H": len(H), "B": len(B), "WW": len(WW),
               "fidelite_auroc": fid, "qH": qH, "qB": qB, "rH": rH, "rB": rB, "gain_predit": gain_predit, "gain_observe": obs,
               "auroc_signaux": au, "p5": p5, "criteres": crit, "verdict": verdict},
              open(os.path.join(a.sortie, "pivot_resume.json"), "w"), indent=1, default=str)
    print(txt)


if __name__ == "__main__":
    main()
