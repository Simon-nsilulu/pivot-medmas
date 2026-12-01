# Changes (before any calibration or test run)

All changes below were made after the MedQA pilot (50 questions, 19.11.2026) and before any run on the calibration or test
sets. They must be reported in the paper as pilot-driven adjustments.

## v1.20.1 — 01.12.2026 (fix during the confirmation run, declared as a deviation)
- `equilibre.py`: cases whose blind decision d0 is unreadable are skipped, as section 7 of the preregistration already
  requires for the analysis. Before the fix, such a case was treated as having every note opposed to d0 and stopped the
  run at the excerpt retrieval (`KeyError: None`) after 180 of 250 cases. No decision already computed is changed; the
  frozen analysis (`confirmation_analyse.py`) already excluded these cases. `pression.py` computed E5 conditions for
  them too; they are excluded by the analysis in the same way.

## v1.20 — 01.12.2026 (study 3: confirmation on the reserve, before the reserve is written)
- `Preenregistrement_confirmation_v1.md`: four primary one-sided hypotheses (H1–H4, Holm), secondary analyses,
  exclusions, budget; frozen and pushed with the tag `confirmation-v1` before the reserve file exists.
- `preparer_medxpertqa.py --reserve`: writes `medxpertqa_reserve.jsonl` (411 questions) and prints the id hash to compare
  with the one recorded on 30.11.2026.
- `base_aveugle.py`: blind decision d0 and decision with all notes d1, byte-identical requests to pivot.py, output in
  the PIVOT record format so that `pression.py` and `equilibre.py` run unchanged.
- `confirmation_analyse.py`: the preregistered analysis (no call). Applied to the development data as a code check, it
  reproduces the development figures (H1 +17.9, H2 +27.1, H3 +41.2 / −14.9 points, H4 36.0 % vs 45.7 %).
- `tests/test_pivot.py`: tests of Holm, exact McNemar, bootstrap p-value and of the blind-baseline requests. 23 tests.

## v1.19 — 01.12.2026 (study 3: experiment E6, resistance-receptivity frontier)
- `equilibre.py`: experiment E6 at maximum pressure (all opposing notes) with arms B0–B6: own blind rationale as an
  anonymous agreeing note, length placebo, stance-without-content placebo, BM25 textbook excerpts for every option under
  discussion, rationale + excerpts, real agreeing advisor (K = 2), excerpt placebo; analysis with paired bootstrap,
  exact McNemar and the frozen frontier criterion (`--analyse`). `Protocole_E6_equilibre_v1.md` frozen before any E6 call.
- `sma/llm.py`: optional read-only caches of earlier runs (`caches_lecture`). A request found there is copied into the
  current cache and logged as served from cache; request bodies are unchanged, so B0, the d0 rationale and B5 cost nothing.
- `tests/test_pivot.py`: test of the E6 blocks (added note, placebos, excerpts). 21 tests.

## v1.18 — 01.12.2026 (study 3: exploratory analyses and experiment E5)
- `pivot_explo.py`: exploratory breakdown of the PIVOT development run (no call).
- `pression.py`: experiment E5, causal dose-response of majority pressure (all subsets of the opposing notes, arms
  full and stance-only), with its analysis (`--analyse`). `Protocole_E5_pression_v1.md` frozen before any E5 call.
- `tests/test_pivot.py`: test of the subset enumeration and renumbering.

## v1.17 — 30.11.2026 (study 3: PIVOT, before any call on the development set)
- New `sma/pivot.py`: causal targeting of verification in inter-agent messages. The advisors' opinions become anonymous
  notes split into sentences; the decider (M4) answers blind and with the notes; on a revision, 32 random sentence
  ablations + 8 held-out, a sparse logistic surrogate, at most 3 candidate sentences, confirmation by removal, two form
  placebos, isolated verification of the candidates by an independent verifier MV, repair, and a matched-budget random
  control. Stance-only and reflection controls are recorded for the PCRA ablation.
- New prompts `pivot_decideur.txt` (role PIV_D) and `pivot_verificateur.txt` (role PIV_V).
- New `pivot.py` (runner with resume, simulated mode, budget limit, determinism check) and `pivot_analyse.py`
  (all variants from one record per case, P1, P5, fidelity, cost, feasibility stop rule).
- `config/modeles.json`: roles PIV_D (M4) and PIV_V (MV); entry MV left as A_CHOISIR, real runs refuse to start until it
  is filled. `sma/llm.py`: optional `variante` (OpenRouter `user` field) to bypass the cache on purpose; requests without
  it are byte-identical, so every existing cache entry stays valid. `sma/mock.py`: simulated PIV_V answers.
- `preparer_medxpertqa.py`: files are now written with LF line endings on every OS (on Windows the text mode wrote CRLF,
  so the regenerated pilot file differed in bytes from the committed one). `--dev`: development set = the next 300 questions of the frozen order; the confirmatory
  reserve is only counted, not written.
- `Critere_faisabilite_PIVOT_v1.md`: feasibility stop rule fixed before the run. `tests/test_pivot.py`: 6 tests,
  including an end-to-end case where a planted pivot sentence is found, confirmed, contradicted and repaired.

## v1.16 — 30.11.2026 (exploratory, no API call, preparation of study 3)
- New `oracle_consensus.py`: accuracy of S6 and of M4 alone by unanimity of the panel, and oracle bound of a rule
  choosing between them case by case. Reads existing outputs only.

## v1.14 — 27.11.2026 (documentation only, after the test run)
- `REPRODUCIBILITY.md` for reviewers: tags of the code versions used by each paper, offline recomputation of every
  table and figure from the archived outputs, known deviations. `README.md`: status updated. No code change.
- Data archive published on Zenodo: https://doi.org/10.5281/zenodo.24575878 (link added to `REPRODUCIBILITY.md`).

## v1.13 — 25.11.2026 (preregistration before the test run)
- `Critere_echec_preenregistre_v1.3.md`: points 1–10 of v1.2 unchanged; new confirmatory hypothesis H2 (instability of
  the S6 decision under two placebo reorderings predicts its error; AUROC of u = 1[k ≥ 1], success if the bootstrap
  2.5th percentile > 0.5, alpha 0.025 one-sided; inconclusive if < 30 errors or < 30 unstable cases).
- `stabilite.py` section 5: implementation of the H2 decision rule and of its secondary analyses. Binary score chosen on
  the calibration set (AUROC 0.587 binary vs 0.579 ordinal).

## v1.12 — 25.11.2026 (exploratory, calibration set only, no API call)
- New `stabilite.py`: is the instability of the decision under placebo reorderings a signal of error, and does it add
  information to clinician disagreement? Accuracy by number of reorderings that change the decision (k = 0/1/2),
  crossing with unanimity, AUROC with bootstrap CI, selective answering on stable cases, and majority vote over
  {original, placebo 1, placebo 2} (known baseline). Reads existing files only; writes `stabilite.md` / `stabilite.json`.
- Not preregistered. Any confirmatory use on the test set must be added to the criterion v1.2 BEFORE the test run.

## v1.11 — 24.11.2026, exploratory complements to study 1 (calibration set only)

- Not preregistered; added after the study 1 results, for the AIDM paper; they do not touch gel.json, the test set or the
  preregistered replay results (checked: existing `fiche`, `message`, `placebo` entries are left identical).
- `rejeu.py`: new types `placebo2` (second independent reordering, to measure the variability of the noise) and
  `fiche_seule` (agents downstream of A1 see only the case sheet and the question sentence; original, same corruption and
  same placebo replayed). Saved records are now completed instead of overwritten.
- New `etude1_complements.py` (writes etude1_complements.md/.json; etude1.md/.json are not modified).
- `sma/mock.py`: identifies the case by its options when the case text is absent (simulated mode only).

## v1.10 — 23.11.2026, after calibration, before the test set is opened

- Calibration (`etalonner.py`, first gel.json SHA-256 61e68b7d…): the referral threshold for S8 is infinite: on MedXpertQA
  (system accuracy about 37%) no threshold keeps the 95% upper bound of the error rate under the frozen target of 10%,
  so S8 would refer every case. The target is NOT changed.
- Added to `etude3.py`, as an exploratory analysis declared before the test: a risk-coverage table (accuracy on the 10%,
  20%, 40%, 60%, 80%, 100% of cases with the highest A9 reliability score), which needs no target error rate. Set labels
  corrected ("Main test set", "Shift set"); MedXpertQA is now the main set and MedQA the shift set.
- `etalonner.py` is rerun after this commit so that gel.json records the hash of the final `etude3.py`; the parameters
  are unchanged (deterministic estimation from the same saved results).

## v1.9.1 — 23.11.2026, bug fix during calibration (before gel.json existed)

- `sma/controle.py`, `signaux_a10`: when V_A7's response was unreadable (`answer = None`), the signal `a7_a_change` was
  `int(None)` and `etalonner.py` crashed. Fixed with `bool()`; no other effect. The bug is in code that only reads the
  saved results: no model call depends on it, so the calibration runs (`lancer.py`, `rejeu.py`) stay valid and are not
  rerun. One unit test added (13 tests). Committed before `etalonner.py` was run again.

## v1.9 — 20.11.2026, protocol ready to freeze

- Rerun of the pilot with every verifier on M4 (`--refaire`, 0.06 $): S6 40%; each verification alone A2 0 fixed / 1 broken,
  A7 3 / 2, A10 2 / 1; V_A2 substantive changes 6% (was 52% with M2); second attempts <= 1% per component; one provider per
  model on all calls. All rules fixed before the pilot are met (format failures < 5%, panel gap 2 points).
- Known limits carried into the study: (i) the A2 label for p is rare (3/50 substantive changes), so p_A2 will be estimated
  from few positives; (ii) 7/50 pilot questions are knowledge questions without case findings (empty sheet), which cannot
  receive a sheet corruption in study 1; (iii) verifiers occasionally conclude against their own rationale (e.g. case 1646).
- Procedures (EN/FR): sections 6-7 now use the MedXpertQA calibration/test files and MedQA as shift set.
- No code change.

## v1.8 — 20.11.2026, after the final MedXpertQA pilot with the v1.7 panel

- Pilot v1.7 (50 MedXpertQA questions): panel M1 28%, M2 26%, M3 26% (gap 2 points); M4 alone 46%; S6 40%; vote S3 34%,
  open debate S5 26%. Unanimous panel correct in 23.8% of the 21 unanimous cases. Raw effect of each verification alone:
  A2 1 fixed / 1 broken; A7 (verifier M4) 3 / 2; A10 (verifier M3) 4 / 6. In the earlier pilot, V_A10 run by Gemma had
  given 8 / 0. V_A2 run by M2 changed 52% of sheets substantively (29 negation changes), against 18% with the previous M2.
- Design rule applied (stated before looking at test data): every verifier is at least as strong as the agents it checks.
  V_A2 and V_A10 move to M4, like the arbiter A8 and V_A7. A5 stays on M2.
- `--refaire` option in `lancer.py` and `rejeu.py`: recompute saved cases; unchanged calls come from the cache.

## v1.7 — 19.11.2026 (night), panel chosen from the candidate test

- S0 alone on the same 50 MedXpertQA questions: DeepSeek V3.2 32%, Qwen3-235B-A22B-2507 28%, Llama-4-Maverick 26%,
  Gemma-4-31B 42% (previous run), GPT-4o-mini 16%, Llama-3.3-70B 16%, Qwen3-30B-A3B 10% (chance level = 10%).
- New assignment: M1 = Qwen3-235B-A22B-2507, M2 = Llama-4-Maverick, M3 = DeepSeek V3.2 (panel: gap 6 points, within the
  15-point rule), M4 = Gemma-4-31B (arbiter A8 and verifier V_A7: the strongest model judges the others). GPT-4o-mini and
  the two weakest models are removed. Roles per model are unchanged (`attribution_roles`). Four families: Qwen, Meta,
  DeepSeek, Google.
- Providers pinned: parasail (M1, M2), deepinfra (M3), kt (M4). DeepSeek V3.2 gave 28% then 32% on the same questions in two
  runs served by different providers, which shows why pinning matters.
- A1 prompt: no fact from an absence of mention ("no mention of pain" was still produced once); knowledge questions without
  case findings give an empty sheet. The 7 empty sheets of the MedXpertQA pilot were all such questions (11-44 words).
- Data: `medxpertqa_etalonnage.jsonl` (300) and `medxpertqa_test.jsonl` (500) generated with `preparer_medxpertqa.py --tout`;
  the four MedXpertQA files are pairwise disjoint. Hashes in `Critere_echec_preenregistre_v1.2_PROJET.md`.
- Draft criterion v1.2 (MedXpertQA as main benchmark, MedQA as shift set, new panel, strict reading of condition (b),
  secondary comparison with the best single model). Not in force until validated and dated.

## v1.6 — 19.11.2026 (night), after the MedXpertQA pilot

- Pilot on 50 MedXpertQA-R questions (10 options, chance = 10%): S0 accuracy M1 10%, M2 16%, M3 42%, M4 16%, M5 28%;
  S6 24%. The gap between panel models (32 points) exceeds the 15-point rule fixed before the pilot.
- New candidate entries in `config/modeles.json`: `M6` = `qwen/qwen3-235b-a22b-2507` (candidate for M1, same family,
  non-thinking instruct) and `M7` = `meta-llama/llama-4-maverick` (candidate for M2, same family). Prices: openrouter.ai, 19.11.2026.
- `analyse_pilote.py` lists every model run in S0 (S0-only runs with `--configs S0 --s0 ...` are supported).

## v1.5 — 19.11.2026 (evening), after the pilot diagnostic

**A1 (case sheet)**
- `max_tokens.A1` 1500 → 4000: 4 of 50 sheets were cut at 1500 tokens (`finish_reason = length`) in both attempts.
- Prompt: the realistic example ("A 67-year-old man", "denies chest pain") was replaced by neutral placeholders. The model
  had copied "denies chest pain" into sheets of cases that do not contain it (medqa-1025, medqa-1133).
- Prompt: precise definition of `negation` (pertinent negative only; a present finding phrased negatively, e.g.
  "does not respond to commands", is named positively with negation = false); single-number `valeur` (systolic for a blood
  pressure); texts without a patient (experiment, situation) are extracted as facts of type `autre`.
- An empty fact list is now accepted as a valid answer (reported, not retried): 2 pilot questions describe no patient.

**A2 rule-based check**
- `negation_incoherente` is now raised only for (i) negation = false with a strong denial pattern in the quote
  ("denies", "negative for", "no history of", …) or (ii) negation = true without any negation cue. The previous rule
  flagged every quote containing "not"/"no", including present findings ("does not swing his arms"), and V_A2 then
  wrongly turned them into negated facts.

**V_A2 (audit of the sheet)**
- Prompt: what counts as an error; flags are described as possibly false alarms; no cosmetic rewriting of quotes;
  additions only if clearly important.
- Code safeguards: a corrected or added fact is accepted only if its quote is a verbatim span of the case; a fact whose own
  quote is in the case cannot be deleted or replaced by an ungrounded fact (refused and counted).
- New field `substantielle` (deletion, negation change or value change). It replaces `modifiee` as the label used by
  `etalonner.py` to estimate p at A2 (`modifiee` was true in 78% of pilot cases, mostly because of quote edits and additions).

**V_A7 (textbook verification)**
- Prompt: the first candidate is the panel's provisional answer; keep it unless the evidence clearly favours the alternative.
- Code rule: only the two candidates are allowed (an answer outside them is replaced by the provisional answer and recorded
  in `hors_candidats`). Pilot: 5 correct answers broken, 0 fixed; one change went to an option outside the candidates.

**V_A10 (quote-grounded check)**
- The JSON fields are now in the order rationale → quotes → verdict. In the pilot, the verifier returned SWITCH while its
  rationale concluded "Option A is correct. I will KEEP" (medqa-498).

**Case text**
- `texte_cas()` removes the "Answer Choices: (A) …" block that MedXpertQA embeds in the question, so that agents do not
  extract the options as facts and V_A10 quotes cannot be grounded in the options. No effect on MedQA questions.

**Models and providers**
- One provider pinned per model (`provider` in `config/modeles.json`, `allow_fallbacks: false`): nebius (M1), parasail (M2),
  kt (M3), openai (M4) — the majority providers of the pilot. The slugs must be checked on openrouter.ai.
- New entry `M5` = `deepseek/deepseek-v3.2` (reasoning switched off through `extra`), candidate replacement for the arbiter M4,
  tested alone with `lancer.py --s0 M1,M2,M3,M4,M5`.

**Data**
- `preparer_medxpertqa.py` and `donnees/medxpertqa_pilote.jsonl` (50 questions, SHA-256
  `9e52c6c5b5c563947f268d96b3056b81653687628a6dac726417c0eb4231259c`), drawn from the same seeded order as the shift set and
  disjoint from it. Used only to measure the ceiling effect; the choice of the main benchmark is pending (criterion v1.2).

**Tools**
- `diagnostic_pilote.py`; `analyse_pilote.py` shows the cost source, the V_A2 operations and the candidate arbiter M5.
- Two new unit tests (negation rule, V_A2 safeguards): 12 tests.

## v1.1 – v1.4 — 19.11.2026
English documentation; resumable download of the A5 corpus; per-model provider option; cost source in the pilot report.

