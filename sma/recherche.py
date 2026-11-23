"""Access to the A5 corpus (MedRAG Textbooks, BM25) through sources_a5.py, with a query memo (identical results on replay)."""
import os, sys, threading
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
_memo, _verrou = {}, threading.Lock()


def chercher(requete, k=3):
    cle = (requete, k)
    with _verrou:  # loading the index (once) and BM25 scoring are not thread-safe
        if cle not in _memo:
            import sources_a5
            _memo[cle] = sources_a5.chercher(requete, k)
        return _memo[cle]
