"""MedXpertQA-R pilot (and, if adopted as main benchmark, calibration and test), drawn from the SAME shuffled order as
preparer_donnees_texte.py (seed 2026, MedAgentsBench commit 2e0ee957), AFTER the 300 questions already reserved for the
shift set: the files are therefore disjoint from medxpertqa_decalage.jsonl.

  python preparer_medxpertqa.py <path>/medagents-benchmark/data            -> donnees/medxpertqa_pilote.jsonl (50)
  python preparer_medxpertqa.py <path>/medagents-benchmark/data --tout     -> also medxpertqa_etalonnage (300) and medxpertqa_test (500)
  python preparer_medxpertqa.py <path>/medagents-benchmark/data --dev      -> medxpertqa_dev (300, study 3 PIVOT); the reserve is only counted
  python preparer_medxpertqa.py <path>/medagents-benchmark/data --reserve  -> medxpertqa_reserve (study 3 confirmation, after the preregistration)
Source files: data/medqa/test.jsonl and data/medxpertqa-r/test.jsonl of the repository at that commit."""
import ast, hashlib, json, os, random, sys
src = sys.argv[1]
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "donnees")


def lire(p):
    L = []
    for l in open(p, encoding="utf-8"):
        if l.strip():
            x = json.loads(l); o = x["options"]; x["options"] = ast.literal_eval(o) if isinstance(o, str) else o; L.append(x)
    return L


def ecrire(L, nom):
    p = os.path.join(out, nom)
    with open(p, "w", encoding="utf-8", newline="\n") as f:   # LF on every OS: same bytes, same SHA-256
        for x in L:
            f.write(json.dumps(dict(id=f"medxpertqa-{x['realidx']}", banc="medxpertqa", etape=x.get("meta_info", ""), question=x["question"],
                                    options=x["options"], reponse_ref=x["answer_idx"], reponse_ref_texte=x["answer"]), ensure_ascii=False) + "\n")
    print(f"{nom}: {len(L)} questions, sha256 {hashlib.sha256(open(p, 'rb').read()).hexdigest()}")


# replay exactly the random draws of preparer_donnees_texte.py
rng = random.Random(2026)
mq = lire(os.path.join(src, "medqa", "test.jsonl")); par = {}
for x in mq: par.setdefault(x["meta_info"], []).append(x)
for k in sorted(par):
    rng.shuffle(par[k])
mx = lire(os.path.join(src, "medxpertqa-r", "test.jsonl")); rng.shuffle(mx)
# mx[:300] = medxpertqa_decalage.jsonl (already distributed); the rest is new
ecrire(mx[300:350], "medxpertqa_pilote.jsonl")
if "--tout" in sys.argv:
    ecrire(mx[350:650], "medxpertqa_etalonnage.jsonl")
    ecrire(mx[650:1150], "medxpertqa_test.jsonl")
if "--dev" in sys.argv:
    # study 3 (PIVOT, v1.17): the next 300 questions of the same frozen order are the development set.
    # Everything after them is the reserve for the confirmatory test: it is counted here but NOT written,
    # so it cannot be opened by mistake before the preregistration.
    ecrire(mx[1150:1450], "medxpertqa_dev.jsonl")
    reserve = mx[1450:]
    print(f"Confirmatory reserve (not written): {len(reserve)} questions, "
          f"sha256 of their ids {hashlib.sha256(' '.join(str(x['realidx']) for x in reserve).encode()).hexdigest()}")
if "--reserve" in sys.argv:
    # study 3, confirmation (v1.20): the reserve is written only after the preregistration has been committed,
    # tagged and pushed. The id hash printed here must equal the one recorded on 30.11.2026 (5d054721...).
    reserve = mx[1450:]
    print(f"Reserve ids sha256 {hashlib.sha256(' '.join(str(x['realidx']) for x in reserve).encode()).hexdigest()}")
    ecrire(reserve, "medxpertqa_reserve.jsonl")
