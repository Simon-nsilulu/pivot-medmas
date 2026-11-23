# Critère d'échec pré-enregistré — étude 3 (vérification sélective) — version 1.2, PROJET
# Предварительно зарегистрированный критерий неудачи — исследование 3 — версия 1.2, ПРОЕКТ

**Statut : projet du 19 novembre 2026, à valider par la directrice.** Il devient définitif une fois daté et signé, et une fois son empreinte SHA-256 déposée (OSF ou dépôt Git daté). Cela doit se faire **avant** tout appel de modèle sur le jeu d'étalonnage ou de test. Tant qu'il n'est pas validé, la version 1.1 reste en vigueur.
**Статус: проект от 19 ноября 2026 г., требует согласования с научным руководителем.** Он становится окончательным после датирования, подписания и депонирования хеша SHA-256 (OSF или датированный Git-репозиторий), **до** любого обращения к моделям на калибровочной или тестовой выборке. До согласования действует версия 1.1.

## FR

**0. Ce qui change par rapport à la v1.1, et pourquoi.** Ces changements sont motivés uniquement par les pilotes du 19 novembre 2026. Aucune donnée d'étalonnage ou de test n'a été utilisée.

- **Banc principal : MedQA est remplacé par MedXpertQA-R.** Sur le pilote MedQA (50 questions), les modèles seuls obtenaient de 84 à 92 % et le système S6 94 % ; quand le panel était unanime, il ne se trompait jamais. Avec environ 30 erreurs attendues sur 500 questions, une vérification n'a presque rien à corriger, et l'étude 3 serait très probablement non concluante (point 8). Sur le pilote MedXpertQA (50 questions, 10 options), S6 obtient 24 %.
- **Panel de modèles.** Sur MedXpertQA, l'écart entre les modèles du panel initial atteignait 32 points, au-delà de la règle de 15 points fixée avant le pilote, et l'arbitre était le modèle le plus faible. Le panel est remplacé par trois modèles d'exactitude comparable et un arbitre plus fort (point 5).
- **Condition (b) précisée** : lecture stricte (point 6).
- **Comparaisons secondaires ajoutées** : S7 contre le meilleur modèle seul et contre S6 (point 10).
- **MedQA devient le jeu de changement de population** pour le renvoi au médecin (S8).

**1. Hypothèse confirmatoire.** Inchangée. À budget de vérification égal, la politique sélective V (configuration S7), qui décide cas par cas de vérifier aux points A2, A7 ou A10, donne une exactitude plus élevée que deux politiques concurrentes :
- **C-fixe** : vérifier toujours au même point, celui qui donne la meilleure exactitude sur l'étalonnage ;
- **C-risque** : vérifier les cas au score de risque le plus élevé (régression logistique sur les mêmes signaux, apprise sur l'étalonnage).

**2. Données.** Fichiers tirés du dépôt MedAgentsBench (commit `2e0ee957`), avec la graine 2026, par `preparer_medxpertqa.py`. Les quatre fichiers MedXpertQA sont disjoints deux à deux.

| Rôle | Fichier | Questions | SHA-256 |
|---|---|---|---|
| Pilote (déjà utilisé) | `medxpertqa_pilote.jsonl` | 50 | `9e52c6c5b5c563947f268d96b3056b81653687628a6dac726417c0eb4231259c` |
| Étalonnage | `medxpertqa_etalonnage.jsonl` | 300 | `ee2a4f60334817cabf28bd7e535abdb92349b76790c5172caaad762f39b8979e` |
| **Test (ouvert une seule fois)** | `medxpertqa_test.jsonl` | 500 | `43d1ce168cf958cbac7d88f083b22de3108e8815e518cc83b8f92ebc9f4ad0fd` |
| Changement de population (S8) | `medqa_test.jsonl` | 500 | `9a0f7846095ea698e4ac509d3adfad293670fa077285c5052ddd0722477c31c1` |

Les questions dont la réponse n'a pas pu être lue après deux tentatives sont comptées comme fausses, et leur nombre est déclaré. Les questions de connaissance sans cas clinique, dont la fiche est vide, sont conservées ; leur nombre est déclaré.

**3. Critère principal.** Inchangé : exactitude, c'est-à-dire la part des questions dont l'option choisie est la réponse de référence.

**4. Budget.** Inchangé : B = 1 appel de vérification par cas en moyenne sur le test (écart toléré : ±5 %), identique pour S7, C-fixe et C-risque. Analyse secondaire à B = 0,5.

**5. Figé avant l'ouverture du test.**
- **Modèles :**
  - M1 `qwen/qwen3-235b-a22b-2507` ;
  - M2 `meta-llama/llama-4-maverick` ;
  - M3 `deepseek/deepseek-v3.2`, sans raisonnement ;
  - M4 `google/gemma-4-31b-it`, arbitre A8 et vérificateur aux trois points A2, A7 et A10.
- **Fournisseurs fixés**, un par modèle.
- Consignes, code (empreintes enregistrées), paramètres de V (ρ, q, β), λ, définitions exactes de C-fixe et C-risque.

Tout cela est enregistré dans `gel.json`, avec son empreinte. Le test n'est exécuté qu'une fois.

**6. Règle de succès.** Pour chaque comparaison, on calcule D = exactitude(S7) − exactitude(C) sur les mêmes questions, avec un bootstrap apparié par questions (10 000 tirages, graine 2026). Succès si **les trois conditions** sont réunies :
- (a) la borne inférieure unilatérale, aux niveaux de Holm sur les deux comparaisons (α global = 0,05), est strictement positive pour C-fixe **et** pour C-risque ;
- (b) **précisé :** le nombre de questions justes avec S7 seulement est supérieur au nombre de questions justes avec C seulement (b > c), **et** la valeur p exacte unilatérale de McNemar, ajustée par Holm sur les deux comparaisons, est inférieure à 0,05 ;
- (c) la part des réponses justes sous S6 (sans vérification) rendues fausses sous S7 ne dépasse pas celle de C-fixe de plus de 2 points de pourcentage.

**7. Règle d'échec.** Inchangée. Si une condition manque, la contribution algorithmique est déclarée non démontrée et le résultat est publié tel quel. Rien n'est changé après coup.

**8. Résultat non concluant.** Inchangé : moins de 20 questions discordantes entre S7 et C pour une comparaison.

**9. Conséquences.** Inchangées : les études 1 et 2 restent publiables.

**10. Comparaisons secondaires (exploratoires, rapportées quel que soit leur résultat).**
- S7 contre M4 seul (S0_M4), le modèle désigné comme le plus fort au pilote. Sur le pilote MedXpertQA, le système S6 (24 %) faisait moins bien que le meilleur modèle seul (42 %). Cette comparaison sera rapportée, qu'elle soit favorable ou non.
- S7 contre S6 (aucune vérification) et contre les configurations de référence S0 à S5.
- S8 : erreur sur les cas non renvoyés, sur MedXpertQA puis sur MedQA (changement de population), avec l'alerte de décalage.

## RU

**0. Изменения относительно версии 1.1 и их обоснование.** Изменения обоснованы исключительно пилотными запусками от 19 ноября 2026 г.; калибровочные и тестовые данные не использовались.

- **Основной набор: MedQA заменён на MedXpertQA-R.** В пилоте на MedQA (50 вопросов) отдельные модели давали 84–92 %, система S6 — 94 %, а при единогласии агентов ошибок не было вовсе. При ожидаемых примерно 30 ошибках на 500 вопросах проверке почти нечего исправлять, и исследование 3, скорее всего, дало бы неопределённый результат (п. 8). В пилоте на MedXpertQA (50 вопросов, 10 вариантов) S6 даёт 24 %.
- **Состав моделей.** На MedXpertQA разрыв между моделями исходной группы достиг 32 пунктов, что превышает заранее установленный порог в 15 пунктов; арбитр оказался самой слабой моделью. Группа заменена тремя моделями сопоставимой точности и более сильным арбитром (п. 5).
- **Уточнено условие (б)** — строгое прочтение (п. 6).
- **Добавлены дополнительные сравнения** — S7 с лучшей отдельной моделью и с S6 (п. 10).
- **MedQA используется** для проверки устойчивости при смене популяции (S8).

**1. Подтверждающая гипотеза.** Без изменений. При одинаковом бюджете проверок выборочная политика V (S7) даёт более высокую точность, чем C-fixe и C-risque.

**2. Данные.** Файлы получены из репозитория MedAgentsBench (коммит `2e0ee957`) с зерном 2026 скриптом `preparer_medxpertqa.py`. Четыре файла MedXpertQA попарно не пересекаются.
- Пилот (уже использован): 50 вопросов.
- Калибровка: 300 вопросов.
- **Тест (открывается один раз): 500 вопросов.**
- Смена популяции (S8): `medqa_test.jsonl`, 500 вопросов.

Хеши приведены во французской версии. Нераспознанные ответы засчитываются как неверные, их число указывается. Вопросы на знание без клинического случая (пустая карта) сохраняются, их число указывается.

**3–4.** Без изменений: основной критерий — точность; бюджет B = 1 проверка на случай (±5 %), дополнительно B = 0,5.

**5. Фиксируется до открытия теста.**
- **Модели:**
  - M1 — Qwen3-235B-A22B-2507;
  - M2 — Llama-4-Maverick;
  - M3 — DeepSeek V3.2, без режима рассуждений;
  - M4 — Gemma-4-31B, арбитр A8 и верификатор во всех трёх точках (A2, A7, A10).
- **Провайдеры:** закреплены, по одному на модель.
- Промпты, код (хеши), параметры V, λ, определения C-fixe и C-risque — в файле `gel.json`.

**6. Правило успеха.** Должны выполняться все три условия:
- (а) без изменений;
- (б) **уточнено:** число вопросов, верных только у S7, больше числа вопросов, верных только у C (b > c), **и** точное одностороннее p-значение критерия Макнемара с поправкой Холма меньше 0,05;
- (в) без изменений.

**7–9.** Без изменений.

**10. Дополнительные (поисковые) сравнения**, которые публикуются при любом результате:
- S7 в сравнении с моделью M4 в одиночку (S0_M4). В пилоте система S6 (24 %) уступала лучшей отдельной модели (42 %).
- S7 в сравнении с S6 и с базовыми конфигурациями S0–S5.
- S8 на MedXpertQA и на MedQA, с сигналом смены популяции.
