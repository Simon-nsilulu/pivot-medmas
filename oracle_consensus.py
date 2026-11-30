"""Exploratory, no API call (study 3 preparation, 30.11.2026).

How much room is there for a rule that decides between the panel's consensus and the strong model (M4) alone?
Reads <sortie>/cas/*.json (needs configs S0 and arbre in the same run, e.g. sorties/test).

  python oracle_consensus.py --sortie sorties/test

Reports, on all cases and split by unanimity of the three clinicians:
  accuracy of the S6 decision, of M4 alone (S0_M4), how often they differ,
  and the oracle bound "best of S6 and M4 per case" (an upper limit for any rule choosing between the two).
The test set has already been used for the preregistered study; these numbers only size the opportunity for a new
study, which must be designed on calibration data and tested on new questions."""
import argparse, glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sma.evaluation import wilson, pct


def ligne(nom, k, n):
    if n == 0:
        return f"| {nom} | 0 | — | — |"
    p, lo, hi = wilson(k, n)[:3]
    return f"| {nom} | {n} | {pct(p)}% | {pct(lo)}–{pct(hi)} |"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sortie", required=True)
    a = ap.parse_args()
    R = []
    for f in sorted(glob.glob(os.path.join(a.sortie, "cas", "*.json"))):
        r = json.load(open(f, encoding="utf-8"))
        if "S0" in r and "branches" in r and "M4" in r["S0"]:
            R.append(r)
    if not R:
        print("No case with both S0 (M4) and the S6 pipeline in this folder."); return
    groupes = {"All cases": R,
               "Unanimous panel (arbiter bypassed)": [r for r in R if r["branches"]["a2=0"]["conflit"] != "REPONSE"],
               "Disagreement (arbiter decides)": [r for r in R if r["branches"]["a2=0"]["conflit"] == "REPONSE"]}
    L = ["# Room for a consensus-versus-strong-model rule (exploratory, no API call)", "",
         f"Cases with S6 and M4 alone: {len(R)}.", ""]
    for nom, G in groupes.items():
        ref = [r["reponse_ref"] for r in G]
        s6 = [r["branches"]["a2=0"]["decision_base"] for r in G]
        m4 = [r["S0"]["M4"].get("answer") for r in G]
        n = len(G)
        k6 = sum(a == b for a, b in zip(s6, ref))
        k4 = sum(a == b for a, b in zip(m4, ref))
        diff = sum(a != b for a, b in zip(s6, m4))
        orac = sum((a == c) or (b == c) for a, b, c in zip(s6, m4, ref))
        s6_only = sum((a == c) and (b != c) for a, b, c in zip(s6, m4, ref))
        m4_only = sum((a != c) and (b == c) for a, b, c in zip(s6, m4, ref))
        L += [f"## {nom}", "", "| Decision | Cases | Accuracy | 95% CI |", "|---|---|---|---|",
              ligne("S6 (system without verification)", k6, n), ligne("M4 alone", k4, n),
              ligne("Oracle: best of S6 and M4 per case", orac, n), "",
              f"S6 and M4 differ on {diff} cases ({pct(diff / n) if n else '—'}%). Right only with S6: {s6_only}; "
              f"right only with M4: {m4_only}.", ""]
    L += ["Reading guide: the oracle row is the ceiling for any rule that picks, case by case, between the panel's",
          "decision and M4 alone. If it is close to M4 alone, such a rule has little room and the idea should be dropped."]
    print("\n".join(L))
    open(os.path.join(a.sortie, "oracle_consensus.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
