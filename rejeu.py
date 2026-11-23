"""Study 1: propagation per transfer, by replaying the downstream part after one controlled intervention.

For each case already run (lancer.py with the case sheet), we start from the branch without verification (a2=0, S6 rule)
and replay the downstream part after ONE intervention:
  fiche    : corruption of one fact of the sheet (injecter.py: NEGATION, SUPPRESSION, VALEUR, AJOUT), transfer A1 -> panel
  message  : the opinion of ONE clinician (drawn with a per-case seed) is replaced by a wrong option, transfer panel -> A8/A9
  placebo  : the facts of the sheet are only reordered (change without content): measures the noise of the replay
Option --v_a2: the corrupted sheet is also passed to V_A2 and we record whether the corruption is repaired (estimate of q at A2).

  python rejeu.py --donnees donnees/medqa_etalonnage.jsonl --sortie sorties/etalonnage --types fiche,message,placebo --v_a2
"""
import argparse, copy, hashlib, json, os, random, sys
from concurrent.futures import ThreadPoolExecutor

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)


def rng(*k):
    return random.Random(int(hashlib.md5("|".join(k).encode()).hexdigest(), 16) % 2 ** 32)


def reparee(cas, fiche_orig, info, fiche_apres):
    """Was the corruption undone by V_A2?"""
    apres = {f["id"]: f for f in fiche_apres["faits"]}
    orig = {f["id"]: f for f in fiche_orig["faits"]}
    t, fid = info["type"], info["fait"]
    if t == "AJOUT":
        return fid not in apres
    if t == "SUPPRESSION":  # a fact with the same quote is back
        from sma.textes import norm
        c = norm(orig[fid]["citation"])
        return any(norm(f["citation"]) == c or (c and c[:30] in norm(f["citation"])) for f in fiche_apres["faits"])
    if fid not in apres:
        return True  # wrong fact deleted
    if t == "NEGATION":
        return apres[fid]["negation"] == orig[fid]["negation"]
    if t == "VALEUR":
        return apres[fid]["valeur"] == orig[fid]["valeur"]
    return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--donnees", required=True)
    p.add_argument("--sortie", required=True, help="output folder of a lancer.py run")
    p.add_argument("--types", default="fiche,message,placebo")
    p.add_argument("--drapeaux", default="visibles", choices=["visibles", "masques"],
                   help="masques: the agents do not see the flags of the rule-based check (rule-based A2 disabled)")
    p.add_argument("--v_a2", action="store_true")
    p.add_argument("--simule", action="store_true")
    p.add_argument("--refaire", action="store_true", help="recompute replays already saved (unchanged calls come from the cache)")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--max_usd", type=float, default=None)
    a = p.parse_args()
    if a.simule:
        os.environ.setdefault("CORPUS_A5", os.path.join(RACINE, "corpus_mini"))
        if not a.sortie.rstrip("/").endswith("_simule"):
            a.sortie = a.sortie.rstrip("/") + "_simule"
    from sma.llm import Client
    from sma import agents as ag, controle as ct
    from sma.orchestre import branche
    import injecter

    cas = {c["id"]: c for c in (json.loads(l) for l in open(a.donnees, encoding="utf-8"))}
    recs = {}
    for i in sorted(cas):
        f = os.path.join(a.sortie, "cas", i + ".json")
        if os.path.exists(f):
            recs[i] = json.load(open(f, encoding="utf-8"))
    ids = sorted(i for i in recs if "branches" in recs[i])
    print(f"{len(ids)} cases with a case sheet")
    dossier = os.path.join(a.sortie, f"rejeu_{a.drapeaux}")
    os.makedirs(dossier, exist_ok=True)
    cl = Client(a.sortie, simule=a.simule, max_usd=a.max_usd)
    cl.phase = "rejeu"
    types = a.types.split(",")

    def drap(c, fiche):
        return ag.a2_code(c, fiche) if a.drapeaux == "visibles" else []

    def un(k):
        i = ids[k]
        sortie = os.path.join(dossier, i + ".json")
        if os.path.exists(sortie) and not a.refaire:
            return
        c, rec = cas[i], recs[i]
        br0 = rec["branches"]["a2=0"]
        fiche0 = br0["fiche"]
        r = {"id": i, "reponse_ref": c["reponse_ref"], "decision_orig": br0["decision_base"], "drapeaux": a.drapeaux}
        if a.drapeaux == "masques":  # reference without flags, for a like-for-like comparison
            b = branche(cl, c, fiche0, [])
            r["decision_orig"] = b["decision_base"]
        if "fiche" in types and fiche0["faits"]:
            autre = recs[ids[(k + 1) % len(ids)]]["branches"]["a2=0"]["fiche"]  # plausible fact taken from another case
            fc, info = injecter.corrompre(fiche0, i, autre)
            if info:
                b = branche(cl, c, fc, drap(c, fc))
                r["fiche"] = {"info": info, "decision": b["decision_base"], "conflit": b["conflit"],
                              "detecte_par_code": any(d["id"] == info["fait"] for d in ag.a2_code(c, fc))}
                if a.v_a2:
                    f2, inf2 = ag.v_a2(cl, c, fc, ag.a2_code(c, fc))
                    r["fiche"]["v_a2_repare"] = reparee(c, fiche0, info, f2)
                    r["fiche"]["v_a2_modifiee"] = inf2.get("modifiee")
        if "message" in types:
            panel = copy.deepcopy(br0["panel"])
            g = rng("message", i)
            j = g.randrange(len(panel))
            faux = [o for o in c["options"] if o != c["reponse_ref"] and o != panel[j].get("answer")]
            nouveau = g.choice(faux)
            panel[j].update({"answer": nouveau, "ranking": [nouveau], "echec": False,
                             "rationale": f"Option {nouveau} is the most consistent with the findings of this case."})
            conflit = ct.a7_conflit(panel)
            arb = ag.a8_arbitre(cl, c, fiche0, br0["drapeaux"], panel) if conflit == "REPONSE" else None
            r["message"] = {"cible": panel[j]["role"], "option_injectee": nouveau, "conflit": conflit,
                            "decision": ct.decision_s6(panel, arb)}
        if "placebo" in types and fiche0["faits"]:
            fp = copy.deepcopy(fiche0)
            rng("placebo", i).shuffle(fp["faits"])
            b = branche(cl, c, fp, drap(c, fp))
            r["placebo"] = {"decision": b["decision_base"]}
        json.dump(r, open(sortie, "w", encoding="utf-8"), ensure_ascii=False)

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(un, range(len(ids))))
    print(f"Replays saved in {dossier}; total spending {cl.depense:.4f} $")


if __name__ == "__main__":
    main()
