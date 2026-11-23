"""Corpus of agent A5: MedRAG "Textbooks" = 125,847 snippets from 18 reference medical textbooks (USMLE),
from the MedQA collection (github.com/jind11/MedQA). Hugging Face: huggingface.co/datasets/MedRAG/textbooks (~212 MB).
  python sources_a5.py telecharger            -> corpus/*.jsonl (18 files)
  python sources_a5.py chercher "query" [k]   -> the k most relevant snippets (BM25)
The corpus README states no licence: research use only, do not redistribute the corpus."""
import os, sys, json, re, pickle
LIVRES = ["Anatomy_Gray", "Biochemistry_Lippincott", "Cell_Biology_Alberts", "First_Aid_Step1", "First_Aid_Step2",
          "Gynecology_Novak", "Histology_Ross", "Immunology_Janeway", "InternalMed_Harrison", "Neurology_Adams",
          "Obstentrics_Williams", "Pathology_Robbins", "Pathoma_Husain", "Pediatrics_Nelson", "Pharmacology_Katzung",
          "Physiology_Levy", "Psichiatry_DSM-5", "Surgery_Schwartz"]          # exact file names on Hugging Face
URL = "https://huggingface.co/datasets/MedRAG/textbooks/resolve/main/chunk/{}.jsonl"
DIR = os.environ.get("CORPUS_A5", os.path.join(os.path.dirname(os.path.abspath(__file__)), "corpus"))
TOK = re.compile(r"[a-z0-9]+")
def tok(t): return TOK.findall(t.lower())
def fichier_complet(p):
    """True if every line of the file is valid JSON with the expected fields (detects truncated downloads)."""
    try:
        n = 0
        with open(p, encoding="utf-8") as f:
            for l in f:
                if l.strip():
                    d = json.loads(l); d["id"], d["title"], d["content"]; n += 1
        return n > 0
    except Exception:
        return False
def _un_fichier(url, p, essais=8):
    """Download to <p>.part with resume (HTTP Range) and retries, check the size, then rename atomically."""
    import time, requests
    part = p + ".part"
    for i in range(essais):
        try:
            deja = os.path.getsize(part) if os.path.exists(part) else 0
            entetes = {"Range": f"bytes={deja}-"} if deja else {}
            with requests.get(url, headers=entetes, stream=True, timeout=60) as r:
                if r.status_code == 416:            # already complete
                    break
                if deja and r.status_code != 206:   # server ignored the resume request: start again
                    deja = 0
                r.raise_for_status()
                total = deja + int(r.headers.get("Content-Length", 0))
                with open(part, "ab" if deja else "wb") as f:
                    for bloc in r.iter_content(1 << 16):
                        f.write(bloc)
            if os.path.getsize(part) >= total > 0 or (total == 0 and fichier_complet(part)):
                break
            print(f"  incomplete ({os.path.getsize(part)} / {total} bytes), resuming...")
        except Exception as e:
            print(f"  attempt {i + 1}/{essais} interrupted: {e!r}; resuming in {2 ** min(i, 5)} s")
            time.sleep(2 ** min(i, 5))
    if not fichier_complet(part):
        raise SystemExit(f"Download of {os.path.basename(p)} still incomplete after {essais} attempts. Run the command again.")
    os.replace(part, p)
def telecharger():
    """Download the 18 files. Existing but truncated files (e.g. from an interrupted earlier run) are downloaded again."""
    os.makedirs(DIR, exist_ok=True)
    nouveau = False
    for b in LIVRES:
        p = os.path.join(DIR, b + ".jsonl")
        if os.path.exists(p) and fichier_complet(p):
            print("ok         ", b); continue
        if os.path.exists(p):
            print("truncated  ", b, "-> downloading again"); os.remove(p)
        print("downloading", b); _un_fichier(URL.format(b), p); nouveau = True
    idx = os.path.join(DIR, "bm25.pkl")
    if nouveau and os.path.exists(idx):
        os.remove(idx)  # the index must be rebuilt from the complete files
    print(f"All {len(LIVRES)} files are complete.")
def charger():
    idx = os.path.join(DIR, "bm25.pkl")
    if os.path.exists(idx): return pickle.load(open(idx, "rb"))
    from rank_bm25 import BM25Okapi
    docs = []
    for f in sorted(os.listdir(DIR)):
        if f.endswith(".jsonl"):
            for l in open(os.path.join(DIR, f)):
                d = json.loads(l); docs.append((d["id"], d["title"], d["content"]))
    bm = BM25Okapi([tok(t + " " + c) for _, t, c in docs]); pickle.dump((bm, docs), open(idx, "wb")); return bm, docs
_C = None
def chercher(requete, k=3):
    global _C
    if _C is None: _C = charger()
    bm, docs = _C; sc = bm.get_scores(tok(requete)); top = sorted(range(len(docs)), key=lambda i: -sc[i])[:k]
    return [dict(id=docs[i][0], livre=docs[i][1], texte=docs[i][2], score=float(sc[i])) for i in top]
if __name__ == "__main__":
    if sys.argv[1] == "telecharger": telecharger()
    else:
        for r in chercher(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3): print(r["livre"], round(r["score"], 2), r["texte"][:200])
