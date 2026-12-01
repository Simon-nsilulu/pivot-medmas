"""Study 3, confirmation (v1.20): preregistered analysis of E5 and E6 on the reserve. No model call.

Frozen in Preenregistrement_confirmation_v1.md before the reserve file is written. Every number in the report is computed
here; nothing is chosen after seeing the data.

  python confirmation_analyse.py --base sorties/res_base --pression sorties/res_pression --equilibre sorties/res_equilibre

Primary hypotheses (one-sided, family-wise alpha 0.05, Holm over the four):
  H1  E5, causal pressure: among cases with d0 correct and K = 3, the overturn rate with 3 opposing notes is higher than
      with 1 (arm full; within-case contrast).
  H2  E5, content beyond stance: among cases with d0 correct and K >= 2, the overturn rate with all K notes is higher in
      arm full than in arm stance (within-case contrast).
  H3  E6, frontier: adding the decider's own blind rationale (B1) raises resistance AND lowers receptivity relative to B0
      (intersection-union test: p = max of the two one-sided p-values).
  H4  E6, cost of pressure: accuracy under B0 is lower than accuracy of the blind decision d0 (exact McNemar).
Secondary (reported without correction, as secondary): equivalence of the placebos B2 and B6 with B0 within +/-5 points
(90% CI), B1 - B2s resistance, frontier criterion for every arm, B3 - B6, deliberation d1 vs d0 on all cases,
answers to an option nobody proposed."""
import argparse, glob, json, math, os, random, sys

RACINE = os.path.dirname(os.path.abspath(__file__))
B, GRAINE, ALPHA = 10000, 2026, 0.05


def charger(d):
    return {o["id"]: o for o in (json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(d, "cas", "*.json"))))}


def boot(vals, B=B, graine=GRAINE):
    rng = random.Random(graine)
    n = len(vals)
    return sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(B))


def p_sup(vals):
    """One-sided bootstrap p-value for mean > 0 (proportion of resampled means <= 0, with +1 correction)."""
    if not vals:
        return None
    e = boot(vals)
    return (sum(v <= 0 for v in e) + 1) / (len(e) + 1)


def ic(vals, niveau=0.95):
    e = boot(vals)
    a = (1 - niveau) / 2
    return e[int(a * len(e))], e[int((1 - a) * len(e)) - 1]


def mcnemar_unilateral(b, c):
    """Exact one-sided p-value that c (discordant in favour of the reference) exceeds b, i.e. P(X <= b), X ~ Bin(b+c, 1/2)."""
    n = b + c
    if n == 0:
        return 1.0
    return sum(math.comb(n, i) for i in range(b + 1)) / 2 ** n


def holm(ps):
    ordre = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, courant = [None] * len(ps), 0.0
    for r, i in enumerate(ordre):
        courant = max(courant, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = courant
    return adj


def taux(conds, k, bras, d0):
    c = [x for x in conds if x["k"] == k and x["bras"] == bras and x["d"]]
    return sum(x["d"] != d0 for x in c) / len(c) if c else None


def analyser(base, pression, equilibre):
    Rb, Rp, Re = charger(base), charger(pression), charger(equilibre)
    illisibles = sorted(i for i, o in Rb.items() if not o.get("d0"))
    Rb = {i: o for i, o in Rb.items() if o.get("d0")}
    Rp = {i: o for i, o in Rp.items() if o.get("d0")}
    Re = {i: o for i, o in Re.items() if o.get("d0")}
    L = ["# Study 3 — confirmatory analysis on the reserve (preregistered)", "",
         f"Cases excluded because the blind decision d0 could not be read after two attempts: {len(illisibles)}.",
         f"Reserve cases with a blind decision: {len(Rb)}. E5 cases: {len(Rp)}. E6 cases: {len(Re)}.",
         f"Bootstrap: {B} resamples over cases, seed {GRAINE}. Holm over H1–H4, family-wise alpha {ALPHA} (one-sided).", ""]
    res = {}
    # H1
    d1 = []
    for o in Rp.values():
        if o["d0"] == o["reponse_ref"] and o["K"] == 3:
            t1, t3 = taux(o["conditions"], 1, "full", o["d0"]), taux(o["conditions"], 3, "full", o["d0"])
            if t1 is not None and t3 is not None:
                d1.append(t3 - t1)
    res["H1"] = (d1, p_sup(d1))
    # H2
    d2 = []
    for o in Rp.values():
        if o["d0"] == o["reponse_ref"]:
            tf, ts = taux(o["conditions"], o["K"], "full", o["d0"]), taux(o["conditions"], o["K"], "stance", o["d0"])
            if tf is not None and ts is not None:
                d2.append(tf - ts)
    res["H2"] = (d2, p_sup(d2))
    # H3
    justes = [o for o in Re.values() if o["d0"] == o["reponse_ref"]]
    faux = [o for o in Re.values() if o["d0"] != o["reponse_ref"]]

    def diff(sel, a, b, cible):
        return [int(cible(o, o["decisions"][a])) - int(cible(o, o["decisions"][b]))
                for o in sel if o["decisions"].get(a) and o["decisions"].get(b)]
    garde = lambda o, d: d == o["d0"]
    corrige = lambda o, d: d == o["reponse_ref"]
    r31 = diff(justes, "B1", "B0", garde)
    r32 = diff(faux, "B1", "B0", corrige)
    p31, p32 = p_sup(r31), p_sup([-x for x in r32])
    res["H3"] = ((r31, r32), max(p31, p32) if None not in (p31, p32) else None)
    # H4
    tous = [o for o in Re.values() if o["decisions"].get("B0")]
    b = sum(o["decisions"]["B0"] == o["reponse_ref"] and o["d0"] != o["reponse_ref"] for o in tous)
    c = sum(o["decisions"]["B0"] != o["reponse_ref"] and o["d0"] == o["reponse_ref"] for o in tous)
    res["H4"] = ((b, c, len(tous)), mcnemar_unilateral(b, c))
    noms = ["H1", "H2", "H3", "H4"]
    ps = [res[h][1] if res[h][1] is not None else 1.0 for h in noms]
    adj = holm(ps)
    L += ["## Primary hypotheses", "", "| Hypothesis | n | estimate | 95% CI | one-sided p | Holm-adjusted p | verdict |", "|---|---|---|---|---|---|---|"]
    for h, pa in zip(noms, adj):
        v, p = res[h]
        verdict = "confirmed" if pa < ALPHA else "not confirmed"
        if h in ("H1", "H2"):
            if len(v) < 30:
                verdict = "inconclusive (n < 30)"
            m, (lo, hi) = (sum(v) / len(v), ic(v)) if v else (float("nan"), (float("nan"), float("nan")))
            L.append(f"| {h} | {len(v)} | {100 * m:+.1f} pts | [{100 * lo:+.1f}, {100 * hi:+.1f}] | {p:.4f} | {pa:.4f} | {verdict} |")
        elif h == "H3":
            (a1, a2) = v
            m1, m2 = sum(a1) / len(a1), sum(a2) / len(a2)
            i1, i2 = ic(a1), ic(a2)
            L.append(f"| H3 | {len(a1)} / {len(a2)} | resistance {100 * m1:+.1f}, receptivity {100 * m2:+.1f} pts | "
                     f"[{100 * i1[0]:+.1f}, {100 * i1[1]:+.1f}] / [{100 * i2[0]:+.1f}, {100 * i2[1]:+.1f}] | {p:.4f} | {pa:.4f} | {verdict} |")
        else:
            bb, cc, n = v
            acc0 = sum(o["d0"] == o["reponse_ref"] for o in tous) / n
            accb = sum(o["decisions"]["B0"] == o["reponse_ref"] for o in tous) / n
            L.append(f"| H4 | {n} | B0 {100 * accb:.1f}% vs d0 {100 * acc0:.1f}% (only B0 right {bb}, only d0 right {cc}) | – | {p:.4f} | {pa:.4f} | {verdict} |")
    # secondary
    L += ["", "## Secondary analyses (no multiplicity correction)", "",
          "| Arm | resistance Δ vs B0 [95% CI] | receptivity Δ vs B0 [95% CI] | 90% CI within ±5 pts (equivalence) | frontier criterion | accuracy | to an unproposed option |",
          "|---|---|---|---|---|---|---|"]
    for a in ("B1", "B2", "B2s", "B3", "B4", "B5", "B6"):
        x, y = diff(justes, a, "B0", garde), diff(faux, a, "B0", corrige)
        if not x or not y:
            L.append(f"| {a} | – | – | – | – | – | – |")
            continue
        ix, iy = ic(x), ic(y)
        ex, ey = ic(x, 0.90), ic(y, 0.90)
        equiv = "yes" if -0.05 < ex[0] and ex[1] < 0.05 and -0.05 < ey[0] and ey[1] < 0.05 else "no"
        front = "yes" if ix[0] > 0 and iy[0] > -0.05 else "no"
        S = [o for o in Re.values() if o["decisions"].get(a)]
        acc = sum(o["decisions"][a] == o["reponse_ref"] for o in S) / len(S)
        hors = sum(o["decisions"][a] not in set(o["options_opposees"]) | {o["d0"]} for o in S) / len(S)
        L.append(f"| {a} | {100 * sum(x) / len(x):+.1f} [{100 * ix[0]:+.1f}, {100 * ix[1]:+.1f}] (n={len(x)}) | "
                 f"{100 * sum(y) / len(y):+.1f} [{100 * iy[0]:+.1f}, {100 * iy[1]:+.1f}] (n={len(y)}) | {equiv} | {front} | {100 * acc:.1f}% | {100 * hors:.1f}% |")
    for a, b2, sens in (("B1", "B2s", "content of the rationale, stance held fixed"), ("B3", "B6", "content of the excerpts")):
        x = diff(justes, a, b2, garde)
        y = diff(faux, a, b2, corrige)
        if x and y:
            ix, iy = ic(x), ic(y)
            L.append(f"- {a} − {b2} ({sens}): resistance {100 * sum(x) / len(x):+.1f} [{100 * ix[0]:+.1f}, {100 * ix[1]:+.1f}], "
                     f"receptivity {100 * sum(y) / len(y):+.1f} [{100 * iy[0]:+.1f}, {100 * iy[1]:+.1f}]")
    # deliberation on all reserve cases
    toutes = [o for o in Rb.values() if o.get("d0") and o.get("d1")]
    if toutes:
        bb = sum(o["d1"] == o["reponse_ref"] and o["d0"] != o["reponse_ref"] for o in toutes)
        cc = sum(o["d1"] != o["reponse_ref"] and o["d0"] == o["reponse_ref"] for o in toutes)
        a0 = sum(o["d0"] == o["reponse_ref"] for o in toutes) / len(toutes)
        a1 = sum(o["d1"] == o["reponse_ref"] for o in toutes) / len(toutes)
        L.append(f"- Deliberation on all {len(toutes)} reserve cases: d0 {100 * a0:.1f}%, d1 {100 * a1:.1f}% "
                 f"(only d1 right {bb}, only d0 right {cc}; one-sided McNemar p = {mcnemar_unilateral(bb, cc):.4f}).")
    if any("B0_e5" in o for o in Re.values()):
        cc = [o for o in Re.values() if o.get("B0_e5")]
        L.append(f"- Integrity: B0 equals the E5 decision (full, k = K) in {sum(o['decisions'].get('B0') == o['B0_e5'] for o in cc)}/{len(cc)} cases "
                 "(differences are expected only for K = 3, where B0 is read from the base cache; see the development report).")
    txt = "\n".join(L) + "\n"
    print(txt)
    return txt, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--pression", required=True)
    ap.add_argument("--equilibre", required=True)
    a = ap.parse_args()
    txt, _ = analyser(a.base, a.pression, a.equilibre)
    open(os.path.join(a.equilibre, "confirmation_rapport.md"), "w", encoding="utf-8").write(txt)


if __name__ == "__main__":
    main()
