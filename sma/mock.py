"""Simulated mode: imitates the models to test the whole pipeline without a key and without spending.
Responses are fabricated (parameterised accuracy, errors correlated across models through a per-case difficulty).
NO result obtained in simulated mode has any scientific value: it only checks that the code runs."""
import glob, hashlib, json, math, os, random, re
from .textes import texte_cas

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FORCE = {"M1": 0.55, "M2": 0.70, "M3": 0.45, "M4": 0.95, "M5": 1.0}  # simulated strength of each model
_REG = None
NEG = re.compile(r"\b(no|not|denies|without|negative)\b", re.I)


def _registre():
    global _REG
    if _REG is None:  # list fully built before being published (several threads)
        reg = []
        for f in glob.glob(os.path.join(RACINE, "donnees", "*.jsonl")):
            for l in open(f, encoding="utf-8"):
                reg.append(json.loads(l))
        _REG = reg
    return _REG


def _trouver_cas(texte):
    for d in _registre():
        if texte_cas(d)[:300] in texte:
            return d
    for d in _registre():   # case text absent (sheet-only condition): identify the case by its option texts
        if all(f"{k}. {v}" in texte for k, v in d["options"].items()):
            return d
    return None


def _rng(*cles):
    return random.Random(int(hashlib.md5("|".join(map(str, cles)).encode()).hexdigest(), 16) % 2 ** 32)


def _choisir(cas, modele, graine, bonus=0.0):
    diff = _rng("diff", cas["id"]).gauss(0, 1.2)
    p = 1 / (1 + math.exp(-(FORCE.get(modele, 0.6) + bonus - diff)))
    r = _rng(graine)
    lettres = list(cas["options"])
    faux = [x for x in lettres if x != cas["reponse_ref"]]
    distracteur = _rng("distr", cas["id"]).choice(faux)
    if r.random() < p:
        return cas["reponse_ref"]
    return distracteur if r.random() < 0.6 else r.choice(faux)


def _phrases(q):
    ph = re.split(r"(?<=[.!?])\s+", q.strip())
    return [p for p in ph[:-1] if len(p) > 8]


def repondre(corps, modele):
    sys_, user = corps["messages"][0]["content"], corps["messages"][1]["content"]
    role = re.search(r"ROLE: (\S+)", sys_).group(1)
    reprise = len(corps["messages"]) > 2
    cas = _trouver_cas(user)
    g = (json.dumps(corps, sort_keys=True))
    r = _rng(g)
    if cas is None:
        texte = '{"error": "case not found in mock"}'
    elif role == "A1":
        faits = []
        for i, p in enumerate(_phrases(texte_cas(cas))[:20], 1):
            nb = re.findall(r"\d+(?:\.\d+)?", p)
            t = "age" if i == 1 else ("biologie" if nb else "symptome")
            cit = p if r.random() > 0.1 else p.replace(" ", "  ") + " (paraphrased)"
            faits.append({"id": f"F{i}", "type": t, "nom": " ".join(p.split()[:4]), "valeur": float(nb[0]) if nb else None,
                          "unite": None, "citation": cit, "negation": bool(NEG.search(p))})
        texte = json.dumps({"faits": faits})
        if r.random() < 0.03 and not reprise:
            texte = "Here is the sheet: {faits: broken"
    elif role == "V_A2":
        fiche = json.loads(user.split("FACT SHEET:\n", 1)[1].split("\n\nAUTOMATIC CHECK FLAGS", 1)[0])
        corr = [{"id": f["id"], "probleme": "absent_du_texte", "fait_corrige": None}
                for f in fiche["faits"] if f.get("citation", "")[:30] not in texte_cas(cas)]
        texte = json.dumps({"corrections": corr, "faits_manquants": [], "remarque": "mock"})
    elif role == "A5_QUERY":
        texte = json.dumps({"query": " ".join(texte_cas(cas).split()[-12:])})
    elif role == "PIV_V":
        u = r.random()
        verdict = "CONTRADICTED" if u < 0.2 else ("SUPPORTED" if u < 0.6 else "UNVERIFIABLE")
        texte = json.dumps({"verdict": verdict, "passages": [1] if verdict != "UNVERIFIABLE" else [],
                            "case_quote": "", "rationale": "mock"})
    elif role == "V_A10":
        ph = _phrases(texte_cas(cas))
        if r.random() < 0.15 and ph:
            texte = json.dumps({"verdict": "SWITCH", "quotes_against_proposed": [r.choice(ph)], "quotes_for_alternative": [], "rationale": "mock"})
        else:
            texte = json.dumps({"verdict": "KEEP", "quotes_against_proposed": [], "quotes_for_alternative": [], "rationale": "mock"})
    else:
        bonus = {"A4": 0, "A5": 0.2, "A6": -0.1, "A8": 0.3, "V_A7": 0.4, "DEBAT": 0.1}.get(role, 0)
        if "(no quote)" in user or "  (paraphrased)" in user:
            bonus -= 0.4  # corrupted sheet: the simulation degrades the answer (to exercise study 1)
        a = _choisir(cas, modele, g, bonus)
        autres = [x for x in cas["options"] if x != a]
        obj = {"answer": a, "ranking": [a] + autres[:2], "facts_used": ["F1", "F2"], "rationale": "mock rationale",
               "confidence": int(50 + 45 * r.random())}
        if role == "A6":
            obj = {"obvious": a, "alternative": autres[0], "alternative_argument": "mock", "discriminating_fact": "mock"} | obj
        texte = json.dumps(obj)
        if r.random() < 0.04 and not reprise:
            texte = "I think the answer is probably one of them."
    pt = sum(len(m["content"]) for m in corps["messages"]) // 4
    ct = len(texte) // 4
    from .llm import charger_modeles
    cfg = charger_modeles()[modele]
    return {"texte": texte, "modele_servi": corps["model"] + " (SIMULATED)", "fournisseur": "simulation",
            "jetons_entree": pt, "jetons_sortie": ct, "cout": (pt * cfg["prix_entree"] + ct * cfg["prix_sortie"]) / 1e6,
            "cout_source": "simulation", "fin": "stop"}
