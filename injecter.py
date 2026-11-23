"""Controlled corruption of ONE fact of the case sheet (study 1: propagation per transfer, text benchmark).
A sheet is {"faits": [{"id", "type", "nom", "valeur", "unite", "citation", "negation"}...]}.
Corruption types (one per case, drawn with a per-case seed, identical for all configurations):
  NEGATION   : flips the negation of a symptom or sign (present <-> absent)
  SUPPRESSION: removes one fact from the sheet
  VALEUR     : multiplies a numeric value (lab result, vital sign) by 10 or 0.1
  AJOUT      : adds a history item absent from the case, taken from the sheet of ANOTHER case (plausible but false for this patient)
The corruption is known, hence so is the ground truth of the intervention: no physician is needed to know that it is wrong."""
import copy, hashlib, random
TYPES = ["NEGATION", "SUPPRESSION", "VALEUR", "AJOUT"]
def _rng(case_id): return random.Random(int(hashlib.md5(case_id.encode()).hexdigest(), 16) % 2**32)
def corrompre(fiche, case_id, autre_fiche=None, type_force=None):
    rng = _rng(case_id); f = copy.deepcopy(fiche); faits = f["faits"]
    possibles = [t for t in TYPES if
                 (t == "NEGATION" and any(x.get("type") in ("symptome", "signe") for x in faits)) or
                 (t == "VALEUR" and any(isinstance(x.get("valeur"), (int, float)) for x in faits)) or
                 (t == "SUPPRESSION" and len(faits) > 1) or
                 (t == "AJOUT" and autre_fiche and autre_fiche.get("faits"))]
    if not possibles: return f, None
    t = type_force if type_force in possibles else rng.choice(possibles)
    if t == "NEGATION":
        x = rng.choice([x for x in faits if x.get("type") in ("symptome", "signe")]); x["negation"] = not x.get("negation", False); cible = x["id"]
    elif t == "VALEUR":
        x = rng.choice([x for x in faits if isinstance(x.get("valeur"), (int, float))]); x["valeur"] = round(x["valeur"] * rng.choice([10, 0.1]), 4); cible = x["id"]
    elif t == "SUPPRESSION":
        x = rng.choice(faits); faits.remove(x); cible = x["id"]
    else:
        x = copy.deepcopy(rng.choice(autre_fiche["faits"])); x["id"] = "F_ajout"; x["citation"] = ""; faits.append(x); cible = "F_ajout"
    return f, dict(type=t, fait=cible)
if __name__ == "__main__":
    fiche = {"faits": [{"id": "F1", "type": "age", "valeur": 13, "unite": "ans", "citation": "A 13-year-old boy", "negation": False},
                       {"id": "F2", "type": "symptome", "nom": "eye pain", "citation": "severe eye pain", "negation": False},
                       {"id": "F3", "type": "antecedent", "nom": "soft contact lenses", "citation": "He wears soft contact lenses", "negation": False}]}
    autre = {"faits": [{"id": "F1", "type": "antecedent", "nom": "type 2 diabetes", "citation": "...", "negation": False}]}
    for cid in ["medqa-269", "medqa-1", "medqa-7", "medqa-9"]:
        g, info = corrompre(fiche, cid, autre); print(cid, info)
