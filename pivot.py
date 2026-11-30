"""Study 3 (v1.17): run PIVOT on cases already processed by lancer.py.

Step 1, run the system on the development set (configs S0 and S6 are enough):
  python lancer.py --donnees donnees/medxpertqa_dev.jsonl --sortie sorties/dev --configs S0,S6
Step 2, run PIVOT on those cases:
  python pivot.py --donnees donnees/medxpertqa_dev.jsonl --entree sorties/dev --sortie sorties/dev_pivot
Step 3, analyse (no call):
  python pivot_analyse.py --sortie sorties/dev_pivot

Options: --simule (no call, no cost, outputs in <sortie>_simule), --limite N, --workers, --max_usd,
--determinisme N (number of revision cases whose d1 is asked again without cache, default 50, 0 = skip),
--ablation_contexte (also run the verifier WITH the discussion on the candidates: ablation, extra cost).
Automatic resume: a case already saved is not recomputed; all calls are cached."""
import argparse, glob, hashlib, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed

RACINE = os.path.dirname(os.path.abspath(__file__))


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--donnees", required=True)
    ap.add_argument("--entree", required=True, help="output folder of lancer.py for the same questions")
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--simule", action="store_true")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--max_usd", type=float, default=None)
    ap.add_argument("--determinisme", type=int, default=50)
    ap.add_argument("--ablation_contexte", action="store_true")
    a = ap.parse_args()
    if a.simule:
        os.environ.setdefault("CORPUS_A5", os.path.join(RACINE, "corpus_mini"))
        for att in ("sortie", "entree"):
            v = getattr(a, att).rstrip("/")
            if not v.endswith("_simule"):
                setattr(a, att, v + "_simule")
    sys.path.insert(0, RACINE)
    from sma.llm import Client, BudgetDepasse
    from sma import pivot as pv

    cas = [json.loads(l) for l in open(a.donnees, encoding="utf-8")]
    if a.limite:
        cas = cas[:a.limite]
    recs = {}
    for c in cas:
        f = os.path.join(a.entree, "cas", c["id"] + ".json")
        if os.path.exists(f):
            r = json.load(open(f, encoding="utf-8"))
            if "branches" in r:
                recs[c["id"]] = r
    manquants = [c["id"] for c in cas if c["id"] not in recs]
    if manquants:
        print(f"WARNING: {len(manquants)} cases have no lancer.py record with S6 in {a.entree}; they are skipped "
              f"(first: {manquants[:3]}). Run lancer.py first.")
    cas = [c for c in cas if c["id"] in recs]
    os.makedirs(os.path.join(a.sortie, "cas"), exist_ok=True)
    cl = Client(a.sortie, simule=a.simule, max_usd=a.max_usd)
    invites = {n: sha(os.path.join(RACINE, "prompts", n + ".txt")) for n in ("pivot_decideur", "pivot_verificateur")}
    json.dump({"etude": "3 PIVOT", "version": "1.17", "donnees": a.donnees, "sha_donnees": sha(a.donnees), "entree": a.entree,
               "simule": a.simule, "K": pv.K, "K_TEST": pv.K_TEST, "M": pv.M, "seuil_relatif": pv.SEUIL_RELATIF, "L1": pv.L1,
               "decideur": cl.cfg[cl.cfg["attribution_roles"]["PIV_D"]]["id"],
               "verificateur": cl.cfg[cl.cfg["attribution_roles"]["PIV_V"]]["id"], "sha_consignes": invites,
               "ablation_contexte": a.ablation_contexte, "debut": time.strftime("%Y-%m-%d %H:%M:%S")},
              open(os.path.join(a.sortie, "execution.json"), "w"), indent=1)
    a_faire = [c for c in cas if not os.path.exists(os.path.join(a.sortie, "cas", c["id"] + ".json"))]
    print(f"{len(cas)} cases, {len(a_faire)} to process; spending already recorded: {cl.depense:.4f} $")

    def un(c):
        out = pv.pivot_cas(cl, c, recs[c["id"]], ablation_contexte=a.ablation_contexte)
        f = os.path.join(a.sortie, "cas", c["id"] + ".json")
        json.dump(out, open(f + ".tmp", "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(f + ".tmp", f)

    fait = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(un, c) for c in a_faire]
        try:
            for fu in as_completed(futs):
                fu.result()
                fait += 1
                if fait % 10 == 0 or fait == len(a_faire):
                    print(f"  {fait}/{len(a_faire)} cases; spent {cl.depense:.4f} $", flush=True)
        except BudgetDepasse as e:
            print("STOPPED:", e)
            ex.shutdown(cancel_futures=True)
            sys.exit(2)

    # determinism check: d1 asked again, cache bypassed, on the first N revision cases (sorted by id)
    if a.determinisme:
        par_id = {c["id"]: c for c in cas}
        rev = []
        for f in sorted(glob.glob(os.path.join(a.sortie, "cas", "*.json"))):
            o = json.load(open(f, encoding="utf-8"))
            if o.get("revision") and o["id"] in par_id:
                rev.append(o)
        rev = rev[:a.determinisme]
        res = []
        for o in rev:
            c = par_id[o["id"]]
            notes, U = pv.unites(c, recs[o["id"]]["branches"]["a2=0"])
            d1b = pv.decider(cl, c, pv.bloc(c, notes, U), "PIV_D_complet_relance", variante="relance1")[0]
            res.append({"id": o["id"], "d1": o["d1"], "d1_relance": d1b, "identique": d1b == o["d1"]})
        n = len(res)
        k = sum(not r["identique"] for r in res)
        json.dump({"n": n, "divergents": k, "taux": (k / n) if n else None, "detail": res},
                  open(os.path.join(a.sortie, "determinisme.json"), "w"), indent=1)
        print(f"Determinism check: {k}/{n} revision decisions changed when asked again without cache.")
    print(f"Done. Total spending recorded: {cl.depense:.4f} $")


if __name__ == "__main__":
    main()
