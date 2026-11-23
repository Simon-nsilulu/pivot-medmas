"""Pilot report: accuracies (indicative only), readability of responses, real cost and projection, served models,
panel agreement, case sheet, and raw effect of each verification. Writes <sortie>/rapport_pilote.md.

  python analyse_pilote.py --sortie sorties/pilote
The pilot is for tuning the system, NOT for drawing conclusions: 50 questions give intervals of about +/- 14 points."""
import argparse, collections, json, os, sys
import numpy as np

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from sma.evaluation import charger, matrice, wilson, pct, reponses

GROUPES = [("Baselines S0-S3", ("S0_", "S1_", "S2_", "S3_")), ("Debate S5", ("DEBAT_",)),
           ("System: case sheet A1", ("A1",)), ("System: panel A4-A6", ("A4", "A5", "A6")), ("System: arbiter A8", ("A8",)),
           ("Verification V_A2", ("V_A2",)), ("Verification V_A7", ("V_A7",)), ("Verification V_A10", ("V_A10",))]
REPLAY = "Study 1: replays"


def groupe(comp):
    for nom, pref in GROUPES:
        if any(comp == p or comp.startswith(p + "_") or (p.endswith("_") and comp.startswith(p)) for p in pref):
            return nom
    return "other"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sortie", required=True)
    a = p.parse_args()
    recs, journal = charger(a.sortie)
    n = len(recs)
    L = [f"# Pilot report — {os.path.basename(a.sortie.rstrip('/'))}", ""]
    simule = any("SIMULATED" in (j.get("modele_servi") or "") for j in journal)
    if simule:
        L += ["**SIMULATED MODE: the figures below are fabricated by the simulator and have no scientific value.**", ""]
    L += [f"Cases processed: {n}.", ""]

    # 1. accuracy
    M = matrice(recs)
    L += ["## 1. Accuracy (indicative, 95% Wilson CI)", "", "| Configuration | Accuracy | 95% CI |", "|---|---|---|"]
    ordre = [k for k in M if not k.startswith("chemin_")] + sorted(k for k in M if k.startswith("chemin_"))
    for k in ordre:
        e, lo, hi = wilson(M[k].sum(), n)
        L.append(f"| {k} | {pct(e)}% | {pct(lo)}–{pct(hi)} |")
    L += ["", "chemin_xyz: x = verification at A2, y = at A7, z = at A10 (1 = done). chemin_000 = S6.", ""]

    # 2. readability
    L += ["## 2. Unreadable responses and second attempts", "", "| Component | Calls | Second attempts | Rate |", "|---|---|---|---|"]
    c_tot = collections.Counter(j["composant"].replace("_reprise", "") for j in journal if j.get("phase", "principal") == "principal")
    c_rep = collections.Counter(j["composant"].replace("_reprise", "") for j in journal if j["composant"].endswith("_reprise"))
    for k in sorted(c_tot):
        if c_rep[k]:
            L.append(f"| {k} | {c_tot[k]} | {c_rep[k]} | {pct(c_rep[k] / c_tot[k])}% |")
    echecs = sum(1 for r in recs for a in (r.get("S0", {}) or {}).values() if a.get("echec"))
    L += ["", f"S0 opinions still unreadable after two attempts: {echecs} (counted as wrong, rule of criterion v1.1).", ""]

    # 3. cost
    payes = [j for j in journal if not j["depuis_cache"]]
    cout = collections.defaultdict(float); jet_e = collections.defaultdict(int); jet_s = collections.defaultdict(int)
    for j in payes:
        g = groupe(j["composant"]) if j.get("phase", "principal") == "principal" else REPLAY
        cout[g] += j["cout"] or 0; jet_e[g] += j["jetons_entree"] or 0; jet_s[g] += j["jetons_sortie"] or 0
    total = sum(cout.values())
    L += ["## 3. Real cost", "", f"Total paid: **{total:.4f} $** for {n} cases ({len(payes)} paid calls, {len(journal) - len(payes)} served from cache).", "",
          "Source of the cost figures: " + ", ".join(f"{k} ({v} calls)" for k, v in collections.Counter(j.get("cout_source") for j in payes).items()) + ".", "",
          "| Item | Cost | $ per case | Input / output tokens per case |", "|---|---|---|---|"]
    for g in sorted(cout):
        L.append(f"| {g} | {cout[g]:.4f} $ | {cout[g] / n:.5f} | {jet_e[g] // n} / {jet_s[g] // n} |")
    par_cas = {g: cout[g] / n for g in cout}
    sys_arbre = sum(v for g, v in par_cas.items() if g.startswith(("System", "Verification")))
    ref = sum(v for g, v in par_cas.items() if g.startswith(("Baselines", "Debate")))
    rej = par_cas.get(REPLAY, None)
    L += ["", "**Projection (from the costs measured here)**:", ""]
    proj = [("System + tree, calibration (300) + test (500) + shift (300)", 1100 * sys_arbre),
            ("Baselines S0-S3 and debate S5, test (500)", 500 * ref)]
    if rej is not None:
        proj.append(("Study 1, replays on calibration (300)", 300 * rej))
    else:
        proj.append(("Study 1: run rejeu.py on the pilot to measure it", float("nan")))
    for nom, v in proj:
        L.append(f"- {nom}: {v:.2f} $")
    L += [f"- **Projected total: {np.nansum([v for _, v in proj]):.2f} $** (excluding possible reruns)", ""]

    # 4. served models
    L += ["## 4. Models actually served (to be frozen in gel.json)", "", "| Role | Requested | Served | Providers |", "|---|---|---|---|"]
    serv = collections.defaultdict(collections.Counter); four = collections.defaultdict(collections.Counter)
    for j in payes:
        serv[(j["role_modele"], j["modele_demande"])][j.get("modele_servi")] += 1
        four[(j["role_modele"], j["modele_demande"])][j.get("fournisseur")] += 1
    for (r, d), c in sorted(serv.items()):
        L.append(f"| {r} | {d} | {', '.join(f'{k} ({v})' for k, v in c.items())} | {', '.join(f'{k} ({v})' for k, v in four[(r, d)].items())} |")
    lat = [j["latence_s"] for j in payes if j.get("latence_s")]
    L += ["", f"Median latency per call: {np.median(lat):.1f} s." if lat else "", ""]

    # 5. choice of models
    L += ["## 5. Help for choosing M1, M2, M3", ""]
    s0 = {k[3:]: v for k, v in M.items() if k.startswith("S0_")}
    if s0:
        ex = {m: v.mean() for m, v in s0.items()}
        panel = [m for m in ("M1", "M2", "M3") if m in ex]
        ecart = (max(ex[m] for m in panel) - min(ex[m] for m in panel)) if panel else float("nan")
        L += [", ".join(f"{m}: {pct(v)}%" for m, v in ex.items()) + ".", "",
              f"Gap between the best and the worst of the three panel models: {pct(ecart)} points. "
              "Rule fixed in advance: if the gap exceeds 15 points, replace the worst model with a model from another family "
              "and rerun the S0 pilot for that model only (otherwise the panel measures the strength of one model, not diversity).", ""]
        if "M4" in ex and panel and ex["M4"] < max(ex[m] for m in panel):
            L += ["Warning: the arbiter M4 is less accurate on its own than the best clinician of the panel.", ""]
        if "M5" in ex:
            L += [f"Candidate arbiter M5 ({json.load(open(os.path.join(RACINE, 'config', 'modeles.json')))['M5']['id']}): "
                  f"{pct(ex['M5'])}% alone, against {pct(ex.get('M4', float('nan')))}% for M4, on the same questions.", ""]

    # 6. panel
    if "branches" in recs[0]:
        b0 = [r["branches"]["a2=0"] for r in recs]
        conf = collections.Counter(b["conflit"] for b in b0)
        L += ["## 6. Panel and case sheet", "",
              f"Conflicts (A7): {dict(conf)}. Arbiter called in {pct(conf['REPONSE'] / n)}% of cases.", ""]
        unan = [r for r, b in zip(recs, b0) if b["conflit"] != "REPONSE"]
        if unan:
            L.append(f"Accuracy when the panel is unanimous: {pct(np.mean([b['decision_base'] == r['reponse_ref'] for r, b in zip(recs, b0) if b['conflit'] != 'REPONSE']))}% ({len(unan)} cases).")
        roles = ["A4", "A5", "A6"]
        ok = {ro: np.array([int(b["panel"][i].get("answer") == r["reponse_ref"]) for r, b in zip(recs, b0)]) for i, ro in enumerate(roles)}
        L += ["", "Accuracy of each panel member (with the case sheet): " + ", ".join(f"{ro} {pct(v.mean())}%" for ro, v in ok.items()) + ".", ""]
        for i in range(3):
            for j in range(i + 1, 3):
                e1, e2 = 1 - ok[roles[i]], 1 - ok[roles[j]]
                L.append(f"- shared errors {roles[i]}–{roles[j]}: {int((e1 & e2).sum())} cases; error correlation {np.corrcoef(e1, e2)[0, 1]:.2f}" if e1.std() > 0 and e2.std() > 0 else f"- {roles[i]}–{roles[j]}: zero variance")
        nf = [len(b["fiche"]["faits"]) for b in b0]; nd = [len(b["drapeaux"]) for b in b0]
        L += ["", f"Case sheet: {np.mean(nf):.1f} facts on average; {np.mean(nd):.2f} facts flagged by the rule-based check; "
              f"empty sheets: {sum(x == 0 for x in nf)}.", ""]
        if "v_a2" in recs[0]:
            L.append(f"V_A2 modified the case sheet in {pct(np.mean([bool(r['v_a2'].get('modifiee')) for r in recs]))}% of cases; "
                     f"substantive change (deletion, negation or value) in {pct(np.mean([bool(r['v_a2'].get('substantielle')) for r in recs]))}%.")
            st = collections.Counter()
            for r in recs:
                st.update((r["v_a2"].get("stats") or {}))
            if st:
                L.append("V_A2 operations (all cases): " + ", ".join(f"{k} {v}" for k, v in st.items()) + ".")
            L.append("")

    # 7. raw effect of the verifications
    if "chemin_000" in M:
        L += ["## 7. Raw effect of each verification alone (fixed / broken)", "", "| Point | Wrong -> correct | Correct -> wrong | Net |", "|---|---|---|---|"]
        for nom, k in (("A2", "chemin_100"), ("A7", "chemin_010"), ("A10", "chemin_001")):
            x, y = M[k], M["chemin_000"]
            L.append(f"| {nom} | {int(((x == 1) & (y == 0)).sum())} | {int(((x == 0) & (y == 1)).sum())} | {int(x.sum() - y.sum()):+d} |")
        L += ["", "These counts only check that each verification works; q and beta will be estimated on the calibration set.", ""]
    out = os.path.join(a.sortie, "rapport_pilote.md")
    open(out, "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L))
    print("\nWritten:", out)


if __name__ == "__main__":
    main()
