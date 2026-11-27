# Reproducibility guide (for reviewers and readers)

This repository contains the code, prompts, configuration and preregistration documents behind two papers:

| Paper | Data used | Code version (git tag) |
|---|---|---|
| Nsilulu, Kashirina. *Error propagation or instability: a placebo-controlled study of a medical multi-agent system* (Artificial Intelligence and Decision Making, submitted) | calibration set only (300 MedXpertQA questions) | `aidm-study1` |
| Nsilulu, Kashirina. *When consensus misleads: a preregistered evaluation of verification in a medical multi-agent system* (submitted) | test set (500 MedXpertQA) and population-shift set (500 MedQA) | `ic-test-run` |

The model outputs (per-case records, call logs and the response cache) are archived separately: **[DOI of the data
archive — to be added]**. With this archive, every table and figure can be recomputed **offline, without an API key and
at no cost**, because the analysis scripts only read the recorded outputs.

## 1. Install

```
python -m venv venv
venv\Scripts\activate            (Linux/Mac: source venv/bin/activate)
pip install requests numpy scipy scikit-learn rank_bm25 pytest
python -m pytest -q tests        (13 tests must pass)
```

## 2. Check the frozen state

- Preregistration documents: `Critere_echec_preenregistre_v1.1.md`, `..._v1.2_PROJET.md` (points 1–10, adopted
  unchanged) and `Critere_echec_preenregistre_v1.3.md` (final). Their commits are visible with `git log --follow <file>`.
- Frozen parameters: `sorties/etalonnage/gel.json`, SHA-256
  `6d7c513d4dc98f081aa98d59589c788575ded9a196e2c2165a8480f9941f10b1`. It also stores the SHA-256 of every code file
  used by the pipeline; `etude3.py` reports any file modified since freezing.
- Data splits: `preparer_medxpertqa.py` regenerates the MedXpertQA files from the public MedAgentsBench repository
  (commit `2e0ee957`, seed 2026). Expected SHA-256 of the files are listed in the criterion documents.
- `CHANGES.md` lists every change, with its date and its reason.

## 3. Recompute the results offline

Extract the data archive so that `sorties/etalonnage`, `sorties/test` and `sorties/decalage` exist, then:

| Result | Command |
|---|---|
| Paper 1, Tables 2–3 (and the data of Fig. 2) | `python etude1.py --sortie sorties/etalonnage` |
| Paper 1, Section 3.1 and Table 4 (exploratory) | `python etude1_complements.py --sortie sorties/etalonnage` |
| Calibration of the policies (parameters in gel.json) | `python etalonner.py --sortie sorties/etalonnage` |
| Paper 2, H1, Tables 1–2, Fig. 3 and Fig. 6 | `python etude3.py --gel sorties/etalonnage/gel.json --test sorties/test --decalage sorties/decalage` |
| Paper 2, H2, Figs. 4–5 | `python stabilite.py --sortie sorties/test` (and `--sortie sorties/etalonnage` for the calibration values) |

Note: rerunning `etalonner.py` rewrites `gel.json`; compare its hash before and after, or run it on a copy.

## 4. Rerun the models (optional, paid)

`lancer.py` and `rejeu.py` call the models through OpenRouter (see `PROCEDURE.md`). With the response cache from the
archive, a rerun reuses the recorded responses and costs nothing. Without the cache, new calls are made; results may
differ because hosted models and providers change over time, even at temperature 0 with fixed providers. The models,
providers and parameters used are in `config/modeles.json`.

## 5. Known deviations (also reported in the papers)

- The test run was interrupted twice by provider rate limits (HTTP 429) and resumed with the same command; completed
  cases and cached responses were reused.
- `rejeu.py` and `sma/mock.py` were modified after freezing (v1.11: additional exploratory replays). They are not used
  by the H1 pipeline; `rejeu.py` v1.11 is the version named in criterion v1.3 for H2.
- The heading of the `etude3.py` report still reads "criterion v1.1"; the decision rule applied is that of v1.2/v1.3
  (identical for H1 except the strict reading of condition (b), which the code implements).

## 6. Not included

- The MedRAG textbook corpus used by agent A5 (third-party data): download it with `python sources_a5.py`.
- No API key, personal data or credentials are stored in this repository or in the data archive.
