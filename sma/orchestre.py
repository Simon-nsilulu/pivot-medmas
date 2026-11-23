"""Orchestrator (O): runs the configurations for one case, records everything, and builds the verification tree.

Verification tree: for each case, the 2 x 2 x 2 paths are computed (verify or not at A2, A7, A10).
Any policy (V, C-fixe, C-risque, at any budget) is then evaluated WITHOUT any new call and on exactly
the same responses, so the comparisons of study 3 are perfectly paired."""
from . import agents as ag
from . import controle as ct

PANEL = [("A4", "M1"), ("A5", "M2"), ("A6", "M3")]


def branche(cl, cas, fiche, drapeaux, panel_def=PANEL):
    panel = [ag.clinicien(cl, r, m, cas, fiche, drapeaux) for r, m in panel_def]
    conflit = ct.a7_conflit(panel)
    arbitre = ag.a8_arbitre(cl, cas, fiche, drapeaux, panel) if conflit == "REPONSE" else None
    return {"fiche": fiche, "drapeaux": drapeaux, "panel": panel, "conflit": conflit, "arbitre": arbitre,
            "decision_base": ct.decision_s6(panel, arbitre), "decision_s4": ct.vote(panel)}


def _justification(br, decision, v7=None):
    if v7 and v7.get("answer") == decision:
        return v7.get("rationale", "")
    if br.get("arbitre") and br["arbitre"].get("answer") == decision:
        return br["arbitre"].get("rationale", "")
    for a in br["panel"]:
        if a.get("answer") == decision:
            return a.get("rationale", "")
    return ""


def completer_verifications(cl, cas, br):
    """Add to a branch the outputs of V_A7 and of V_A10 (with and without V_A7)."""
    base = br["decision_base"]
    br["finales"] = {}
    if base is None:
        br["v7"] = None
        br["finales"] = {"a7=0": {"a10=0": None, "a10=1": None}, "a7=1": {"a10=0": None, "a10=1": None}}
        return br
    cand = [base, ct.deuxieme(cas["options"], br["panel"], br["arbitre"], base)]
    v7 = ag.v_a7(cl, cas, br["fiche"], br["drapeaux"], cand)
    br["v7"] = v7
    br["v10"] = {}
    for a7 in (0, 1):
        dec = (v7.get("answer") or base) if a7 else base
        alt = cand[1] if dec == cand[0] else cand[0]
        v10 = ag.v_a10(cl, cas, dec, _justification(br, dec, v7 if a7 else None), alt)
        br["v10"][f"a7={a7}"] = v10
        br["finales"][f"a7={a7}"] = {"a10=0": dec, "a10=1": v10.get("reponse", dec)}
    return br


def executer_cas(cl, cas, configs, k_s1=5, modeles_s0=("M1", "M2", "M3", "M4")):
    rec = {"id": cas["id"], "banc": cas["banc"], "reponse_ref": cas["reponse_ref"], "n_options": len(cas["options"])}
    if "S0" in configs:
        rec["S0"] = {m: ag.clinicien(cl, "A4", m, cas, None, composant="S0_A4") for m in modeles_s0}
    if "S1" in configs:
        t = cl.cfg["parametres"]["temperature_echantillons_S1"]
        rec["S1"] = [ag.clinicien(cl, "A4", "M1", cas, None, echantillon=i + 1, temperature=t, composant="S1_A4") for i in range(k_s1)]
    if "S2" in configs:
        rec["S2"] = [ag.clinicien(cl, r, "M1", cas, None, composant="S2_" + r) for r, _ in PANEL]
    if "S3" in configs:
        rec["S3"] = [ag.clinicien(cl, r, m, cas, None, composant="S3_" + r) for r, m in PANEL]
    besoin_fiche = any(c in configs for c in ("S4", "S5", "S6", "arbre"))
    if besoin_fiche:
        fiche0, info = ag.a1_fiche(cl, cas)
        dr0 = ag.a2_code(cas, fiche0)
        rec["a1"] = info
        br0 = branche(cl, cas, fiche0, dr0)
        rec["branches"] = {"a2=0": br0}
        if "S5" in configs:
            t2 = [ag.debat_tour2(cl, a["role"], a["modele"], cas, fiche0, dr0, a, [b for b in br0["panel"] if b is not a])
                  for a in br0["panel"]]
            rec["S5"] = {"tour2": t2, "decision": ct.vote(t2)}
        if "arbre" in configs:
            fiche1, info2 = ag.v_a2(cl, cas, fiche0, dr0)
            rec["v_a2"] = {k: v for k, v in info2.items()}
            if info2.get("modifiee"):
                br1 = branche(cl, cas, fiche1, ag.a2_code(cas, fiche1))
            else:
                br1 = {k: v for k, v in br0.items()}
                br1["identique_a2=0"] = True
            completer_verifications(cl, cas, br0)
            if br1.get("identique_a2=0"):
                br1.update({k: br0[k] for k in ("v7", "v10", "finales")})
            else:
                completer_verifications(cl, cas, br1)
            rec["branches"]["a2=1"] = br1
    return rec
