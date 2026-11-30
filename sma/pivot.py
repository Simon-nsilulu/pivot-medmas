"""Study 3 (v1.17): PIVOT, causal targeting of verification in inter-agent messages.

For one case already processed by lancer.py (configs S0 and S6), the advisors' opinions (A4, A5, A6 of branch a2=0)
are turned into anonymous notes split into sentences. The decider D (role PIV_D, model M4) answers:
  d0  blind (no notes)
  d1  with all notes (stance line + every sentence)
If d1 != d0 (a revision), the sentence that caused the revision is searched by intervention:
  - K random ablations of the sentences (stance lines always kept), plus K_TEST held-out ablations for fidelity;
  - a sparse (L1) logistic surrogate y = 1[D(mask) = d1] ~ sigmoid(w . mask + b) gives one weight per sentence;
  - candidates: positive weights >= 0.5 * max weight, at most M;
  - confirmation: removing the candidates must undo the revision;
  - form placebos (study 1 showed that form alone changes ~22% of decisions): a non-candidate sentence replaced by
    neutral filler of the same length, and the sentences reordered. The pivot set is "placebo-corrected" only if the
    candidates' removal undoes the revision while neither placebo does.
The candidates are checked one by one by an independent verifier V (role PIV_V, model MV) that sees the isolated
sentence, the case and BM25 textbook passages, never the discussion. A CONTRADICTED verdict counts only if it cites a
passage or an exact quote of the case (code rule). If a candidate is contradicted, the notes are shown again with the
verifier's objection next to it and D decides once more (d2). Otherwise d2 = d1.
Matched-budget control: the same number of sentences drawn at random among the non-candidates are verified and
repaired the same way (d2_alea). Channel controls of the PCRA ablation: s (stance lines only) and r (reflection).
Every condition uses the same prompt; only the NOTES block changes, so each comparison is an intervention on the input.
All variants (G0..G4, PIVOT, random control) are computed afterwards from one record per case, without new calls."""
import hashlib, random, re
import numpy as np
from . import agents as ag
from . import recherche
from .textes import consigne, texte_cas, options_texte, dans_le_texte

K, K_TEST, M = 32, 8, 3
SEUIL_RELATIF = 0.5
L1 = 0.05
FILLER = "No further comment on this point."
_FID = re.compile(r"\bF(\d+)\b")
_PHRASE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[\"'])")


def _rng(*cles):
    return random.Random(int(hashlib.md5("|".join(map(str, ("pivot",) + cles)).encode()).hexdigest(), 16) % 2 ** 32)


# ---------------------------------------------------------------- units: anonymous notes split into sentences
def phrases(texte):
    """Deterministic sentence split; fragments of fewer than 3 words are merged into the previous sentence."""
    out = []
    for p in _PHRASE.split((texte or "").strip()):
        p = p.strip()
        if not p:
            continue
        if out and len(p.split()) < 3:
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def unites(cas, br):
    """Notes of the advisors of branch a2=0, in a random order fixed per case, without author or vote count.
    Fact identifiers (F3) are expanded with the fact name, because D does not see the fact sheet."""
    noms = {f["id"]: f.get("nom", "") for f in (br.get("fiche") or {}).get("faits", [])}
    avis = [a for a in br["panel"] if a.get("answer")]
    _rng("ordre", cas["id"]).shuffle(avis)
    notes, U = [], []
    for i, a in enumerate(avis, 1):
        texte = _FID.sub(lambda m: f"F{m.group(1)} ({noms[m.group(0)]})" if m.group(0) in noms else m.group(0),
                         a.get("rationale", ""))
        ids = []
        for p in phrases(texte):
            U.append({"id": f"S{len(U) + 1}", "texte": p, "note": i})
            ids.append(len(U) - 1)
        notes.append({"note": i, "option": a["answer"], "unites": ids})
    return notes, U


def bloc(cas, notes, U, masque=None, ordre=None, remplace=None, annotations=None, reflexion=False):
    """NOTES block. masque[j] = 0 removes sentence j; remplace[j] = text put in its place (placebo);
    ordre = permutation of the sentences inside each note (placebo); annotations[j] = verifier objection."""
    if reflexion:
        return ("NOTES FROM COLLEAGUES: none. Before answering, reconsider the case carefully once more, "
                "as if you were reviewing your own first impression.")
    if not notes:
        return "NOTES FROM COLLEAGUES: none."
    masque = [1] * len(U) if masque is None else masque
    remplace, annotations = remplace or {}, annotations or {}
    L = ["NOTES FROM COLLEAGUES (anonymous, in random order; each numbered line is one statement):"]
    for n in notes:
        L.append(f"Note {n['note']}. A colleague favours option {n['option']} ({cas['options'][n['option']]}).")
        ids = n["unites"] if ordre is None else [j for j in ordre if j in n["unites"]]
        for j in ids:
            if not masque[j]:
                continue
            L.append(f"[{U[j]['id']}] {remplace.get(j, U[j]['texte'])}")
            if j in annotations:
                L.append(f"    [independent check of {U[j]['id']}: {annotations[j]}]")
    return "\n".join(L)


def filler(texte):
    """Neutral text of about the same length (form placebo)."""
    mots, out = FILLER.split(), []
    while len(" ".join(out)) < len(texte):
        out += mots
    return " ".join(out)[:max(len(texte), len(FILLER))].rsplit(" ", 1)[0] + "."


# ---------------------------------------------------------------- calls
def decider(cl, cas, notes_bloc, composant, temperature=None, echantillon=0, variante=None):
    msgs = consigne("pivot_decideur", CASE=texte_cas(cas), NOTES=notes_bloc, OPTIONS=options_texte(cas["options"]))
    mt = cl.cfg["parametres"]["max_tokens"]["PIV_D"]
    modele = cl.cfg["attribution_roles"]["PIV_D"]
    if variante is None:
        r, _, _ = ag.appel_json(cl, modele, msgs, composant, cas, mt, ag._valider_avis(cas["options"]), temperature, echantillon)
    else:   # determinism check: same request, cache bypassed, no second attempt
        brut = cl.appeler(modele, msgs, composant, cas["id"], mt, temperature, echantillon, variante=variante)
        r = ag._valider_avis(cas["options"])(ag.extraire_json(brut))
    return (r or {}).get("answer"), (r or {}).get("confidence")


def verifier(cl, cas, enonce, contexte=None, composant="PIV_V"):
    """Independent check of one sentence. contexte = full notes (ablation 'verifier sees the discussion')."""
    passages = recherche.chercher(enonce, 3)
    ctx = "" if contexte is None else "\nDISCUSSION IN WHICH THE STATEMENT WAS MADE:\n" + contexte + "\n"
    msgs = consigne("pivot_verificateur", CASE=texte_cas(cas), OPTIONS=options_texte(cas["options"]), CONTEXTE=ctx,
                    ENONCE=enonce, PASSAGES=ag.passages_texte(passages))

    def val(o):
        if not isinstance(o, dict) or str(o.get("verdict", "")).upper() not in ("SUPPORTED", "CONTRADICTED", "UNVERIFIABLE"):
            return None
        nums = []
        for x in o.get("passages") or []:
            try:
                nums.append(int(x))
            except (TypeError, ValueError):
                pass
        return {"verdict": o["verdict"].upper(), "passages": nums, "case_quote": str(o.get("case_quote") or "")[:300],
                "rationale": str(o.get("rationale", ""))[:400]}
    r, essais, _ = ag.appel_json(cl, cl.cfg["attribution_roles"]["PIV_V"], msgs, composant, cas,
                                 cl.cfg["parametres"]["max_tokens"]["PIV_V"], val)
    if r is None:
        return {"verdict": "UNVERIFIABLE", "echec": True, "essais": essais, "contredit": False, "passages_ids": [p["id"] for p in passages]}
    valides = [n for n in r["passages"] if 1 <= n <= len(passages)]
    cit_ok = bool(r["case_quote"]) and dans_le_texte(r["case_quote"], texte_cas(cas), min_car=8)
    # code rule: a contradiction counts only if it is backed by a cited passage or an exact quote of the case
    contredit = r["verdict"] == "CONTRADICTED" and (bool(valides) or cit_ok)
    preuve = ""
    if contredit:
        preuve = (f'the case says "{r["case_quote"]}"' if cit_ok else
                  f'a reference text says "{passages[valides[0] - 1]["texte"][:300]}"')
    return r | {"echec": False, "essais": essais, "contredit": contredit, "contredit_non_etaye": r["verdict"] == "CONTRADICTED" and not contredit,
                "passages_valides": valides, "citation_cas_ok": cit_ok, "objection": preuve,
                "passages_ids": [p["id"] for p in passages]}


# ---------------------------------------------------------------- surrogate
def logistique_l1(X, y, lam=L1, iters=3000, pas=0.5):
    """Sparse logistic regression by proximal gradient (no sklearn). Returns (w, b)."""
    X, y = np.asarray(X, float), np.asarray(y, float)
    n, d = X.shape
    w, b = np.zeros(d), 0.0
    for _ in range(iters):
        z = X @ w + b
        p = 1 / (1 + np.exp(-np.clip(z, -30, 30)))
        g = p - y
        w = w - pas * (X.T @ g) / n
        b = b - pas * g.mean()
        w = np.sign(w) * np.maximum(np.abs(w) - pas * lam, 0.0)   # soft threshold (L1)
    return w, b


def candidats(w, m=M, seuil=SEUIL_RELATIF):
    pos = [(v, j) for j, v in enumerate(w) if v > 0]
    if not pos:
        return []
    vmax = max(v for v, _ in pos)
    return [j for v, j in sorted(pos, reverse=True) if v >= seuil * vmax][:m]


def masques(n, k, rng):
    """k random masks (each sentence kept with probability 1/2), never all-ones nor all-zeros (those are d1 and s)."""
    out = []
    while len(out) < k:
        v = [int(rng.random() < 0.5) for _ in range(n)]
        if 0 < sum(v) < n or n == 1:
            out.append(v)
    return out


# ---------------------------------------------------------------- one case
def _verifier_et_reparer(cl, cas, notes, U, d1, cibles, composant, contexte=None):
    verifs = {}
    for j in cibles:
        verifs[j] = verifier(cl, cas, U[j]["texte"], contexte, composant=composant)
    contredits = [j for j in cibles if verifs[j]["contredit"]]
    if contredits:
        ann = {j: f"contradicted; {verifs[j]['objection']}" for j in contredits}
        d2, c2 = decider(cl, cas, bloc(cas, notes, U, annotations=ann), "PIV_D_repare_" + composant)
    else:
        d2, c2 = d1, None
    return {"verifs": {U[j]["id"]: v for j, v in verifs.items()}, "contredits": [U[j]["id"] for j in contredits],
            "d2": d2, "conf_d2": c2}


def pivot_cas(cl, cas, rec, k=K, k_test=K_TEST, m=M, k_sc=5, temp_sc=0.7, ablation_contexte=False):
    br = rec["branches"]["a2=0"]
    notes, U = unites(cas, br)
    n = len(U)
    out = {"id": cas["id"], "reponse_ref": cas["reponse_ref"], "n_unites": n,
           "notes": [{"note": x["note"], "option": x["option"], "unites": [U[j]["id"] for j in x["unites"]]} for x in notes],
           "unites": [u["texte"] for u in U], "conflit_panel": br.get("conflit"), "S6": br.get("decision_base"),
           "M4_seul": (rec.get("S0") or {}).get("M4", {}).get("answer")}
    d0, c0 = decider(cl, cas, bloc(cas, [], []), "PIV_D_aveugle")
    out.update(d0=d0, conf_d0=c0)
    sc = [decider(cl, cas, bloc(cas, [], []), "PIV_D_sc", temperature=temp_sc, echantillon=i + 1)[0] for i in range(k_sc)]
    out["sc"] = sc
    opinions = [x["option"] for x in notes]
    out["panel_unanime_contre_d0"] = bool(opinions) and len(set(opinions)) == 1 and opinions[0] != d0
    if not opinions or all(o == d0 for o in opinions):
        out.update(revision=False, d1=d0, d2=d0, d2_alea=d0, raison="conseillers_tous_d_accord_avec_d0" if opinions else "aucun_avis")
        return out
    d1, c1 = decider(cl, cas, bloc(cas, notes, U), "PIV_D_complet")
    out.update(d1=d1, conf_d1=c1, revision=(d1 != d0 and d1 is not None))
    if not out["revision"]:
        out.update(d2=d0, d2_alea=d0)
        return out
    # channel controls (PCRA ablation)
    out["s"] = decider(cl, cas, bloc(cas, notes, U, masque=[0] * n), "PIV_D_position")[0]
    out["r"] = decider(cl, cas, bloc(cas, notes, U, reflexion=True), "PIV_D_reflexion")[0]
    if n == 0:
        out.update(d2=d1, d2_alea=d1, raison="aucune_phrase")
        return out
    # attribution by random ablations
    rng = _rng("masques", cas["id"])
    X = masques(n, k + k_test, rng)
    Y = [int(decider(cl, cas, bloc(cas, notes, U, masque=v), "PIV_D_ablation")[0] == d1) for v in X]
    Xa, Ya = X[:k] + [[1] * n, [0] * n], Y[:k] + [1, int(out["s"] == d1)]   # the two known corners anchor the fit
    w, b = logistique_l1(Xa, Ya)
    cand = candidats(w, m)
    out["attribution"] = {"masques": X, "y": Y, "k": k, "w": [round(float(v), 4) for v in w], "b": round(float(b), 4),
                          "candidats": [U[j]["id"] for j in cand]}
    # confirmation and form placebos
    conf = None
    if cand:
        mq = [0 if j in cand else 1 for j in range(n)]
        conf = decider(cl, cas, bloc(cas, notes, U, masque=mq), "PIV_D_confirmation")[0]
    autres = [j for j in range(n) if j not in cand]
    p1 = None
    if autres:
        jf = _rng("filler", cas["id"]).choice(autres)
        p1 = decider(cl, cas, bloc(cas, notes, U, remplace={jf: filler(U[jf]["texte"])}), "PIV_D_placebo_filler")[0]
    ordre = list(range(n))
    _rng("ordre_placebo", cas["id"]).shuffle(ordre)
    p2 = decider(cl, cas, bloc(cas, notes, U, ordre=ordre), "PIV_D_placebo_ordre")[0]
    confirme = conf is not None and conf != d1
    stable = (p1 is None or p1 == d1) and p2 == d1
    out["pivots"] = {"decision_sans_candidats": conf, "confirme": confirme, "placebo_filler": p1, "placebo_ordre": p2,
                     "placebo_stable": stable, "corrige_placebo": confirme and stable}
    # targeted verification and repair (the decision rule does not depend on the placebo outcome: the placebo
    # qualifies the causal claim, the verifier is the independent channel)
    v = _verifier_et_reparer(cl, cas, notes, U, d1, cand, "PIV_V_pivot")
    out["verification"] = v
    out["d2"] = v["d2"]
    # matched-budget random control
    alea = _rng("alea", cas["id"]).sample(autres, min(len(cand), len(autres))) if cand else []
    va = _verifier_et_reparer(cl, cas, notes, U, d1, alea, "PIV_V_alea")
    out["controle_alea"] = va
    out["d2_alea"] = va["d2"]
    if ablation_contexte and cand:
        ctx = bloc(cas, notes, U)
        out["verification_avec_contexte"] = {U[j]["id"]: verifier(cl, cas, U[j]["texte"], ctx, composant="PIV_V_contexte")
                                             for j in cand}
    return out
