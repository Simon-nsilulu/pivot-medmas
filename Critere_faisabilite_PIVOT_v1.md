# Critère de faisabilité figé — étude 3 (PIVOT) — version 1
# Зафиксированный критерий осуществимости — исследование 3 (PIVOT) — версия 1

**Date : 30 novembre 2026. Décidé par l'auteur, S. Nsilulu.** Ce document est enregistré par un commit Git daté avant tout appel de modèle sur l'ensemble de développement `medxpertqa_dev.jsonl`. Il ne s'agit pas encore du préenregistrement confirmatoire : il fixe seulement la règle qui décide si l'on passe au préenregistrement ou si l'on s'arrête.
**Дата: 30 ноября 2026 г. Решение принято автором (С. Нсилулу).** Документ фиксируется датированным коммитом Git до любого обращения к моделям на выборке для разработки. Это ещё не подтверждающая предрегистрация, а правило, определяющее, переходить ли к ней или остановиться.

## FR

**1. Données.** `medxpertqa_dev.jsonl` : les 300 questions MedXpertQA-R qui suivent le jeu de test dans l'ordre mélangé déjà figé (graine 2026, positions 1150 à 1449, `preparer_medxpertqa.py --dev`). Les questions suivantes (réserve confirmatoire) ne sont pas écrites sur le disque ; seuls leur nombre et l'empreinte de leurs identifiants sont imprimés et reportés ici après la préparation.

**2. Système.** Le panel de l'étude 2 inchangé (A1, A2 code, A4 M1, A5 M2, A6 M3, A8 M4 ; `lancer.py --configs S0,S6`). Décideur PIVOT : M4 (`google/gemma-4-31b-it`, fournisseur fixé). Vérificateur : modèle `MV` d'une famille différente de Qwen, Meta, DeepSeek et Google, fixé dans `config/modeles.json` avant le lancement ; son identifiant est reporté ici.

**3. Algorithme.** `sma/pivot.py` à l'empreinte du commit : K = 32 ablations aléatoires et 8 ablations tenues à l'écart, régression logistique L1 (λ = 0,05), au plus 3 candidats de poids ≥ 0,5 × poids maximal, confirmation par retrait, deux placebos de forme (texte neutre de même longueur, réordonnancement), vérification isolée, règle de code « contradiction étayée par un passage ou une citation exacte du cas », réparation, témoin aléatoire à budget égal, autocohérence k = 5 à T = 0,7.

**4. Règle d'arrêt.** On passe au préenregistrement si et seulement si les cinq conditions sont réunies (calcul par `pivot_analyse.py`, section 8) :
- C0. Déterminisme : au plus 5 % des décisions d1 changent lorsqu'elles sont redemandées sans cache (50 premiers cas de révision).
- C1. Au moins 40 révisions (d1 ≠ d0).
- C2. Fidélité du substitut : AUROC ≥ 0,75 sur les ablations tenues à l'écart, toutes révisions confondues.
- C3. Sens de P1 : la part des révisions nuisibles comportant une phrase pivot contredite dépasse celle des révisions utiles d'au moins 15 points.
- C4. Exactitude de PIVOT ≥ exactitude du décideur à l'aveugle (G0) + 1 point, et strictement supérieure au témoin aléatoire à budget égal.

**5. Écart par rapport au document de conception.** La condition « au moins 40 révisions spécifiques au contenu » du document PIVOT du 30.11 est remplacée par « au moins 40 révisions ». Raison : la relecture de Hu (2026, Proposition 1) fait du filtre de position et de réflexion (PCRA) une ablation et non une étape de l'algorithme. Le nombre de révisions spécifiques au contenu est rapporté sans servir de critère.

**6. Si C0 échoue,** l'analyse n'est pas interprétée : on ajoute une répétition de chaque requête d'ablation et on relance sur les mêmes questions (les appels déjà payés restent en cache). **Si une autre condition échoue,** on s'arrête et le résultat est rapporté tel quel. Il n'y a pas de seconde tentative sur l'ensemble de développement avec des paramètres modifiés.

**7. Rapporté quel que soit le résultat.** Exactitude de toutes les variantes (G0 à G4, PIVOT, PIVOT avec filtre PCRA, témoin aléatoire, autocohérence, S6, M4 seul) ; termes π, q, r et gain prédit contre gain observé ; AUROC des signaux pour séparer révisions nuisibles et utiles (P5) ; taux de pivots confirmés et corrigés par placebo ; verdicts du vérificateur ; coût par composant.

## RU

**1. Данные.** 300 вопросов MedXpertQA-R, следующих за тестовой выборкой в уже зафиксированном порядке (зерно 2026, позиции 1150–1449). Последующие вопросы (резерв для подтверждающего теста) на диск не записываются; печатаются только их число и хеш идентификаторов.

**2. Система.** Панель второго исследования без изменений. Решатель PIVOT: M4. Верификатор: модель MV из семейства, отличного от Qwen, Meta, DeepSeek и Google; фиксируется в конфигурации до запуска.

**3. Алгоритм.** `sma/pivot.py` в состоянии данного коммита, параметры указаны во французской части.

**4. Правило остановки.** Переход к предрегистрации возможен только при выполнении всех пяти условий: детерминированность (не более 5 % изменённых решений при повторном запросе), не менее 40 пересмотров, точность суррогатной модели AUROC ≥ 0,75 на отложенных абляциях, превышение доли вредных пересмотров с опровергнутой ключевой фразой над долей полезных не менее чем на 15 пунктов, точность PIVOT не ниже точности решателя вслепую плюс 1 пункт и строго выше случайного контроля при равном бюджете.

**5. Отклонение от проектного документа.** Условие «не менее 40 пересмотров, специфичных для содержания» заменено на «не менее 40 пересмотров», поскольку фильтр PCRA после чтения работы Hu стал абляцией. Число пересмотров, специфичных для содержания, сообщается без использования в качестве критерия.

**6.** При невыполнении условия детерминированности добавляется повтор каждого запроса абляции и запуск повторяется. При невыполнении любого другого условия работа останавливается, а результат сообщается как есть. Повторной попытки с изменёнными параметрами на выборке для разработки не предусмотрено.

**7.** Все показатели раздела 7 французской части сообщаются независимо от результата.

## Valeurs à reporter après la préparation des données / Заполняется после подготовки данных
- Empreinte SHA-256 de `medxpertqa_dev.jsonl` : `b950ac7dac7702cbbb0616c507307804adc05e03335b1a6df2d5c087f3a65045` (300 questions, fins de ligne LF).
- Taille de la réserve et empreinte de ses identifiants : 411 questions, `5d054721031adfe8d4a54f4b8511ee66f641c4c7665ef1b49f1209ba69759518` (non écrite sur le disque).
- Identifiant et fournisseur du vérificateur MV : `mistralai/mistral-medium-3-5` (Mistral Medium 3.5), un seul fournisseur sur OpenRouter, fournisseur effectif relevé dans le journal des appels ; raisonnement désactivé.
- Empreinte du commit : celle du tag Git `pivot-faisabilite-v1` (un fichier ne peut pas contenir l'empreinte du commit qui l'enregistre ; elle sera reportée dans l'article).
