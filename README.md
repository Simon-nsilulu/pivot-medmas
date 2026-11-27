# sma-fiab

Multi-agent LLM system for medical decision support, built as the experimental instrument of a PhD thesis on the
reliability of multi-agent LLM systems (text benchmarks: MedXpertQA, MedQA). Pilots: 19 November 2026; calibration:
23 November 2026; single preregistered test run: 25–27 November 2026.

- **To verify or reproduce the results of the papers, see `REPRODUCIBILITY.md`.**
- Step-by-step instructions: `PROCEDURE.md` (English) / `PROCEDURE_FR.md` (French).
- Simulated mode (`--simule`) is for testing only; figures produced in simulated mode have no scientific value.
- OpenRouter key: environment variable `OPENROUTER_API_KEY`, never stored in a file.

## Quick start

```
python -m venv venv && venv\Scripts\activate        (Linux/Mac: source venv/bin/activate)
pip install requests numpy scipy scikit-learn rank_bm25 pytest
python -m pytest -q tests
python lancer.py --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote --simule
```

## Glossary of internal names

Identifiers, file names, command-line options and JSON keys were kept in French so that data files and earlier
outputs stay compatible. Their meaning:

| Name | Meaning |
|---|---|
| `cas` | case (one clinical question) |
| `fiche`, `faits` | case sheet, facts (structured extraction produced by A1) |
| `citation`, `negation`, `valeur`, `unite`, `nom` | quote, negation, value, unit, name (fields of a fact) |
| `drapeaux` | flags raised by the rule-based check (A2) |
| `avis`, `panel` | opinion of a clinician agent, panel of clinicians (A4, A5, A6) |
| `arbitre` | arbiter (A8) |
| `conflit`: `AUCUN` / `CONFIANCE` / `REPONSE` | conflict: none / low confidence / disagreement on the answer |
| `decision_base`, `finales` | decision under rule S6, final answers of the verification tree |
| `arbre`, `branches`, `chemin_xyz` | verification tree, its branches, path with verification at A2 (x), A7 (y), A10 (z) |
| `reponse_ref` | reference (gold) answer |
| `rejeu`, `placebo` | replay (study 1), placebo intervention |
| `etalonnage`, `test`, `decalage`, `pilote` | calibration set, test set, distribution-shift set, pilot set |
| `gel.json` | frozen parameters (criterion v1.1, point 5) |
| `journal_appels.jsonl` | call log |
| `depense`, `cout`, `jetons` | spending, cost, tokens |
| `essais`, `_reprise`, `echec` | attempts, second attempt, failure to parse |
| `politique`, `C-fixe`, `C-risque` | policy, fixed-point verification baseline, risk-score baseline |
| `lancer.py`, `rejeu.py`, `etalonner.py`, `etude1.py`, `etude3.py` | run, replay, calibrate, study 1, study 3 |
| `--donnees`, `--sortie`, `--simule`, `--limite` | data file, output folder, simulated mode, limit on the number of cases |
| `injecter.py` types `NEGATION`, `SUPPRESSION`, `VALEUR`, `AJOUT` | negation flip, deletion, value change, added fact |

## Data and licences

- MedQA (Jin et al., 2021) and MedXpertQA (Zuo et al., 2025, MIT), files from github.com/gersteinlab/medagents-benchmark (commit 2e0ee957).
- Corpus of agent A5: MedRAG Textbooks (Xiong et al., Findings of ACL 2024), downloaded by `sources_a5.py`; no licence stated, research use only, not redistributed.
