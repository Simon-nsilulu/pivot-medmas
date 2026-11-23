"""Unit tests (no model call): python -m pytest -q tests"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sma.textes import extraire_json, lettre, dans_le_texte, consigne
from sma import agents as ag, controle as ct, politique as po
import injecter

CAS = {"id": "t1", "question": "A 67-year-old man has fever of 39.2 C. He denies chest pain. Serum creatinine is 1.8 mg/dL. What is the diagnosis?",
       "options": {"A": "Pneumonia", "B": "Myocardial infarction", "C": "Renal failure", "D": "Gout"}, "reponse_ref": "A"}


def test_extraire_json_tolerant():
    assert extraire_json('Sure!\n```json\n{"answer": "B", "x": "a } b"}\n```') == {"answer": "B", "x": "a } b"}
    assert extraire_json("no json here") is None
    assert extraire_json('{"a": 1} then {"b": 2}') == {"a": 1}


def test_lettre():
    o = CAS["options"]
    assert lettre("B", o) == "B" and lettre("(c)", o) == "C" and lettre("D. Gout", o) == "D"
    assert lettre("Pneumonia", o) == "A" and lettre("E", o) is None and lettre(None, o) is None


def test_citation():
    assert dans_le_texte("denies  chest pain", CAS["question"])
    assert not dans_le_texte("reports chest pain", CAS["question"])


def test_a2_code_drapeaux():
    fiche = {"faits": [
        {"id": "F1", "type": "age", "nom": "age", "valeur": 67, "unite": "years", "citation": "A 67-year-old man", "negation": False},
        {"id": "F2", "type": "symptome", "nom": "chest pain", "valeur": None, "unite": None, "citation": "denies chest pain", "negation": False},
        {"id": "F3", "type": "biologie", "nom": "creatinine", "valeur": 18.0, "unite": "mg/dL", "citation": "Serum creatinine is 1.8 mg/dL", "negation": False},
        {"id": "F4", "type": "antecedent", "nom": "diabetes", "valeur": None, "unite": None, "citation": "", "negation": False}]}
    d = {(x["id"], x["drapeau"]) for x in ag.a2_code(CAS, fiche)}
    assert ("F2", "negation_incoherente") in d and ("F3", "valeur_absente_de_la_citation") in d and ("F4", "citation_absente") in d
    assert not any(i == "F1" for i, _ in d)


def test_injection_reproductible_et_detectee():
    fiche = {"faits": [{"id": "F1", "type": "biologie", "nom": "creatinine", "valeur": 1.8, "unite": "mg/dL",
                        "citation": "Serum creatinine is 1.8 mg/dL", "negation": False}]}
    a, ia = injecter.corrompre(fiche, "t1", None)
    b, ib = injecter.corrompre(fiche, "t1", None)
    assert ia == ib and a == b and ia["type"] == "VALEUR"
    assert any(x["drapeau"] == "valeur_absente_de_la_citation" for x in ag.a2_code(CAS, a))


def test_consignes_completes():
    for nom in ["a1_fiche", "a5_requete"]:
        m = consigne(nom, CASE="x", OPTIONS="A. y") if nom == "a5_requete" else consigne(nom, CASE="x")
        assert m[0]["role"] == "system" and "ROLE:" in m[0]["content"]


def test_vote_et_conflit():
    p = [{"answer": "A", "confidence": 80, "role": "A4"}, {"answer": "B", "confidence": 90, "role": "A5"}, {"answer": "A", "confidence": 40, "role": "A6"}]
    assert ct.vote(p) == "A" and ct.a7_conflit(p) == "REPONSE"
    assert ct.a7_conflit([{"answer": "A", "confidence": 90}] * 3) == "AUCUN"
    assert ct.a7_conflit([{"answer": "A", "confidence": 90}, {"answer": "A", "confidence": 30}]) == "CONFIANCE"


def test_arguments_anonymes_sans_compte():
    p = [{"answer": "A", "rationale": "r1", "facts_used": ["F1"]}, {"answer": "A", "rationale": "r1", "facts_used": ["F1"]},
         {"answer": "B", "rationale": "r2", "facts_used": []}]
    t = ag.arguments_anonymes(CAS, p)
    assert t.count("Argument for option A") == 1 and "A4" not in t


def test_suivre_arbre():
    br = lambda dec: {"fiche": {"faits": []}, "drapeaux": [], "panel": [{"answer": dec, "confidence": 50, "role": "A4"}],
                      "conflit": "AUCUN", "arbitre": None, "decision_base": dec, "v7": {"answer": "C"},
                      "finales": {"a7=0": {"a10=0": dec, "a10=1": "D"}, "a7=1": {"a10=0": "C", "a10=1": "A"}}}
    rec = {"id": "t1", "reponse_ref": "A", "branches": {"a2=0": br("B"), "a2=1": br("A")}}
    assert po.suivre(rec, lambda k, s, r: False) == ("B", 0, (0, 0, 0))
    assert po.suivre(rec, lambda k, s, r: True) == ("A", 3, (1, 1, 1))
    assert po.suivre(rec, lambda k, s, r: k == "A7") == ("C", 1, (0, 1, 0))


def test_seuil_renvoi():
    s = [i / 100 for i in range(100)]
    j = [int(i >= 30) for i in range(100)]
    t = ct.seuil_renvoi(s, j, 0.10)
    garde = [jj for ss, jj in zip(s, j) if ss >= t]
    assert ct.borne_sup_cp(len(garde) - sum(garde), len(garde)) <= 0.10      # guarantee holds at the chosen threshold
    garde2 = [jj for ss, jj in zip(s, j) if ss >= t - 0.01]
    assert ct.borne_sup_cp(len(garde2) - sum(garde2), len(garde2)) > 0.10    # and it is the smallest possible threshold


def test_negation_rule_present_finding_not_flagged():
    cas = {"id": "t2", "question": "He does not swing his arms while walking. He denies fever. Lungs are clear."}
    fiche = {"faits": [
        {"id": "F1", "type": "signe", "nom": "reduced arm swing", "valeur": None, "unite": None, "citation": "does not swing his arms while walking", "negation": False},
        {"id": "F2", "type": "symptome", "nom": "fever", "valeur": None, "unite": None, "citation": "denies fever", "negation": True},
        {"id": "F3", "type": "signe", "nom": "crackles", "valeur": None, "unite": None, "citation": "Lungs are clear", "negation": True}]}
    d = {(x["id"], x["drapeau"]) for x in ag.a2_code(cas, fiche)}
    assert ("F1", "negation_incoherente") not in d and ("F2", "negation_incoherente") not in d
    assert ("F3", "negation_incoherente") in d   # negation=true without any negation cue in the quote


class _FauxClient:
    """Minimal stand-in for sma.llm.Client returning a fixed V_A2 audit."""
    def __init__(self, reponse):
        self.reponse = reponse
        self.cfg = {"attribution_roles": {"A2": "M2"}, "parametres": {"max_tokens": {"A2": 100}}}

    def appeler(self, *a, **k):
        return json.dumps(self.reponse)


def test_v_a2_safeguards():
    cas = {"id": "t3", "question": "A 50-year-old man has fever. He denies cough."}
    fiche = {"faits": [
        {"id": "F1", "type": "symptome", "nom": "fever", "valeur": None, "unite": None, "citation": "has fever", "negation": False},
        {"id": "F2", "type": "symptome", "nom": "chest pain", "valeur": None, "unite": None, "citation": "denies chest pain", "negation": True},
        {"id": "F3", "type": "symptome", "nom": "cough", "valeur": None, "unite": None, "citation": "denies cough", "negation": False}]}
    audit = {"corrections": [
        {"id": "F1", "probleme": "absent_du_texte", "fait_corrige": None},                     # grounded fact: deletion refused
        {"id": "F2", "probleme": "absent_du_texte", "fait_corrige": {"citation": "", "nom": "x"}},  # ungrounded fact: deleted
        {"id": "F3", "probleme": "negation", "fait_corrige": dict(fiche["faits"][2], negation=True)}],  # grounded fix: accepted
        "faits_manquants": [{"type": "age", "nom": "age", "valeur": 50, "citation": "A 50-year-old man"},
                            {"type": "autre", "nom": "invented", "citation": "not in the case at all"}]}
    nf, info = ag.v_a2(_FauxClient(audit), cas, fiche, [])
    ids = {f["id"]: f for f in nf["faits"]}
    assert "F1" in ids and "F2" not in ids and ids["F3"]["negation"] is True
    assert info["stats"]["ajouts"] == 1 and info["stats"]["rejetees"] == 2 and info["substantielle"]


def test_signaux_a10_verificateur_illisible():
    """V_A7 response unreadable (answer None): the signals must still be numbers (bug found at calibration, v1.9.1)."""
    br = {"fiche": {"faits": []}, "drapeaux": [], "panel": [{"answer": "A", "confidence": 50, "role": "A4"}],
          "conflit": "AUCUN", "arbitre": None, "decision_base": "A"}
    for v7 in ({"answer": None, "echec": True}, None, {"answer": "B", "confidence": 70}):
        s = ct.signaux_a10(br, True, v7)
        assert all(isinstance(x, (int, float)) for x in s.values())
    assert ct.signaux_a10(br, True, {"answer": "B"})["a7_a_change"] == 1
