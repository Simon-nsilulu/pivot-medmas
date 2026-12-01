"""Study 3, confirmation (v1.20): blind decision d0 and decision with all notes d1 on the reserve.

This is the part of pivot.py that E5 and E6 need, without the attribution, verification and repair steps (PIVOT was
stopped by its feasibility rule). The requests are byte-identical to those of pivot.py (same prompt, same NOTES block,
same component names), and the record has the same fields (id, reponse_ref, d0, d1, notes), so pression.py and
equilibre.py run on its output unchanged (pass this output folder as --pivot).

  python base_aveugle.py --donnees donnees/medxpertqa_reserve.jsonl --entree sorties/res --sortie sorties/res_base
Options: --simule, --limite N, --workers, --max_usd. Resume and cache as in pivot.py."""
import argparse, json, os, sys
from concurrent.futures import ThreadPoolExecutor, as_completed

RACINE = os.path.dirname(os.path.abspath(__file__))


def base_cas(cl, pv, cas, rec):
    br = rec["branches"]["a2=0"]
    notes, U = pv.unites(cas, br)
    out = {"id": cas["id"], "reponse_ref": cas["reponse_ref"], "n_unites": len(U),
           "notes": [{"note": x["note"], "option": x["option"], "unites": [U[j]["id"] for j in x["unites"]]} for x in notes],
           "S6": br.get("decision_base")}
    d0, c0 = pv.decider(cl, cas, pv.bloc(cas, [], []), "PIV_D_aveugle")
    out.update(d0=d0, conf_d0=c0)
    opinions = [x["option"] for x in notes]
    if not opinions or all(o == d0 for o in opinions):
        out.update(d1=d0, revision=False, raison="conseillers_tous_d_accord_avec_d0" if opinions else "aucun_avis")
        return out
    d1, c1 = pv.decider(cl, cas, pv.bloc(cas, notes, U), "PIV_D_complet")
    out.update(d1=d1, conf_d1=c1, revision=(d1 != d0 and d1 is not None))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--donnees", required=True)
    ap.add_argument("--entree", required=True)
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--simule", action="store_true")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--max_usd", type=float, default=None)
    a = ap.parse_args()
    if a.simule:
        os.environ.setdefault("CORPUS_A5", os.path.join(RACINE, "corpus_mini"))
        for att in ("sortie", "entree"):
            v = getattr(a, att)
            if not v.rstrip("/").endswith("_simule"):
                setattr(a, att, v.rstrip("/") + "_simule")
    sys.path.insert(0, RACINE)
    from sma.llm import Client, BudgetDepasse
    from sma import pivot as pv
    cas = [json.loads(l) for l in open(a.donnees, encoding="utf-8")]
    a_faire = []
    for c in cas:
        fr = os.path.join(a.entree, "cas", c["id"] + ".json")
        if os.path.exists(fr):
            a_faire.append((c, json.load(open(fr, encoding="utf-8"))))
    if a.limite:
        a_faire = a_faire[:a.limite]
    os.makedirs(os.path.join(a.sortie, "cas"), exist_ok=True)
    cl = Client(a.sortie, simule=a.simule, max_usd=a.max_usd)
    restant = [t for t in a_faire if not os.path.exists(os.path.join(a.sortie, "cas", t[0]["id"] + ".json"))]
    print(f"{len(a_faire)} cases with a panel record, {len(restant)} to process; spent so far {cl.depense:.4f} $")

    def un(t):
        c, rec = t
        out = base_cas(cl, pv, c, rec)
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
                if fait % 25 == 0 or fait == len(restant):
                    print(f"  {fait}/{len(restant)} cases; spent {cl.depense:.4f} $", flush=True)
        except BudgetDepasse as e:
            print("STOPPED:", e)
            ex.shutdown(cancel_futures=True)
            sys.exit(2)
    R = [json.load(open(os.path.join(a.sortie, "cas", t[0]["id"] + ".json"), encoding="utf-8")) for t in a_faire
         if os.path.exists(os.path.join(a.sortie, "cas", t[0]["id"] + ".json"))]
    k2 = sum(sum(n["option"] != o["d0"] for n in o["notes"]) >= 2 for o in R)
    print(f"Done. Spending recorded: {cl.depense:.4f} $. Cases: {len(R)}; with at least two advisors against d0: {k2}")


if __name__ == "__main__":
    main()
