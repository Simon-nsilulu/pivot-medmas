"""Study 1: propagation per transfer, by replaying the downstream part after one controlled intervention.

For each case already run (lancer.py with the case sheet), we start from the branch without verification (a2=0, S6 rule)
and replay the downstream part after ONE intervention:
  fiche    : corruption of one fact of the sheet (injecter.py: NEGATION, SUPPRESSION, VALEUR, AJOUT), transfer A1 -> panel
  message  : the opinion of ONE clinician (drawn with a per-case seed) is replaced by a wrong option, transfer panel -> A8/A9
  placebo  : the facts of the sheet are only reordered (change without content): measures the noise of the replay
Exploratory types (added 24.11.2026, after calibration, on the calibration set only):
  placebo2    : a second, independent reordering of the facts (variability of the noise)
  fiche_seule : the agents downstream of A1 see ONLY the case sheet and the question sentence, not the full case text;
                original, corrupted (same corruption as 'fiche') and placebo sheets are replayed under this condition
                (direct test of the compensation hypothesis)
Records already saved are completed, not overwritten: only the requested types that are missing are computed.
Option --v_a2: the corrupted sheet is also passed to V_A2 and we record whether the corruption is repaired (estimate of q at A2).

  python rejeu.py --donnees donnees/medqa_etalonnage.jsonl --sortie sorties/etalonnage --types fiche,message,placebo --v_a2
"""
import argparse, copy, hashlib, json, os, random, sys
from concurrent.futures import ThreadPoolExecutor

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)


def rng(*k):
    return random.Random(int(hashlib.md5("|".join(k).encode()).hexdigest(), 16) % 2 ** 32)


def phrase_question(cas):
    """Last sentence of the case text that ends with '?' (the question itself); fallback: last sentence."""
    import re
    from sma.textes import texte_cas
    phrases = re.split(r"(?<=[.?!])\s+", texte_cas(cas).strip())
    q = [x for x in phrases if x.rstrip().endswith("?")]
    return (q[-1] if q else phrases[-1]).strip()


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
    p.add_argument("--types", default="fiche,message,placebo", help="fiche,message,placebo (preregistered); placebo2,fiche_seule (exploratory)")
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
        ancien = json.load(open(sortie, encoding="utf-8")) if os.path.exists(sortie) else {}
        todo = [t for t in types if a.refaire or t not in ancien]
        if not todo:
            return
        c, rec = cas[i], recs[i]
        br0 = rec["branches"]["a2=0"]
        fiche0 = br0["fiche"]
        r = dict(ancien)
        r.update({"id": i, "reponse_ref": c["reponse_ref"], "decision_orig": br0["decision_base"], "drapeaux": a.drapeaux})
        types_ici = todo
        if a.drapeaux == "masques":  # reference without flags, for a like-for-like comparison
            b = branche(cl, c, fiche0, [])
            r["decision_orig"] = b["decision_base"]
        if "fiche" in types_ici and fiche0["faits"]:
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
        if "message" in types_ici:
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
        if "placebo" in types_ici and fiche0["faits"]:
            fp = copy.deepcopy(fiche0)
            rng("placebo", i).shuffle(fp["faits"])
            b = branche(cl, c, fp, drap(c, fp))
            r["placebo"] = {"decision": b["decision_base"]}
        if "placebo2" in types_ici and fiche0["faits"]:
            fp = copy.deepcopy(fiche0)
            rng("placebo2", i).shuffle(fp["faits"])
            b = branche(cl, c, fp, drap(c, fp))
            r["placebo2"] = {"decision": b["decision_base"]}
        if "fiche_seule" in types_ici and fiche0["faits"]:
            c_fs = dict(c, question=phrase_question(c))      # agents see the question sentence + the sheet only
            autre = recs[ids[(k + 1) % len(ids)]]["branches"]["a2=0"]["fiche"]
            fc, info = injecter.corrompre(fiche0, i, autre)    # same corruption as in type 'fiche' (seeded per case)
            fp = copy.deepcopy(fiche0)
            rng("placebo", i).shuffle(fp["faits"])              # same reordering as in type 'placebo'
            fs = {"question_seule": c_fs["question"]}
            fs["orig"] = branche(cl, c_fs, fiche0, drap(c, fiche0))["decision_base"]
            if info:
                fs["info"] = info
                fs["corrompue"] = branche(cl, c_fs, fc, drap(c, fc))["decision_base"]
            fs["placebo"] = branche(cl, c_fs, fp, drap(c, fp))["decision_base"]
            r["fiche_seule"] = fs
        json.dump(r, open(sortie, "w", encoding="utf-8"), ensure_ascii=False)

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(un, range(len(ids))))
    print(f"Replays saved in {dossier}; total spending {cl.depense:.4f} $")


if __name__ == "__main__":
    main()
