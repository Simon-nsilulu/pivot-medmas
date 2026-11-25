# Critère pré-enregistré — étude 3 — version 1.3 (définitive)
# Предварительно зарегистрированный критерий — исследование 3 — версия 1.3 (окончательная)

**Date : 25 novembre 2026. Décidé par l'auteur, S. Nsilulu.** Cette version remplace les versions 1.1 et 1.2. Elle est enregistrée par un commit Git daté avant tout appel de modèle sur le jeu de test MedXpertQA (`medxpertqa_test.jsonl`) et sur le jeu de changement de population (`medqa_test.jsonl`). L'empreinte du commit est reportée dans l'article.
**Дата: 25 ноября 2026 г. Решение принято автором (С. Нсилулу).** Версия заменяет версии 1.1 и 1.2 и фиксируется датированным коммитом Git до любого обращения к моделям на тестовой выборке MedXpertQA и на выборке смены популяции. Хеш коммита указывается в статье.

## FR

**0. Changements.**
- Points 1 à 10 : repris de la version 1.2 sans modification (banc principal MedXpertQA-R ; panel M1–M4 ; fournisseurs fixés ; condition (b) stricte ; comparaisons secondaires ; MedQA pour le changement de population ; paramètres figés dans `gel.json`, SHA-256 `6d7c513d4dc98f081aa98d59589c788575ded9a196e2c2165a8480f9941f10b1`).
- **Ajout du point 11 : hypothèse H2 (stabilité).** Elle est motivée par une analyse exploratoire sur le jeu d'étalonnage (25.11.2026, `stabilite.py`). Le jeu de test n'a pas été consulté. Sur l'étalonnage (274 cas avec fiche), les décisions instables sous permutation des faits de la fiche étaient justes dans 24,1 % des cas, contre 42,8 % pour les décisions stables. L'AUROC de l'instabilité valait 0,579 [0,523 ; 0,635], celle du désaccord des cliniciens 0,486. Ces valeurs ont servi à formuler H2 et à choisir le score. Elles ne constituent pas une preuve.

**1–10.** Identiques à la version 1.2 (texte intégral dans `Critere_echec_preenregistre_v1.2_PROJET.md`, désormais définitif sans modification).

**11. Hypothèse confirmatoire H2 — l'instabilité de la décision signale l'erreur.**

- **Population.** Questions du jeu de test MedXpertQA dont la fiche de cas n'est pas vide.
- **Décision évaluée.** La décision S6 d'origine : la branche sans vérification (`a2=0`), comme dans l'étude 1.
- **Sondes.** Deux permutations aléatoires de l'ordre des faits de la fiche (graines `rng("placebo", id)` et `rng("placebo2", id)`, code `rejeu.py` v1.11), avec relance de l'aval (clinicien A4–A6, A7, A8). Le contenu de la fiche n'est pas modifié.
- **Score.** u = 1 si au moins une des deux permutations change la décision finale, 0 sinon. Ce choix d'un score binaire plutôt qu'ordinal a été fait sur l'étalonnage.
- **Critère.** AUROC de u pour distinguer les décisions fausses des décisions justes (ex aequo comptés 1/2).
- **Règle de succès.** La borne inférieure de l'intervalle bootstrap (2,5e percentile, 10 000 tirages par questions, graine 2026) est strictement supérieure à 0,5. Cela correspond à un test unilatéral à α = 0,025. H2 forme une famille distincte de H1 : le seuil plus strict (0,025 au lieu de 0,05) compense le fait d'ajouter une hypothèse sans modifier la règle de H1.
- **Non concluant.** Moins de 30 décisions fausses, ou moins de 30 cas instables.
- **Échec.** Si la règle n'est pas satisfaite, H2 est déclarée non soutenue et le résultat est publié tel quel.
- **Implémentation figée.** `stabilite.py` (section 5), à l'empreinte du commit.

**12. Analyses secondaires de H2, rapportées quel que soit le résultat.**
- AUROC du score ordinal k (0, 1, 2) et d'une sonde unique (permutation 1 seule, coût divisé par deux).
- Différence AUROC(u) − AUROC(désaccord des cliniciens), avec IC bootstrap apparié.
- Abstention sur le même nombre de cas : précision des cas conservés quand on écarte les cas instables, comparée à celle obtenue quand on écarte autant de cas en désaccord (ordre aléatoire avec graine).
- Les mêmes mesures sur MedQA, à titre descriptif.
- Coût des sondes : nombre d'appels et dépense.

## RU

**0. Изменения.** Пункты 1–10 перенесены из версии 1.2 без изменений; параметры зафиксированы в `gel.json`. Добавлен пункт 11 — гипотеза H2 об устойчивости. Она сформулирована по результатам поискового анализа калибровочной выборки от 25.11.2026; тестовая выборка при этом не использовалась. На калибровке (274 случая с картой) решения, неустойчивые к перестановке фактов карты, были верны в 24,1 % случаев, устойчивые — в 42,8 %. AUROC неустойчивости составила 0,579 [0,523; 0,635], AUROC разногласия клиницистов — 0,486. Эти значения использованы для формулировки H2 и выбора показателя и доказательством не являются.

**11. Подтверждающая гипотеза H2: неустойчивость решения указывает на ошибку.**
- **Выборка:** вопросы тестовой выборки MedXpertQA с непустой картой случая.
- **Оцениваемое решение:** исходное решение S6.
- **Зонды:** две случайные перестановки порядка фактов карты (фиксированные зерна) с повторным выполнением последующих этапов.
- **Показатель:** u = 1, если хотя бы одна перестановка меняет итоговое решение.
- **Критерий:** AUROC показателя u для различения неверных и верных решений.
- **Правило успеха:** нижняя граница бутстреп-интервала (2,5-й процентиль, 10 000 выборок, зерно 2026) строго больше 0,5, что соответствует одностороннему критерию с α = 0,025.
- **Неопределённый результат:** менее 30 неверных решений или менее 30 неустойчивых случаев.
- **При невыполнении правила** гипотеза считается неподтверждённой, результат публикуется как есть.

**12. Дополнительные анализы**, публикуемые при любом результате:
- AUROC порядкового показателя и одного зонда;
- разность AUROC с разногласием клиницистов;
- воздержание от ответа на одинаковом числе случаев;
- те же меры на MedQA (описательно);
- стоимость зондов.
