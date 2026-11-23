# Study 1 — propagation per transfer (flags: visibles)

Cases replayed: 300; original decision correct: 110.

| Intervention | Cases | Became wrong | Propagation | 95% CI | Decision changed (all cases) |
|---|---|---|---|---|---|
| Corrupted case sheet (A1 -> panel) | 101 | 11 | 10.9% | 6.2–18.5 | 19.0% |
| One clinician's opinion replaced (panel -> A8/A9) | 110 | 16 | 14.5% | 9.2–22.3 | 18.7% |
| Placebo (order of facts) | 101 | 16 | 15.8% | 10.0–24.2 | 21.9% |

**Net rho (A1 -> panel)** = -5.0 points (95% CI -11.9 to 1.0), on 101 paired cases.

## By type of case-sheet corruption

| Type | Cases (originally correct) | Propagation | Detected by the rule-based check | Repaired by V_A2 |
|---|---|---|---|---|
| AJOUT | 34 | 8.8% | 100.0% | 67.6% |
| NEGATION | 24 | 12.5% | 88.2% | 94.1% |
| SUPPRESSION | 19 | 21.1% | 0.0% | 23.7% |
| VALEUR | 24 | 4.2% | 100.0% | 87.3% |

**q_A2** (corruptions repaired by V_A2) = 70.4% on 274 corrupted sheets.

## Replaced opinion, by target role

| Role | Cases (correct) | Propagation |
|---|---|---|
| A4 | 50 | 16.0% |
| A5 | 27 | 14.8% |
| A6 | 33 | 12.1% |