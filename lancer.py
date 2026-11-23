"""Run the system on a file of questions.

Examples:
  python lancer.py --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote --configs S0,S1,S2,S3,S5,arbre --simule
  python lancer.py --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote --configs S0,S1,S2,S3,S5,arbre --limite 5

Configurations: S0 (each model alone), S1 (M1, k samples + vote), S2 (panel M1 x 3 roles), S3 (panel M1/M2/M3),
S4 and S6 (with the case sheet; always computed once the sheet is), S5 (open debate), arbre (verifications A2/A7/A10).
Automatic resume: a case already saved is not recomputed. Key: OPENROUTER_API_KEY variable. Limit: MAX_USD."""
import argparse, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed

RACINE = os.path.dirname(os.path.abspath(__file__))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--donnees", required=True)
    p.add_argument("--sortie", required=True)
    p.add_argument("--configs", default="S0,S1,S2,S3,S5,arbre")
    p.add_argument("--simule", action="store_true", help="simulated mode: no real call, no spending")
    p.add_argument("--limite", type=int, default=0, help="process only the first N cases")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--k_s1", type=int, default=5)
    p.add_argument("--max_usd", type=float, default=None)
    p.add_argument("--s0", default="M1,M2,M3,M4", help="models run alone in S0 (e.g. M5 to test a candidate model)")
    p.add_argument("--refaire", action="store_true",
                   help="recompute every case even if already saved; unchanged calls are read from the cache (no cost)")
    a = p.parse_args()
    if a.simule:
        os.environ.setdefault("CORPUS_A5", os.path.join(RACINE, "corpus_mini"))
        if not a.sortie.rstrip("/").endswith("_simule"):
            a.sortie = a.sortie.rstrip("/") + "_simule"   # never mix simulated and real outputs
    sys.path.insert(0, RACINE)
    from sma.llm import Client, BudgetDepasse
    from sma.orchestre import executer_cas

    cas = [json.loads(l) for l in open(a.donnees, encoding="utf-8")]
    if a.limite:
        cas = cas[:a.limite]
    os.makedirs(os.path.join(a.sortie, "cas"), exist_ok=True)
    cl = Client(a.sortie, simule=a.simule, max_usd=a.max_usd)
    configs = set(a.configs.split(","))
    json.dump({"donnees": a.donnees, "configs": sorted(configs), "simule": a.simule, "k_s1": a.k_s1,
               "modeles": {k: cl.cfg[k]["id"] for k in ("M1", "M2", "M3", "M4")}, "debut": time.strftime("%Y-%m-%d %H:%M:%S")},
              open(os.path.join(a.sortie, "execution.json"), "w"), indent=1)
    a_faire = cas if a.refaire else [c for c in cas if not os.path.exists(os.path.join(a.sortie, "cas", c["id"] + ".json"))]
    print(f"{len(cas)} cases, {len(a_faire)} to process; spending already recorded: {cl.depense:.4f} $")

    def un(c):
        rec = executer_cas(cl, c, configs, a.k_s1, a.s0.split(","))
        f = os.path.join(a.sortie, "cas", c["id"] + ".json")
        json.dump(rec, open(f + ".tmp", "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(f + ".tmp", f)
        return c["id"]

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
    print(f"Done. Total spending recorded: {cl.depense:.4f} $")


if __name__ == "__main__":
    main()
