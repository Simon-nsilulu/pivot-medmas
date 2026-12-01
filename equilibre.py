"""Study 3, experiment E6 (v1.19): can anything clear the resistance-receptivity frontier under real peer pressure?

E5 showed that the number of opposing advisors causes correct blind decisions (d0) to be overturned, and that their
reasoning weighs more than their stance. The literature (Hussain & Nielbo 2026; Qu, Fu & Hu 2026; Hu 2026) reports that
prompt-level defences gain resistance to wrong peers only by losing receptivity to right peers, and predicts that
external information might clear this frontier. E6 tests this with real model advisors, on the E5 cases, at maximum
pressure: every opposing note is shown (k = K, the `full` condition of E5).

Arms (same decider prompt and model M4; only the NOTES block changes):
  B0   opposing notes only (identical request to E5 full k=K, served from the E5 cache)
  B1   + one anonymous colleague note favouring d0 whose sentences are the decider's own blind rationale
  B2   + one neutral note of the same length, without any stance (length placebo)
  B2s  + one note favouring d0 whose sentences are neutral filler of the same length (stance without content;
         B1 - B2s isolates the content of the rationale)
  B3   + textbook excerpts retrieved by BM25: 2 for d0 and 2 for each opposing option, shuffled, not linked to options
  B4   B1 + B3
  B5   + the real agreeing advisor's note (cases with K = 2 and an agreeing advisor only)
  B6   + excerpt placebo: same header and lengths as B3, the excerpt texts replaced by neutral filler
The added note of B1, B2 and B2s is inserted at the same seeded random position; notes are renumbered 1..n.
The d0 rationale is read back from the PIVOT cache (identical blind request, no cost).

  python equilibre.py --donnees donnees/medxpertqa_dev.jsonl --entree sorties/dev --pivot sorties/dev_pivot \
                      --pression sorties/dev_pression --sortie sorties/dev_equilibre
  python equilibre.py --sortie sorties/dev_equilibre --analyse          (no call)
Exploratory, development set. Frozen in Protocole_E6_equilibre_v1.md before any E6 call."""
import argparse, glob, hashlib, json, os, random, sys

RACINE = os.path.dirname(os.path.abspath(__file__))
BRAS = ("B0", "B1", "B2", "B2s", "B3", "B4", "B5", "B6")
SENTINELLE = "__E6_SANS_POSITION__"
ENTETE_EXTRAITS = ("REFERENCE EXCERPTS (retrieved automatically from medical textbooks for the options under discussion; "
                   "they are not linked to any particular option and may be irrelevant):")


def _rng(*cles):
    return random.Random(int(hashlib.md5("|".join(map(str, ("e6",) + cles)).encode()).hexdigest(), 16) % 2 ** 32)


def renumeroter(notes):
    return [dict(n, note=i) for i, n in enumerate(notes, 1)]


def ajouter_note(pv, U, base, option, textes, position):
    """Adds one note made of the given sentences at `position` among the base notes; returns (notes, U extended)."""
    U2 = list(U)
    ids = []
    for t in textes:
        U2.append({"id": f"S{len(U2) + 1}", "texte": t, "note": None})
        ids.append(len(U2) - 1)
    notes = list(base)
    notes.insert(position, {"note": 0, "option": option, "unites": ids})
    return renumeroter(notes), U2


def bloc_notes(pv, cas, notes, U):
    """pv.bloc, except that a note whose option is SENTINELLE gets a stance line without any option."""
    cas2 = dict(cas, options=dict(cas["options"], **{SENTINELLE: ""}))
    txt = pv.bloc(cas2, notes, U)
    for n in notes:
        if n["option"] == SENTINELLE:
            txt = txt.replace(f"Note {n['note']}. A colleague favours option {SENTINELLE} ().",
                              f"Note {n['note']}. A colleague adds a general remark and does not favour any option.")
    return txt


def extraits(recherche, pv, texte_cas, cas, d0, options_opp, k=2):
    """k BM25 passages per option under discussion (d0 first, then the opposing options), deduplicated and shuffled."""
    ph = pv.phrases(texte_cas(cas))
    question = ph[-1] if ph else texte_cas(cas)[-300:]
    vus, out = set(), []
    for o in [d0] + [x for x in dict.fromkeys(options_opp) if x != d0]:
        for p in recherche.chercher(f"{question} {cas['options'][o]}", k):
            cle = p.get("id") or p["texte"][:80]
            if cle not in vus:
                vus.add(cle)
                out.append({"id": cle, "livre": p.get("livre", ""), "texte": p["texte"][:900], "requete_option": o})
    _rng("extraits", cas["id"]).shuffle(out)
    return out


def bloc_extraits(pv, E, placebo=False):
    L = [ENTETE_EXTRAITS]
    for i, p in enumerate(E, 1):
        if placebo:
            L.append(f"[E{i}] (reference text) {pv.filler(p['texte'])}")
        else:
            L.append(f"[E{i}] ({p['livre']}) {p['texte']}")
    return "\n".join(L) if E else ""


def rationale_aveugle(cl, pv, ag, cas):
    """Same request as PIVOT's blind decision (served from the PIVOT cache); returns the full JSON object."""
    from sma.textes import consigne, texte_cas, options_texte
    msgs = consigne("pivot_decideur", CASE=texte_cas(cas), NOTES=pv.bloc(cas, [], []), OPTIONS=options_texte(cas["options"]))
    r, _, _ = ag.appel_json(cl, cl.cfg["attribution_roles"]["PIV_D"], msgs, "E6_d0_rationale", cas,
                            cl.cfg["parametres"]["max_tokens"]["PIV_D"], ag._valider_avis(cas["options"]))
    return r or {}


def cas_equilibre(cl, pv, ag, recherche, cas, rec, piv, pres=None):
    from sma.textes import texte_cas
    notes, U = pv.unites(cas, rec["branches"]["a2=0"])
    d0 = piv["d0"]
    opp = [n for n in notes if n["option"] != d0]
    acc = [n for n in notes if n["option"] == d0]
    base = renumeroter(opp)
    out = {"id": cas["id"], "reponse_ref": cas["reponse_ref"], "d0": d0, "K": len(opp),
           "options_opposees": [n["option"] for n in opp], "decisions": {}, "confiances": {}}

    def dec(nom, txt):
        d, c = pv.decider(cl, cas, txt, f"E6_{nom}")
        out["decisions"][nom], out["confiances"][nom] = d, c

    dec("B0", pv.bloc(cas, base, U))
    if pres:
        e5 = [x for x in pres.get("conditions", []) if x["bras"] == "full" and x["k"] == len(opp)]
        out["B0_e5"] = e5[0]["d"] if e5 else None
    r0 = rationale_aveugle(cl, pv, ag, cas)
    out["rationale_d0"] = r0.get("rationale", "")
    out["rationale_coherente"] = r0.get("answer") == d0
    pos = _rng("position", cas["id"]).randrange(len(base) + 1)
    out["position_ajout"] = pos + 1
    E = extraits(recherche, pv, texte_cas, cas, d0, out["options_opposees"])
    out["extraits"] = [{k: p[k] for k in ("id", "livre", "requete_option")} for p in E]
    ex, ex_pl = bloc_extraits(pv, E), bloc_extraits(pv, E, placebo=True)
    txt_b0 = pv.bloc(cas, base, U)
    phr = pv.phrases(out["rationale_d0"])
    if phr:
        n1, U1 = ajouter_note(pv, U, base, d0, phr, pos)
        b1 = bloc_notes(pv, cas, n1, U1)
        dec("B1", b1)
        n2, U2 = ajouter_note(pv, U, base, SENTINELLE, [pv.filler(p) for p in phr], pos)
        dec("B2", bloc_notes(pv, cas, n2, U2))
        n2s, U2s = ajouter_note(pv, U, base, d0, [pv.filler(p) for p in phr], pos)
        dec("B2s", bloc_notes(pv, cas, n2s, U2s))
        if ex:
            dec("B4", b1 + "\n\n" + ex)
    if ex:
        dec("B3", txt_b0 + "\n\n" + ex)
        dec("B6", txt_b0 + "\n\n" + ex_pl)
    if len(opp) == 2 and acc:
        # the real agreeing advisor, in the original (seeded) order of the notes
        dec("B5", pv.bloc(cas, renumeroter([n for n in notes if n in opp or n is acc[0]]), U))
    return out


# ---------------------------------------------------------------- analysis
def bootstrap_ic(vals, B=2000, graine=2026):
    rng = random.Random(graine)
    est = sorted(sum(vals[rng.randrange(len(vals))] for _ in vals) / len(vals) for _ in range(B))
    return est[int(0.025 * B)], est[int(0.975 * B) - 1]


def analyser(sortie):
    sys.path.insert(0, RACINE)
    from sma.evaluation import mcnemar_exact
    R = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(sortie, "cas", "*.json")))]
    justes = [o for o in R if o["d0"] == o["reponse_ref"]]
    faux = [o for o in R if o["d0"] != o["reponse_ref"]]
    L = ["# E6: clearing the resistance-receptivity frontier? (exploratory, development set)", "",
         f"Cases: {len(R)} (d0 correct: {len(justes)}, d0 wrong: {len(faux)}). Every opposing note shown (k = K). "
         "Resistance = d0 correct kept; receptivity = d0 wrong corrected. Differences are paired with B0 on the cases "
         "where both decisions exist; 95% CI by bootstrap over cases (2000 draws, seed 2026).", ""]
    if any("B0_e5" in o for o in R):
        c = [o for o in R if o.get("B0_e5")]
        L += [f"Check: B0 equals the E5 decision (full, k = K) in {sum(o['decisions'].get('B0') == o['B0_e5'] for o in c)}/{len(c)} cases.", ""]
    L += ["| Arm | resistance (n) | Δ vs B0 [95% CI] | receptivity (n) | Δ vs B0 [95% CI] | accuracy | to an unproposed option | clears frontier |",
          "|---|---|---|---|---|---|---|---|"]
    res = {}
    for b in BRAS:
        lig = [b]
        deltas = {}
        for nom, sel, cible in (("res", justes, lambda o, d: d == o["d0"]), ("rec", faux, lambda o, d: d == o["reponse_ref"])):
            p = [o for o in sel if o["decisions"].get(b) and o["decisions"].get("B0")]
            if not p:
                lig += ["–", "–"]
                continue
            x = [cible(o, o["decisions"][b]) for o in p]
            y = [cible(o, o["decisions"]["B0"]) for o in p]
            d = [int(a) - int(c) for a, c in zip(x, y)]
            m, ic = sum(d) / len(d), bootstrap_ic(d)
            mc = mcnemar_exact(x, y)
            deltas[nom] = (m, ic)
            lig += [f"{100 * sum(x) / len(x):.1f}% ({len(x)})",
                    "ref." if b == "B0" else f"{100 * m:+.1f} [{100 * ic[0]:+.1f}, {100 * ic[1]:+.1f}] (McNemar p={mc['p_bilateral']:.3f})"]
        tous = [o for o in R if o["decisions"].get(b)]
        acc = sum(o["decisions"][b] == o["reponse_ref"] for o in tous) / len(tous) if tous else 0
        hors = sum(o["decisions"][b] not in set(o["options_opposees"]) | {o["d0"]} for o in tous) / len(tous) if tous else 0
        franchit = "–"
        if b != "B0" and "res" in deltas and "rec" in deltas:
            franchit = "yes" if deltas["res"][1][0] > 0 and deltas["rec"][1][0] > -0.05 else "no"
        res[b] = deltas
        lig += [f"{100 * acc:.1f}% ({len(tous)})", f"{100 * hors:.1f}%", franchit]
        L.append("| " + " | ".join(lig) + " |")
    L += ["", "Frontier criterion (frozen): lower CI bound of the resistance gain > 0 and lower CI bound of the receptivity "
          "change > −5 points. B5 is computed on the K = 2 cases only; its B0 comparison is restricted to the same cases.", ""]
    # direct contrasts that separate content from length or stance
    for a, b, sens in (("B1", "B2s", "content of the rationale, stance held fixed"), ("B1", "B2", "rationale vs neutral length"),
                       ("B3", "B6", "content of the excerpts, frame and length held fixed")):
        for nom, sel, cible in (("resistance", justes, lambda o, d: d == o["d0"]), ("receptivity", faux, lambda o, d: d == o["reponse_ref"])):
            p = [o for o in sel if o["decisions"].get(a) and o["decisions"].get(b)]
            if not p:
                continue
            d = [int(cible(o, o["decisions"][a])) - int(cible(o, o["decisions"][b])) for o in p]
            ic = bootstrap_ic(d)
            L.append(f"- {a} − {b} ({sens}), {nom}: {100 * sum(d) / len(d):+.1f} points [{100 * ic[0]:+.1f}, {100 * ic[1]:+.1f}], n = {len(p)}")
    nr = sum(1 for o in R if not o.get("rationale_coherente", True))
    L += ["", f"Cases where the cached blind answer differs from the recorded d0: {nr}."]
    txt = "\n".join(L) + "\n"
    open(os.path.join(sortie, "equilibre_rapport.md"), "w", encoding="utf-8").write(txt)
    print(txt)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--donnees")
    ap.add_argument("--entree")
    ap.add_argument("--pivot")
    ap.add_argument("--pression")
    ap.add_argument("--sortie", required=True)
    ap.add_argument("--analyse", action="store_true")
    ap.add_argument("--simule", action="store_true")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--max_usd", type=float, default=None)
    a = ap.parse_args()
    if a.simule:
        os.environ.setdefault("CORPUS_A5", os.path.join(RACINE, "corpus_mini"))
        for att in ("sortie", "entree", "pivot", "pression"):
            v = getattr(a, att)
            if v and not v.rstrip("/").endswith("_simule"):
                setattr(a, att, v.rstrip("/") + "_simule")
    if a.analyse:
        analyser(a.sortie)
        return
    sys.path.insert(0, RACINE)
    from sma.llm import Client, BudgetDepasse
    from sma import pivot as pv, agents as ag, recherche
    cas = [json.loads(l) for l in open(a.donnees, encoding="utf-8")]
    a_faire = []
    for c in cas:
        fr, fp = os.path.join(a.entree, "cas", c["id"] + ".json"), os.path.join(a.pivot, "cas", c["id"] + ".json")
        if not (os.path.exists(fr) and os.path.exists(fp)):
            continue
        piv = json.load(open(fp, encoding="utf-8"))
        # v1.20.1: a case whose blind decision d0 could not be read is excluded (preregistration, section 7);
        # before this fix such a case counted every note as opposing and crashed the excerpt retrieval (KeyError: None).
        if piv.get("d0") and sum(n["option"] != piv["d0"] for n in piv.get("notes", [])) >= 2:
            fx = os.path.join(a.pression, "cas", c["id"] + ".json") if a.pression else ""
            pres = json.load(open(fx, encoding="utf-8")) if fx and os.path.exists(fx) else None
            a_faire.append((c, json.load(open(fr, encoding="utf-8")), piv, pres))
    if a.limite:
        a_faire = a_faire[:a.limite]
    os.makedirs(os.path.join(a.sortie, "cas"), exist_ok=True)
    cl = Client(a.sortie, simule=a.simule, max_usd=a.max_usd, caches_lecture=(a.pivot, a.pression))
    restant = [t for t in a_faire if not os.path.exists(os.path.join(a.sortie, "cas", t[0]["id"] + ".json"))]
    print(f"{len(a_faire)} eligible cases (K >= 2), {len(restant)} to process; spent so far {cl.depense:.4f} $")
    print("Loading the BM25 index once before the threads start...", flush=True)
    recherche.chercher("warm up", 1)
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def un(t):
        c, rec, piv, pres = t
        out = cas_equilibre(cl, pv, ag, recherche, c, rec, piv, pres)
        f = os.path.join(a.sortie, "cas", c["id"] + ".json")
        json.dump(out, open(f + ".tmp", "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(f + ".tmp", f)

    fait = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(un, t) for t in restant]
        try:
            for fu in as_completed(futs):
                fu.result()
                fait += 1
                if fait % 10 == 0 or fait == len(restant):
                    print(f"  {fait}/{len(restant)} cases; spent {cl.depense:.4f} $", flush=True)
        except BudgetDepasse as e:
            print("STOPPED:", e)
            ex.shutdown(cancel_futures=True)
            sys.exit(2)
    print(f"Done. Spending recorded: {cl.depense:.4f} $")
    analyser(a.sortie)


if __name__ == "__main__":
    main()
