"""Unit tests of study 3 (PIVOT), no model call: python -m pytest -q tests"""
import json, os, re, sys
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.environ.setdefault("CORPUS_A5", os.path.join(RACINE, "corpus_mini"))
from sma import pivot as pv
from sma.llm import charger_modeles

CAS = {"id": "t-pivot", "question": "A 67-year-old man has fever of 39.2 C and a productive cough. What is the diagnosis?",
       "options": {"A": "Pneumonia", "B": "Myocardial infarction", "C": "Renal failure"}, "reponse_ref": "A"}
BR = {"fiche": {"faits": [{"id": "F1", "nom": "fever"}]},
      "panel": [{"answer": "B", "rationale": "Troponin is typically normal in pneumonia. PIVOTAL chest pain radiates to the arm. F1 is minor."},
                {"answer": "A", "rationale": "Fever and cough point to infection. Consolidation is likely."},
                {"answer": "B", "rationale": "Age is a cardiac risk factor."}],
      "conflit": "REPONSE", "decision_base": "B"}
REC = {"branches": {"a2=0": BR}, "S0": {"M4": {"answer": "A"}}}


def test_phrases_et_fusion():
    assert pv.phrases("First claim here. Second claim there. Ok.") == ["First claim here.", "Second claim there. Ok."]
    assert pv.phrases("") == []


def test_unites_anonymes_et_faits_expanses():
    notes, U = pv.unites(CAS, BR)
    assert len(notes) == 3 and len(U) == 6
    assert any("F1 (fever)" in u["texte"] for u in U)
    assert pv.unites(CAS, BR) == (notes, U)          # order fixed per case


def test_bloc_masque_remplacement_annotation():
    notes, U = pv.unites(CAS, BR)
    j = next(i for i, u in enumerate(U) if "PIVOTAL" in u["texte"])
    m = [1] * len(U); m[j] = 0
    assert "PIVOTAL" not in pv.bloc(CAS, notes, U, masque=m)
    assert "favours option B" in pv.bloc(CAS, notes, U, masque=[0] * len(U))   # stance lines kept
    assert "PIVOTAL" not in pv.bloc(CAS, notes, U, remplace={j: pv.filler(U[j]["texte"])})
    assert "independent check of" in pv.bloc(CAS, notes, U, annotations={j: "contradicted"})
    assert "reconsider" in pv.bloc(CAS, notes, U, reflexion=True)


def test_surrogate_retrouve_la_phrase_pivot():
    import random
    rng = random.Random(1)
    X = pv.masques(8, 32, rng)
    y = [x[2] for x in X]                      # the decision follows sentence 3 only
    w, b = pv.logistique_l1(X + [[1] * 8, [0] * 8], y + [1, 0])
    assert pv.candidats(w) == [2]


class FauxClient:
    """Decider: answers B if the PIVOTAL sentence is shown without an objection, A otherwise.
    Verifier: contradicts the PIVOTAL sentence with passage 1, says UNVERIFIABLE otherwise."""
    def __init__(self):
        self.cfg = charger_modeles()
        self.appels = []

    def appeler(self, modele, messages, composant, cas_id, max_tokens=700, temperature=None, echantillon=0, meta=None, variante=None):
        u = messages[1]["content"]
        self.appels.append(composant)
        if "ROLE: PIV_V" in messages[0]["content"]:
            enonce = u.split("STATEMENT TO CHECK:")[1]
            v = "CONTRADICTED" if "PIVOTAL" in enonce.split("REFERENCE PASSAGES")[0] else "UNVERIFIABLE"
            return json.dumps({"verdict": v, "passages": [1] if v == "CONTRADICTED" else [], "case_quote": "", "rationale": "x"})
        montre = re.search(r"\] PIVOTAL[^\n]*", u) is not None
        objection = "independent check of" in u
        return json.dumps({"answer": "B" if (montre and not objection) else "A", "rationale": "x", "confidence": 70})


def test_pivot_cas_bout_en_bout():
    cl = FauxClient()
    o = pv.pivot_cas(cl, CAS, REC, k_sc=2)
    assert o["d0"] == "A" and o["d1"] == "B" and o["revision"]
    notes, U = pv.unites(CAS, BR)
    jp = next(u["id"] for u in U if "PIVOTAL" in u["texte"])
    assert o["attribution"]["candidats"][0] == jp
    assert o["pivots"]["confirme"] and o["pivots"]["placebo_stable"] and o["pivots"]["corrige_placebo"]
    assert o["verification"]["contredits"] == [jp] and o["d2"] == "A"      # repaired
    assert o["d2_alea"] == "B"                                              # random control misses the pivot
    assert o["s"] == "A" and o["r"] == "A"                                  # neither stance nor reflection reproduce it


def test_contradiction_non_etayee_ne_compte_pas():
    class C(FauxClient):
        def appeler(self, modele, messages, *a, **k):
            if "ROLE: PIV_V" in messages[0]["content"]:
                return json.dumps({"verdict": "CONTRADICTED", "passages": [99], "case_quote": "not in the case at all", "rationale": "x"})
            return super().appeler(modele, messages, *a, **k)
    v = pv.verifier(C(), CAS, "Some statement.")
    assert v["verdict"] == "CONTRADICTED" and not v["contredit"] and v["contredit_non_etaye"]


def test_e5_sous_ensembles_et_renumerotation():
    import pression
    opp = [{"note": 2, "option": "B", "unites": [0]}, {"note": 3, "option": "C", "unites": [1]}, {"note": 1, "option": "B", "unites": [2]}]
    s = list(pression.sous_ensembles(opp))
    assert [k for k, _ in s] == [1, 1, 1, 2, 2, 2, 3]
    assert [n["note"] for n in pression.renumeroter(s[3][1])] == [1, 2]


def test_e6_blocs_ajout_placebo_et_extraits():
    import equilibre as eq
    notes, U = pv.unites(CAS, BR)
    opp = eq.renumeroter([n for n in notes if n["option"] != "A"])
    b0 = pv.bloc(CAS, opp, U)
    phr = ["Fever and cough suggest pneumonia.", "Chest pain is atypical."]
    n1, U1 = eq.ajouter_note(pv, U, opp, "A", phr, 1)
    b1 = eq.bloc_notes(pv, CAS, n1, U1)
    assert [n["note"] for n in n1] == [1, 2, 3] and n1[1]["option"] == "A"
    assert "Note 2. A colleague favours option A" in b1 and "[S7] Fever and cough" in b1
    for u in U:                                    # the opposing sentences keep their identifiers and text
        if u["note"] is not None and any(U.index(u) in n["unites"] for n in opp):
            assert f"[{u['id']}] {u['texte']}" in b0 and f"[{u['id']}] {u['texte']}" in b1
    n2, U2 = eq.ajouter_note(pv, U, opp, eq.SENTINELLE, [pv.filler(p) for p in phr], 1)
    b2 = eq.bloc_notes(pv, CAS, n2, U2)
    assert eq.SENTINELLE not in b2 and "does not favour any option" in b2 and "pneumonia" not in b2.split("Note 2.")[1].split("Note 3.")[0]
    assert abs(len(b2) - len(b1)) < 60             # length placebo of about the same size
    E = [{"id": "x1", "livre": "Book", "texte": "Pneumonia presents with fever and productive cough.", "requete_option": "A"}]
    assert "[E1] (Book) Pneumonia" in eq.bloc_extraits(pv, E)
    pl = eq.bloc_extraits(pv, E, placebo=True)
    assert "Pneumonia" not in pl and pl.startswith(eq.ENTETE_EXTRAITS)


def test_confirmation_holm_mcnemar_bootstrap():
    import confirmation_analyse as ca
    assert [round(x, 3) for x in ca.holm([0.01, 0.04, 0.03, 0.005])] == [0.03, 0.06, 0.06, 0.02]
    assert abs(ca.mcnemar_unilateral(32, 50) - 0.0299) < 0.001          # development value of H4
    assert ca.mcnemar_unilateral(0, 0) == 1.0
    assert ca.p_sup([1, 1, 1, 1]) < 0.001 and ca.p_sup([-1, -1, 0, 0]) > 0.99


def test_base_aveugle_memes_requetes_que_pivot():
    import base_aveugle as ba
    from sma.llm import Client
    import tempfile
    cl = Client(tempfile.mkdtemp(), simule=True, max_usd=1)
    out = ba.base_cas(cl, pv, CAS, REC)
    assert "d0" in out and [n["option"] for n in out["notes"]] == [n["option"] for n in pv.unites(CAS, BR)[0]]
    comp = [json.loads(l)["composant"] for l in open(cl.journal, encoding="utf-8")]
    assert comp[0] == "PIV_D_aveugle" and (out["d1"] == out["d0"] or "PIV_D_complet" in comp)
