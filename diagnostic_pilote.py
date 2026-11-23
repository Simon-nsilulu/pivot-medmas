"""Diagnostic of the pilot: why A1 fails, what V_A2 changes, which cases V_A7 / V_A10 break.
Writes <sortie>/diagnostic.md (short excerpts only, no full responses, no key).

  python diagnostic_pilote.py --sortie sorties/pilote"""
import argparse, collections, json, os, sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)
from sma.evaluation import charger


def court(t, n=160):
    t = (t or "").replace("\n", " ").replace("|", "/")
    return t if len(t) <= n else t[:n // 2] + " … " + t[-n // 2:]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sortie", required=True)
    a = p.parse_args()
    recs, journal = charger(a.sortie)
    J = [j for j in journal if j.get("phase", "principal") == "principal"]
    L = [f"# Pilot diagnostic — {os.path.basename(a.sortie.rstrip('/'))}", ""]

    # 1. A1
    a1 = [j for j in J if j["composant"] in ("A1", "A1_reprise") and not j["depuis_cache"]]
    L += ["## 1. A1 calls (case sheet)", "",
          f"finish_reason counts: {dict(collections.Counter((j['composant'], j.get('fin')) for j in a1))}", "",
          f"Output tokens: max {max((j['jetons_sortie'] or 0) for j in a1)}, "
          f"mean {sum((j['jetons_sortie'] or 0) for j in a1) / max(1, len(a1)):.0f} (limit in config: see max_tokens.A1)", ""]
    vides = [r["id"] for r in recs if "branches" in r and not r["branches"]["a2=0"]["fiche"]["faits"]]
    L += [f"Empty case sheets ({len(vides)}): {', '.join(vides)}", "",
          "| Case | Component | finish | Output tokens | End of the response |", "|---|---|---|---|---|"]
    for j in a1:
        if j["cas"] in vides or j["composant"] == "A1_reprise" or j.get("fin") != "stop":
            L.append(f"| {j['cas']} | {j['composant']} | {j.get('fin')} | {j['jetons_sortie']} | {court((j['reponse_brute'] or '')[-160:])} |")
    L.append("")

    # 2. V_A2
    L += ["## 2. What V_A2 changes", ""]
    tot = collections.Counter()
    ex = []
    for r in recs:
        au = (r.get("v_a2") or {}).get("audit")
        if not au:
            continue
        tot["cases audited"] += 1
        tot["corrections"] += len(au["corrections"])
        tot["deletions"] += sum(1 for c in au["corrections"] if c.get("fait_corrige") is None)
        tot["additions"] += len(au["faits_manquants"])
        tot["cases with only additions"] += int(not au["corrections"] and bool(au["faits_manquants"]))
        for c in au["corrections"]:
            tot["problem: " + str(c.get("probleme"))] += 1
        fiche = {f["id"]: f for f in r["branches"]["a2=0"]["fiche"]["faits"]}
        for c in au["corrections"][:2]:
            o = fiche.get(c["id"], {})
            n = c.get("fait_corrige") or {}
            apres = "DELETED" if not n else f"{court(n.get('citation'), 80)} (neg={n.get('negation')}, val={n.get('valeur')})"
            avant = f"{court(o.get('citation'), 80)} (neg={o.get('negation')}, val={o.get('valeur')})"
            ex.append(f"| {r['id']} | {c['id']} | {c.get('probleme')} | {avant} | {apres} |")
    L += [", ".join(f"{k}: {v}" for k, v in tot.items()), "", "| Case | Fact | Problem | Before | After |", "|---|---|---|---|---|"] + ex[:25] + [""]

    # 3. V_A7 and V_A10
    def chemin(r, a2, a7, a10):
        return r["branches"][f"a2={a2}"]["finales"][f"a7={a7}"][f"a10={a10}"]
    for nom, cle, ch in (("V_A7", "v7", (0, 1, 0)), ("V_A10", "v10", (0, 0, 1))):
        L += [f"## 3. Cases changed by {nom} alone (branch a2=0)", "",
              "| Case | Gold | Before | After | Effect | Verifier rationale |", "|---|---|---|---|---|---|"]
        for r in recs:
            if "branches" not in r or "a2=1" not in r["branches"]:
                continue
            av, ap = chemin(r, 0, 0, 0), chemin(r, *ch)
            if av != ap:
                br = r["branches"]["a2=0"]
                v = br.get("v7") if cle == "v7" else (br.get("v10") or {}).get("a7=0")
                eff = "fixed" if ap == r["reponse_ref"] else ("BROKEN" if av == r["reponse_ref"] else "wrong -> wrong")
                extra = f"candidates {v.get('candidats')}; " if cle == "v7" and v else ""
                if cle == "v10" and v:
                    extra = f"grounded quotes: {court('; '.join(v.get('citations_ancrees', [])), 100)}; "
                L.append(f"| {r['id']} | {r['reponse_ref']} | {av} | {ap} | {eff} | {extra}{court((v or {}).get('rationale'), 200)} |")
        L.append("")

    # 4. providers per model
    L += ["## 4. Providers per model (paid calls)", ""]
    pv = collections.defaultdict(collections.Counter)
    for j in journal:
        if not j["depuis_cache"]:
            pv[j["role_modele"]][j.get("fournisseur")] += 1
    for m in sorted(pv):
        L.append(f"- {m}: " + ", ".join(f"{k} {v}" for k, v in pv[m].most_common()))
    out = os.path.join(a.sortie, "diagnostic.md")
    open(out, "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L))
    print("\nWritten:", out)


if __name__ == "__main__":
    main()
