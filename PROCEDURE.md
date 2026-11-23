# sma-fiab — step-by-step procedure

*Multi-agent system of the thesis, MedQA text benchmark. Version 1.0 of 19 November 2026, before the pilot.*

This code is the experimental instrument of studies 1 to 3. It has been tested **in simulated mode only**: no real call could be made from the development environment, which has no access to OpenRouter. Figures obtained in simulated mode are fabricated by the simulator and have no scientific value. The first real result will be the pilot. Internal names are in French; see the glossary in `README.md`.

## 1. Contents of the archive

| File | Role |
|---|---|
| `config/modeles.json` | models M1 to M4 (IDs and prices checked on 19.11.2026), role assignment, parameters |
| `prompts/*.txt` | the 10 prompts, in English: A1, V_A2, A4, A5 (query then decision), A6, A8, V_A7, V_A10, debate |
| `sma/llm.py` | OpenRouter client: call log, cache, cost, spending limit, simulated mode |
| `sma/agents.py` | LLM agents and rule-based check of the case sheet (A2) |
| `sma/controle.py` | A7 (conflicts), A9 (vote, ranking, reliability score), A10 (referral threshold, shift alert) |
| `sma/orchestre.py` | orchestrator O: configurations S0 to S6 and the **verification tree** |
| `sma/politique.py` | policies V, C-fixe and C-risque, evaluated on the tree |
| `lancer.py` | runs the system on a file of questions (automatic resume) |
| `rejeu.py` | study 1: controlled interventions (case sheet, opinion, placebo) and replay of the downstream part |
| `analyse_pilote.py`, `etude1.py`, `etalonner.py`, `etude3.py` | reports, freezing of parameters, failure criterion |
| `donnees/` | the four files of the text benchmark (SHA-256 hashes checked on 19.11, identical to those of 11.11) |
| `injecter.py`, `sources_a5.py`, `Critere_echec_preenregistre_v1.1.md` | from the 11.11 archive; only the comments were translated |
| `tests/` | 10 unit tests, no model call |

## 2. What the system does for one case

1. **A1** (M1) writes the case sheet. Each fact carries an exact quote from the case.
2. **Rule-based A2** flags doubtful facts without any LLM: quote not found in the case, negation inconsistent with the quote, value not present in the quote. The flags are shown to the agents.
3. **Panel**, without any exchange between agents. All three see the case and the case sheet.
   - **A4** (M1): direct clinician.
   - **A5** (M2): writes a query, receives 3 textbook snippets (BM25), then answers.
   - **A6** (M3): devil's advocate, who first writes the competing hypothesis.
4. **A7** classifies the disagreement: none, low confidence (unanimous but one confidence below 60), or disagreement on the answer. In the last case, **A8** (M4) arbitrates on anonymised arguments: one block per option, with neither authors nor vote counts.
5. **S6 decision**: the unanimous answer, otherwise the arbiter's answer.

**The three verifications** (the "control points" of V):

| Point | Verifier | New information brought | Effect |
|---|---|---|---|
| A2 | V_A2 (M2) | fact-by-fact comparison with the text, guided by the rule-based flags | corrected sheet, then the panel is rerun |
| A7 | V_A7 (M4) | 6 textbook snippets, 3 for each of the two candidate options | replaces the decision |
| A10 | V_A10 (M3) | quotes from the case against the proposed answer | switches to the other candidate **only if the code finds at least one quote verbatim in the case** |

**The tree.** For each case, `lancer.py --configs arbre` computes the 8 paths: verify or not at A2, at A7 and at A10. Any policy, at any budget, is then evaluated **without any new call**, on exactly the same responses. The comparisons of study 3 are therefore perfectly paired, and the ablations cost nothing. The price is about 18 calls per case instead of 7; it is included in the estimate of section 4.

## 3. Installation (once)

Use Visual Studio Code with its integrated terminal (Terminal → New Terminal), or any PowerShell or Linux/Mac terminal: the commands are the same. Use a folder path without spaces or Cyrillic characters, e.g. `C:\these\sma-fiab`.

```
python --version                 -> 3.10 or later
python -m venv venv
venv\Scripts\activate            (Windows)   |   source venv/bin/activate   (Linux/Mac)
pip install requests numpy scipy scikit-learn rank_bm25 pytest
pip freeze > versions.txt
python -m pytest -q tests        -> 10 passed
python lancer.py --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote --simule
python analyse_pilote.py --sortie sorties/pilote_simule
```

If PowerShell refuses to activate the environment, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

Simulated mode writes to a `..._simule` folder and is never mixed with real results.

**A5 corpus** (about 212 MB, once):

```
python sources_a5.py telecharger
python sources_a5.py chercher "betamethasone fetal lung type II pneumocytes surfactant" 3
```

The first search builds the BM25 index. It takes several minutes and several GB of RAM (to be measured on your machine). The index is then reloaded from `corpus/bm25.pkl`.

**OpenRouter key.** Type it in the terminal only, never in the code, in a file or in a conversation:

```
PowerShell:  $env:OPENROUTER_API_KEY = "your_key"     $env:MAX_USD = "10"
Linux/Mac :  export OPENROUTER_API_KEY="your_key"     export MAX_USD=10
```

Also set a $10 credit limit on the key in your OpenRouter account. `MAX_USD` stops the program before that ceiling: it is a second safeguard, not the only one. Each new terminal: `cd` to the folder, activate `venv`, set the two variables again.

## 4. The pilot (50 questions)

**Step 1: 3 cases only.**

```
python lancer.py --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote --limite 3 --workers 1
```

Open `sorties/pilote/journal_appels.jsonl` and check three things:
- the raw responses (`reponse_brute`) are JSON;
- `modele_servi` matches the requested model;
- `cout` is filled in and `cout_source` equals `openrouter`.

**Step 2: the full pilot.** The 3 cases already done are not recomputed.

```
python lancer.py --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote
python rejeu.py  --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote --v_a2
python analyse_pilote.py --sortie sorties/pilote
```

**Step 3: read `rapport_pilote.md`.** The decision rules are fixed now, so that they are not chosen after seeing the results:

| Check | Rule |
|---|---|
| Second attempts (section 2) | above 5% for a component → adjust its prompt (format only), then rerun the pilot |
| Accuracy gap between M1, M2 and M3 (section 5) | above 15 points → replace the worst with a model from another family and rerun S0 for that model |
| Cost projection (section 3) | above $10 → first reduce the baselines (`--k_s1 3`), not the calibration or test sets |
| Served models (section 4) | unstable provider → pin the provider in `config/modeles.json` (`provider`) |
| Empty or nearly empty case sheets | revise the A1 prompt |

My own estimate, based on the real prompt lengths and assumed response lengths, is about **$4 in total**:

| Item | Estimate |
|---|---|
| Pilot | $0.27 |
| Calibration and study 1 | $1.06 |
| Test, with all baselines | $1.96 |
| Shift set | $0.66 |

The pilot will give the real figure.

**Draw no scientific conclusion from the pilot.** With 50 questions the confidence interval is about ±14 points. The pilot is only for tuning the system.

## 5. After the pilot: freeze

Once the prompts are stable, make a Git commit and a tag `v-pilote-ok`. From then on, nothing may be modified: neither the prompts, nor the code, nor `config/modeles.json`. `etalonner.py` records their hashes, and `etude3.py` reports any later change.

## 6. Calibration and study 1 (300 questions)

```
python lancer.py   --donnees donnees/medqa_etalonnage.jsonl --sortie sorties/etalonnage --configs arbre
python rejeu.py    --donnees donnees/medqa_etalonnage.jsonl --sortie sorties/etalonnage --v_a2
python etude1.py   --sortie sorties/etalonnage
python etalonner.py --sortie sorties/etalonnage
```

`etude1.md` contains the results of the first experimental paper:
- propagation per transfer, with confidence intervals;
- the **net ρ**: propagation minus the noise measured by the placebo;
- results by corruption type;
- the share of corruptions detected by the rule-based check;
- the share repaired by V_A2.

`gel.json` and `gel.sha256` freeze everything that criterion v1.1 requires to be frozen. Deposit the hash on OSF **before** step 7.

## 7. Test (once only) and shift set

```
python lancer.py --donnees donnees/medqa_test.jsonl         --sortie sorties/test     --configs S0,S1,S2,S3,S5,arbre
python lancer.py --donnees donnees/medxpertqa_decalage.jsonl --sortie sorties/decalage --configs arbre
python etude3.py --gel sorties/etalonnage/gel.json --test sorties/test --decalage sorties/decalage
```

`etude3.md` contains:
- the verdict of the criterion: SUCCESS, FAILURE or INCONCLUSIVE;
- budget B = 0.5 as a secondary analysis;
- the ablations of V (without ρ, without q, without β);
- the reference configurations S0 to S6;
- S8, referral to the physician, on MedQA and then on MedXpertQA.

If a command stops (network, spending limit), run it again: completed cases are kept, and calls already paid are read back from the cache. Raw API responses are never modified.

## 8. Common errors

| Message | Cause | Fix |
|---|---|---|
| `python` is not recognised | Python not on PATH | reinstall, ticking "Add python.exe to PATH" |
| `ModuleNotFoundError` | libraries installed outside the environment | activate `(venv)`, run the `pip install` line again |
| `OPENROUTER_API_KEY is not set` | new terminal, key not defined | set the variables again (section 3) |
| `Call failed after 5 attempts: ... 401` | wrong or revoked key | create a new key on OpenRouter |
| `... 402` | insufficient credit | add credit on OpenRouter |
| `STOPPED: Spent ... >= limit` | `MAX_USD` reached | expected: the safeguard worked |

Errors 429 (too many requests) and 5xx (server) are retried automatically.

## 9. Design choices to be validated with the supervisor

1. **What each verification does** (section 2). This is the core of the method; the definitions are design choices.
2. **The full tree.** About twice as many calls, but study 3 becomes exactly paired and the ablations are free.
3. **Correction of the gain formula.** The 2 November design document wrote `(1 − p)·β·q`. Since β is defined here directly as P(correct → wrong | verification), the factor q would count the effect twice. The code uses `gain = p·ρ·q − (1 − p)·β − λ·c`.
4. **ρ matters only at A2.** At A7 and A10 the verification acts directly on the decision, so ρ = 1. The candidate contribution "use measured propagation to decide" is therefore tested only at A2, and the ablation "V without ρ" will show whether it helps. This is a possible weakness of contribution C2.
5. **Approximate label for p at A2**: "V_A2 found something to correct". It is not ground truth: without physicians, the natural errors of the case sheet are unknown.
6. **Reading of condition (b) of criterion v1.1.** The strict reading is used: b > c and the Holm-adjusted exact McNemar p below 0.05. **Write this clarification into a dated version 1.2 of the criterion before opening the test set.** It is already recorded in `gel.json`.
7. **Simplifications relative to the 11.11 plan**:
   - A7 does not yet detect conflicts "on facts";
   - the arbiter cannot request the verification of a fact;
   - A9 does not choose the answer: the S6 rule decides, and A9 provides the reliability score and the second candidate;
   - S1 uses 5 samples.
8. **The clinicians see both the raw case and the case sheet.** A corrupted sheet may therefore be compensated by reading the case; this is precisely what study 1 measures. `rejeu.py --drapeaux masques` also measures propagation when the rule-based flags are disabled.
9. **Placebo.** Reordering the facts sometimes changes a model's answer, even at temperature 0. The net ρ removes this noise: without the placebo, propagation would be overestimated.
