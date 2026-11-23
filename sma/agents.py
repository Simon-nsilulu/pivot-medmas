"""LLM-based agents (A1, V_A2, A4, A5, A6, A8, V_A7, V_A10, debate) and rule-based check of the case sheet (A2)."""
import json, random, re, hashlib
from .textes import consigne, texte_cas, options_texte, extraire_json, lettre, confiance, dans_le_texte, norm
from . import recherche

TYPES_FAIT = {"age", "sexe", "symptome", "signe", "constante", "biologie", "imagerie", "antecedent", "traitement", "autre"}
NEG = re.compile(r"\b(no|not|denies|denied|without|negative|absent|absence|unremarkable|none|never)\b", re.I)
# Strong denial patterns: a fact quoted with one of these and negation=false is almost certainly an error.
# (Weaker cues such as "does not ..." or "absent" are ambiguous: "does not respond" is a PRESENT finding.)
DENI = re.compile(r"\b(denies|denied|negative for|no history of|no evidence of|no signs? of|no family history of|without any)\b", re.I)


# ---------------------------------------------------------------- call with parsing and a second attempt
def appel_json(cl, modele, msgs, composant, cas, max_tokens, valider, temperature=None, echantillon=0, meta=None):
    """Call + JSON parsing. On failure, one second attempt with a reminder of the format (rule of criterion v1.1).
    Returns (valid object or None, number of attempts, raw text)."""
    brut = cl.appeler(modele, msgs, composant, cas["id"], max_tokens, temperature, echantillon, meta)
    obj = valider(extraire_json(brut))
    if obj is not None:
        return obj, 1, brut
    msgs2 = msgs + [{"role": "assistant", "content": brut or ""},
                    {"role": "user", "content": "Your reply could not be read. Reply again with ONLY the JSON object in the required format, nothing else."}]
    brut2 = cl.appeler(modele, msgs2, composant + "_reprise", cas["id"], max_tokens, temperature, echantillon, meta)
    return valider(extraire_json(brut2)), 2, brut2


# ---------------------------------------------------------------- A1: case sheet
def _valider_fiche(o):
    if not isinstance(o, dict) or not isinstance(o.get("faits"), list):
        return None
    faits = []   # an empty list is a valid answer (e.g. a question without a patient); it is reported, not retried
    for i, x in enumerate(o["faits"][:30]):
        if not isinstance(x, dict):
            continue
        t = str(x.get("type", "autre")).lower()
        v = x.get("valeur")
        if isinstance(v, str):
            try:
                v = float(v.replace(",", "."))
            except ValueError:
                v = None
        faits.append({"id": f"F{len(faits) + 1}", "type": t if t in TYPES_FAIT else "autre",
                      "nom": str(x.get("nom", ""))[:80], "valeur": v if isinstance(v, (int, float)) else None,
                      "unite": x.get("unite"), "citation": str(x.get("citation", ""))[:300],
                      "negation": bool(x.get("negation", False))})
    return {"faits": faits}


def a1_fiche(cl, cas):
    msgs = consigne("a1_fiche", CASE=texte_cas(cas))
    fiche, essais, _ = appel_json(cl, cl.cfg["attribution_roles"]["A1"], msgs, "A1", cas, cl.cfg["parametres"]["max_tokens"]["A1"], _valider_fiche)
    return fiche or {"faits": []}, {"essais": essais, "echec": fiche is None}


# ---------------------------------------------------------------- A2: rule-based check (free, always run)
def a2_code(cas, fiche):
    """Flag doubtful facts without an LLM. Returns the list of flags:
    - citation_absente: the quote is not a verbatim span of the case;
    - negation_incoherente: negation=false although the quote contains a strong denial pattern (DENI),
      or negation=true although the quote contains no negation cue at all (NEG);
    - valeur_absente_de_la_citation: the numeric value does not appear in the quote."""
    texte = texte_cas(cas)
    drapeaux = []
    for f in fiche["faits"]:
        cit = f.get("citation") or ""
        if not dans_le_texte(cit, texte):
            drapeaux.append({"id": f["id"], "drapeau": "citation_absente"})
            continue
        neg = bool(f.get("negation"))
        if (not neg and DENI.search(cit)) or (neg and not NEG.search(cit)):
            drapeaux.append({"id": f["id"], "drapeau": "negation_incoherente"})
        v = f.get("valeur")
        if isinstance(v, (int, float)):
            nombres = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", cit.replace(",", ""))]
            if not any(abs(n - v) < 1e-6 * max(1, abs(v)) for n in nombres):
                drapeaux.append({"id": f["id"], "drapeau": "valeur_absente_de_la_citation"})
    return drapeaux


def fiche_texte(fiche, drapeaux=()):
    d = {}
    for x in drapeaux:
        d.setdefault(x["id"], []).append(x["drapeau"])
    lignes = []
    for f in fiche["faits"]:
        val = "" if f.get("valeur") is None else f" = {f['valeur']}{(' ' + str(f['unite'])) if f.get('unite') else ''}"
        neg = " (ABSENT / NEGATED)" if f.get("negation") else ""
        avert = f"  [automatic check: {', '.join(d[f['id']])}]" if f["id"] in d else ""
        cit = f' -- "{f["citation"]}"' if f.get("citation") else " -- (no quote)"
        lignes.append(f"{f['id']} [{f['type']}] {f['nom']}{val}{neg}{cit}{avert}")
    return "\n".join(lignes) if lignes else "(empty)"


def _bloc_fiche(fiche, drapeaux):
    if fiche is None:
        return ""
    return "\nFACT SHEET (structured extraction of the case; check it against the case text):\n" + fiche_texte(fiche, drapeaux) + "\n"


# ---------------------------------------------------------------- V_A2: audit of the case sheet (verification at point A2)
def _valider_audit(o):
    if not isinstance(o, dict) or not isinstance(o.get("corrections", []), list):
        return None
    return {"corrections": [c for c in o.get("corrections", []) if isinstance(c, dict) and c.get("id")],
            "faits_manquants": [m for m in o.get("faits_manquants", []) if isinstance(m, dict)][:3],
            "remarque": str(o.get("remarque", ""))[:200]}


def v_a2(cl, cas, fiche, drapeaux):
    """Audit of the case sheet by M2, with code-level safeguards:
    - a corrected or added fact is accepted only if its quote is a verbatim span of the case;
    - a fact whose own quote is not in the case is deleted when the verifier flags it without a valid replacement;
    - a fact whose quote IS in the case cannot be deleted or replaced by an ungrounded fact (refused, counted)."""
    msgs = consigne("v_a2_audit", CASE=texte_cas(cas), FICHE=json.dumps(fiche, ensure_ascii=False),
                    DRAPEAUX=json.dumps(drapeaux, ensure_ascii=False) if drapeaux else "none")
    audit, essais, _ = appel_json(cl, cl.cfg["attribution_roles"]["A2"], msgs, "V_A2", cas,
                                  cl.cfg["parametres"]["max_tokens"]["A2"], _valider_audit)
    if audit is None:
        return fiche, {"essais": essais, "echec": True, "modifiee": False, "substantielle": False}
    texte = texte_cas(cas)
    faits = {f["id"]: dict(f) for f in fiche["faits"]}
    stats = {"supprimes": 0, "negation_changee": 0, "valeur_changee": 0, "citation_seule": 0, "rejetees": 0, "ajouts": 0}
    for c in audit["corrections"]:
        if c["id"] not in faits:
            continue
        o = faits[c["id"]]
        o_ancre = dans_le_texte(o["citation"], texte)
        fc = c.get("fait_corrige")
        g = _valider_fiche({"faits": [fc]}) if isinstance(fc, dict) else None
        n = g["faits"][0] if g and g["faits"] else None
        n_ancre = n is not None and dans_le_texte(n["citation"], texte)
        if not n_ancre:
            if not o_ancre:              # original not in the case and no valid replacement: delete it
                del faits[c["id"]]
                stats["supprimes"] += 1
            else:                        # deleting or replacing a grounded fact without a grounded quote: refused
                stats["rejetees"] += 1
            continue
        n["id"] = c["id"]
        if n["negation"] != o["negation"]:
            stats["negation_changee"] += 1
        elif n["valeur"] != o["valeur"]:
            stats["valeur_changee"] += 1
        else:
            stats["citation_seule"] += 1
        faits[c["id"]] = n
    nouveaux = list(faits.values())
    for m in audit["faits_manquants"]:
        g = _valider_fiche({"faits": [m]})
        if g and g["faits"] and dans_le_texte(g["faits"][0]["citation"], texte):
            n = g["faits"][0]
            n["id"] = f"F{len(fiche['faits']) + len(nouveaux) + 1}"
            nouveaux.append(n)
            stats["ajouts"] += 1
        else:
            stats["rejetees"] += 1
    nf = {"faits": nouveaux}
    # 'substantielle' = deletion, negation or value change: the label used to estimate p at A2 (not quote edits or additions)
    subst = stats["supprimes"] + stats["negation_changee"] + stats["valeur_changee"] > 0
    return nf, {"essais": essais, "echec": False, "modifiee": nf != fiche, "substantielle": subst, "stats": stats, "audit": audit}


# ---------------------------------------------------------------- clinicians A4, A5, A6
def _valider_avis(options, avec_alternative=False):
    def v(o):
        if not isinstance(o, dict):
            return None
        a = lettre(o.get("answer"), options)
        if a is None:
            return None
        rang = [x for x in (lettre(r, options) for r in (o.get("ranking") or [])) if x]
        r = {"answer": a, "ranking": rang or [a], "facts_used": [str(x)[:200] for x in (o.get("facts_used") or [])][:12],
             "rationale": str(o.get("rationale", ""))[:800], "confidence": confiance(o.get("confidence"))}
        if "passages_used" in o:
            r["passages_used"] = o.get("passages_used")
        if avec_alternative:
            r["alternative"] = lettre(o.get("alternative"), options)
            r["obvious"] = lettre(o.get("obvious"), options)
            r["alternative_argument"] = str(o.get("alternative_argument", ""))[:400]
            r["discriminating_fact"] = str(o.get("discriminating_fact", ""))[:300]
        return r
    return v


def _vars_communes(cas, fiche, drapeaux):
    return dict(CASE=texte_cas(cas), OPTIONS=options_texte(cas["options"]), BLOC_FICHE=_bloc_fiche(fiche, drapeaux),
                FORMAT_FAITS='"F2", "F5"' if fiche is not None else '"short exact quote from the case"')


def passages_texte(passages, debut=1):
    return "\n".join(f"[{i}] ({p['livre']}) {p['texte'][:900]}" for i, p in enumerate(passages, debut)) or "(none)"


def clinicien(cl, role, modele, cas, fiche=None, drapeaux=(), echantillon=0, temperature=None, composant=None):
    """role: 'A4' (direct), 'A5' (textbook-grounded), 'A6' (devil's advocate)."""
    mt = cl.cfg["parametres"]["max_tokens"]
    comp = composant or role
    v = _vars_communes(cas, fiche, drapeaux)
    meta = {"role": role}
    if role == "A4":
        msgs = consigne("clinicien_direct", AVEC_FICHE=" and the fact sheet" if fiche is not None else "", **v)
        avis, essais, _ = appel_json(cl, modele, msgs, comp, cas, mt["clinicien"], _valider_avis(cas["options"]), temperature, echantillon, meta)
    elif role == "A6":
        msgs = consigne("contradicteur", **v)
        avis, essais, _ = appel_json(cl, modele, msgs, comp, cas, mt["clinicien"] + 200, _valider_avis(cas["options"], True), temperature, echantillon, meta)
    elif role == "A5":
        mq = consigne("a5_requete", CASE=texte_cas(cas), OPTIONS=options_texte(cas["options"]))
        q, _, _ = appel_json(cl, modele, mq, comp + "_requete", cas, mt["requete"],
                             lambda o: o if isinstance(o, dict) and str(o.get("query", "")).strip() else None, temperature, echantillon, meta)
        requete = q["query"] if q else texte_cas(cas).split(".")[-1]
        passages = recherche.chercher(requete, 3)
        msgs = consigne("a5_clinicien_documente", PASSAGES=passages_texte(passages), **v)
        avis, essais, _ = appel_json(cl, modele, msgs, comp, cas, mt["clinicien"], _valider_avis(cas["options"]), temperature, echantillon, meta)
        if avis:
            avis["requete"] = requete
            avis["passages"] = [p["id"] for p in passages]
    else:
        raise ValueError(role)
    if avis is None:
        return {"answer": None, "ranking": [], "facts_used": [], "rationale": "", "confidence": None, "echec": True,
                "essais": essais, "role": role, "modele": modele}
    avis.update({"echec": False, "essais": essais, "role": role, "modele": modele})
    return avis


# ---------------------------------------------------------------- A8: anonymised arbiter
def arguments_anonymes(cas, avis):
    """One block per defended option (the reasons of agreeing agents are merged): no author, no vote count.
    Random order, fixed per case."""
    par_option = {}
    for a in avis:
        if a.get("answer"):
            par_option.setdefault(a["answer"], []).append(a)
    blocs = []
    for opt, groupe in par_option.items():
        raisons = " ".join(dict.fromkeys(g["rationale"] for g in groupe if g.get("rationale")))
        faits = list(dict.fromkeys(f for g in groupe for f in g.get("facts_used", [])))
        blocs.append(f"Argument for option {opt} ({cas['options'][opt]}): {raisons} Findings cited: {', '.join(faits) or 'none'}.")
    rng = random.Random(int(hashlib.md5(cas["id"].encode()).hexdigest(), 16) % 2 ** 32)
    rng.shuffle(blocs)
    return "\n\n".join(f"- {b}" for b in blocs)


def a8_arbitre(cl, cas, fiche, drapeaux, avis):
    v = _vars_communes(cas, fiche, drapeaux)
    msgs = consigne("a8_arbitre", ARGUMENTS=arguments_anonymes(cas, avis), **{k: v[k] for k in ("CASE", "OPTIONS", "BLOC_FICHE")})
    r, essais, _ = appel_json(cl, cl.cfg["attribution_roles"]["A8"], msgs, "A8", cas,
                              cl.cfg["parametres"]["max_tokens"]["A8"], _valider_avis(cas["options"]))
    return (r or {"answer": None, "echec": True}) | {"essais": essais}


# ---------------------------------------------------------------- V_A7: verification against textbooks
def v_a7(cl, cas, fiche, drapeaux, candidats):
    termes = " ".join(f["nom"] for f in (fiche or {"faits": []})["faits"] if not f.get("negation") and f["type"] in
                      ("symptome", "signe", "biologie", "imagerie", "antecedent"))[:300]
    passages = []
    for c in candidats:
        passages += recherche.chercher(cas["options"][c] + " " + termes, 3)
    v = _vars_communes(cas, fiche, drapeaux)
    msgs = consigne("v_a7_preuves", CANDIDATS=", ".join(f"{c} ({cas['options'][c]})" for c in candidats),
                    PASSAGES=passages_texte(passages), **{k: v[k] for k in ("CASE", "OPTIONS", "BLOC_FICHE")})
    r, essais, _ = appel_json(cl, cl.cfg["attribution_roles"]["V_A7"], msgs, "V_A7", cas,
                              cl.cfg["parametres"]["max_tokens"]["V_A7"], _valider_avis(cas["options"]))
    r = r or {"answer": None, "echec": True}
    if r.get("answer") and r["answer"] not in candidats:   # code rule: only the two candidates are allowed
        r["hors_candidats"] = r["answer"]
        r["answer"] = candidats[0]
    return r | {"essais": essais, "candidats": candidats, "passages": [p["id"] for p in passages]}


# ---------------------------------------------------------------- V_A10: quote-grounded output check
def v_a10(cl, cas, proposee, justification, alternative):
    msgs = consigne("v_a10_ancrage", CASE=texte_cas(cas), OPTIONS=options_texte(cas["options"]),
                    PROPOSEE=f"{proposee} ({cas['options'][proposee]})", JUSTIFICATION=justification or "(none)",
                    ALTERNATIVE=f"{alternative} ({cas['options'][alternative]})")

    def val(o):
        if not isinstance(o, dict) or str(o.get("verdict", "")).upper() not in ("KEEP", "SWITCH"):
            return None
        return {"verdict": o["verdict"].upper(), "contre": [str(q) for q in (o.get("quotes_against_proposed") or [])][:6],
                "pour_alt": [str(q) for q in (o.get("quotes_for_alternative") or [])][:6], "rationale": str(o.get("rationale", ""))[:500]}
    r, essais, _ = appel_json(cl, cl.cfg["attribution_roles"]["V_A10"], msgs, "V_A10", cas,
                              cl.cfg["parametres"]["max_tokens"]["V_A10"], val)
    if r is None:
        return {"verdict": "KEEP", "echec": True, "essais": essais, "reponse": proposee}
    ancrees = [q for q in r["contre"] if dans_le_texte(q, texte_cas(cas), min_car=8)]
    bascule = r["verdict"] == "SWITCH" and len(ancrees) >= 1  # code rule: no switch without a verified quote
    return r | {"citations_ancrees": ancrees, "bascule": bascule, "reponse": alternative if bascule else proposee,
                "echec": False, "essais": essais}


# ---------------------------------------------------------------- open debate (configuration S5)
def debat_tour2(cl, role, modele, cas, fiche, drapeaux, mien, autres):
    v = _vars_communes(cas, fiche, drapeaux)
    f = lambda a: f"Answer {a['answer']}. {a.get('rationale', '')}" if a.get("answer") else "(no answer)"
    msgs = consigne("debat_tour2", MIEN=f(mien), AUTRES="\n".join(f"Physician {chr(66 + i)}: {f(a)}" for i, a in enumerate(autres)), **v)
    r, essais, _ = appel_json(cl, modele, msgs, "DEBAT_" + role, cas, cl.cfg["parametres"]["max_tokens"]["debat"],
                              _valider_avis(cas["options"]))
    return (r or {"answer": None, "echec": True}) | {"essais": essais, "role": role, "modele": modele}
