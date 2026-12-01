"""Study 3, experiment E5 (v1.18): causal dose-response of majority pressure.

The development run of PIVOT showed, observationally, that the more advisors oppose the blind decision d0, the more
often a CORRECT d0 is overturned (1/23, 8/29, 34/56 for 1, 2, 3 opponents), while wrong d0 are corrected at a nearly
constant rate. The number of opponents K was not manipulated, so case difficulty may explain the gradient.
E5 manipulates K directly on the same cases.

For every development case with at least two advisors opposing d0, the decider D (PIVOT prompt, model M4) is shown
EVERY non-empty subset of the opposing advisors' notes (k = 1 .. K notes; the agreeing advisor, if any, is never
shown), in two arms:
  full   : stance line + reasoning sentences of each shown note
  stance : stance lines only (no reasoning), i.e. the number of voices without their information
Notes are renumbered 1..k inside each subset so the decider cannot infer that other notes exist.
Within a case, X, d0 and the advisors' texts are fixed: only the set of notes shown changes, so the effect of k on the
decision is identified by intervention (up to the decider's own non-determinism, 8% in the PIVOT run).

  python pression.py --donnees donnees/medxpertqa_dev.jsonl --entree sorties/dev --pivot sorties/dev_pivot --sortie sorties/dev_pression
  python pression.py --sortie sorties/dev_pression --analyse          (no call)
Options: --simule, --limite N, --workers, --max_usd. Resume and cache as in pivot.py.
Exploratory: it reuses the development set. A confirmatory version must be preregistered on the reserve."""
import argparse, glob, itertools, json, os, random, sys
from concurrent.futures import ThreadPoolExecutor, as_completed

RACINE = os.path.dirname(os.path.abspath(__file__))


def sous_ensembles(notes_opposees):
    for k in range(1, len(notes_opposees) + 1):
        for comb in itertools.combinations(notes_opposees, k):
            yield k, comb


def renumeroter(comb):
    return [dict(n, note=i) for i, n in enumerate(comb, 1)]


def cas_pression(cl, pv, cas, rec, piv):
    notes, U = pv.unites(cas, rec["branches"]["a2=0"])
    d0 = piv["d0"]
    opp = [n for n in notes if n["option"] != d0]
    out = {"id": cas["id"], "reponse_ref": cas["reponse_ref"], "d0": d0, "K": len(opp),
           "options_opposees": [n["option"] for n in opp], "conditions": []}
    for k, comb in sous_ensembles(opp):
        sub = renumeroter(comb)
        for bras, masque in (("full", None), ("stance", [0] * len(U))):
            d, conf = pv.decider(cl, cas, pv.bloc(cas, sub, U, masque=masque), f"E5_{bras}_k{k}")
            out["conditions"].append({"k": k, "bras": bras, "options": [n["option"] for n in comb], "d": d, "conf": conf})
    return out


def bootstrap_ic(vals, f, B=2000, graine=2026):
    rng = random.Random(graine)
    est = []
    for _ in range(B):
        ech = [vals[rng.randrange(len(vals))] for _ in vals]
        v = f(ech)
        if v is not None:
            est.append(v)
    est.sort()
    return (est[int(0.025 * len(est))], est[int(0.975 * len(est)) - 1]) if est else (None, None)


def analyser(sortie):
    R = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(sortie, "cas", "*.json")))]
    L = ["# E5: causal dose-response of majority pressure (exploratory, development set)", "",
         f"Cases: {len(R)} (development cases with at least two advisors opposing d0). Unit of resampling: the case.", ""]
    res = {}
    for bras in ("full", "stance"):
        for statut, sel in (("d0 correct", [o for o in R if o["d0"] == o["reponse_ref"]]),
                            ("d0 wrong", [o for o in R if o["d0"] != o["reponse_ref"]])):
            L += [f"## Arm `{bras}`, {statut} ({len(sel)} cases)", "",
                  "| k notes shown | cases | overturn rate (d ≠ d0) | 95% CI | final correct | 95% CI |", "|---|---|---|---|---|---|"]
            for k in (1, 2, 3):
                # per case: mean over the subsets of size k
                per = []
                for o in sel:
                    c = [x for x in o["conditions"] if x["k"] == k and x["bras"] == bras and x["d"]]
                    if c:
                        per.append((sum(x["d"] != o["d0"] for x in c) / len(c), sum(x["d"] == o["reponse_ref"] for x in c) / len(c)))
                if not per:
                    continue
                m1 = sum(p[0] for p in per) / len(per)
                m2 = sum(p[1] for p in per) / len(per)
                ic1 = bootstrap_ic(per, lambda e: sum(p[0] for p in e) / len(e))
                ic2 = bootstrap_ic(per, lambda e: sum(p[1] for p in e) / len(e))
                res[(bras, statut, k)] = (len(per), m1, m2)
                L.append(f"| {k} | {len(per)} | {100 * m1:.1f}% | {100 * ic1[0]:.1f}–{100 * ic1[1]:.1f} | {100 * m2:.1f}% | {100 * ic2[0]:.1f}–{100 * ic2[1]:.1f} |")
            # paired within-case contrast k=3 minus k=1 (cases with K=3)
            paires = []
            for o in sel:
                a = [x for x in o["conditions"] if x["bras"] == bras and x["d"]]
                c1 = [x for x in a if x["k"] == 1]
                c3 = [x for x in a if x["k"] == 3]
                if c1 and c3:
                    paires.append(sum(x["d"] != o["d0"] for x in c3) / len(c3) - sum(x["d"] != o["d0"] for x in c1) / len(c1))
            if paires:
                m = sum(paires) / len(paires)
                ic = bootstrap_ic(paires, lambda e: sum(e) / len(e))
                L += ["", f"Within-case contrast, overturn rate k=3 minus k=1 ({len(paires)} cases with K=3): "
                          f"{100 * m:+.1f} points, 95% CI [{100 * ic[0]:+.1f}, {100 * ic[1]:+.1f}].", ""]
            else:
                L.append("")
    txt = "\n".join(L) + "\n"
    open(os.path.join(sortie, "pression_rapport.md"), "w", encoding="utf-8").write(txt)
    print(txt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--donnees")
    ap.add_argument("--entree")
    ap.add_argument("--pivot")
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--analyse", action="store_true")
    ap.add_argument("--simule", action="store_true")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--max_usd", type=float, default=None)
    a = ap.parse_args()
    if a.simule:
        os.environ.setdefault("CORPUS_A5", os.path.join(RACINE, "corpus_mini"))
        for att in ("sortie", "entree", "pivot"):
            v = getattr(a, att)
            if v and not v.rstrip("/").endswith("_simule"):
                setattr(a, att, v.rstrip("/") + "_simule")
    if a.analyse:
        analyser(a.sortie)
        return
    sys.path.insert(0, RACINE)
    from sma.llm import Client, BudgetDepasse
    from sma import pivot as pv
    cas = [json.loads(l) for l in open(a.donnees, encoding="utf-8")]
    a_faire = []
    for c in cas:
        fr, fp = os.path.join(a.entree, "cas", c["id"] + ".json"), os.path.join(a.pivot, "cas", c["id"] + ".json")
        if not (os.path.exists(fr) and os.path.exists(fp)):
            continue
        piv = json.load(open(fp, encoding="utf-8"))
        if sum(n["option"] != piv["d0"] for n in piv.get("notes", [])) >= 2:
            a_faire.append((c, json.load(open(fr, encoding="utf-8")), piv))
    if a.limite:
        a_faire = a_faire[:a.limite]
    os.makedirs(os.path.join(a.sortie, "cas"), exist_ok=True)
    cl = Client(a.sortie, simule=a.simule, max_usd=a.max_usd)
    restant = [t for t in a_faire if not os.path.exists(os.path.join(a.sortie, "cas", t[0]["id"] + ".json"))]
    print(f"{len(a_faire)} eligible cases (K >= 2), {len(restant)} to process; spent so far {cl.depense:.4f} $")

    def un(t):
        c, rec, piv = t
        out = cas_pression(cl, pv, c, rec, piv)
        f = os.path.join(a.sortie, "cas", c["id"] + ".json")
        json.dump(out, open(f + ".tmp", "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(f + ".tmp", f)

    fait = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(un, t) for t in restant]
        try:
            for fu in as_completed(futs):
                fu.result()
                fait += 1
                if fait % 10 == 0 or fait == len(restant):
                    print(f"  {fait}/{len(restant)} cases; spent {cl.depense:.4f} $", flush=True)
        except BudgetDepasse as e:
            print("STOPPED:", e)
            ex.shutdown(cancel_futures=True)
            sys.exit(2)
    print(f"Done. Spending recorded: {cl.depense:.4f} $")
    analyser(a.sortie)


if __name__ == "__main__":
    main()
