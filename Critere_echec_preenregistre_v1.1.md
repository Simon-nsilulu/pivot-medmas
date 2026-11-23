# Critère d'échec pré-enregistré — étude 3 (vérification sélective)
# Предварительно зарегистрированный критерий неудачи — исследование 3 (выборочная проверка)

Version 1.1 — 11 novembre 2026, 19 h. **Modification par rapport à la v1.0 (même jour, avant tout appel de modèle)** : le banc principal passe de MedCalc-Bench-Verified (réponses numériques) à MedQA (cas cliniques textuels, réponses textuelles) ; les sections 2 et 3 sont changées en conséquence. Le reste est inchangé. Toute modification ultérieure sera datée, motivée et signalée dans l'article.
Версия 1.1 — 11 ноября 2026 г., 19:00. **Изменение относительно версии 1.0 (в тот же день, до любого обращения к моделям):** основной набор данных заменён с MedCalc-Bench-Verified (числовые ответы) на MedQA (текстовые клинические случаи, текстовые варианты ответа); разделы 2 и 3 изменены соответственно, остальное без изменений. Любое последующее изменение будет датировано, обосновано и указано в статье.

## FR

**1. Hypothèse confirmatoire.** À budget de vérification égal, la politique sélective V (configuration S7), qui décide cas par cas de vérifier aux points A2, A7 ou A10, donne une exactitude plus élevée que deux politiques concurrentes :
- **C-fixe** : vérifier toujours au même point de contrôle, celui qui donne la meilleure exactitude sur le jeu d'étalonnage ;
- **C-risque** : vérifier les cas dont le score de risque (régression logistique sur les mêmes signaux, apprise sur l'étalonnage) est le plus élevé.

**2. Données.** Jeu de test MedQA (anglais, 4 options) : 500 questions, fichier `medqa_test.jsonl` (SHA-256 `9a0f7846095ea698e4ac509d3adfad293670fa077285c5052ddd0722477c31c1`). Les questions dont la réponse n'a pas pu être lue après deux tentatives sont comptées comme fausses, et leur nombre est déclaré.

**3. Critère principal.** Exactitude = part des questions dont l'option choisie est la réponse de référence.

**4. Budget.** B = 1 appel de vérification par cas en moyenne sur le jeu de test (écart toléré : ±5 %), identique pour S7, C-fixe et C-risque. Analyse secondaire à B = 0,5.

**5. Figé avant l'ouverture du test.** Identifiants des modèles M1 à M4 ; consignes ; paramètres de V (ρ, q, β estimés sur l'étalonnage) ; λ ; définition exacte de C-fixe et C-risque. Ces éléments sont enregistrés dans `gel.json`, avec son empreinte SHA-256. Le test n'est exécuté qu'une fois.

**6. Règle de succès.** Pour chaque comparaison, D = exactitude(S7) − exactitude(C) est calculée sur les mêmes questions, avec un bootstrap apparié par questions (10 000 tirages, graine 2026). La méthode est déclarée **réussie** si **les trois conditions** sont réunies :
- (a) la borne inférieure de l'intervalle unilatéral, après correction de Holm sur les deux comparaisons (α global = 0,05, unilatéral), est **strictement positive** pour C-fixe **et** pour C-risque ;
- (b) le test exact de McNemar va dans le même sens ;
- (c) la part des réponses justes rendues fausses par la vérification sous S7 ne dépasse pas celle de C-fixe de plus de 2 points de pourcentage.

**7. Règle d'échec.** Si une seule des conditions (a), (b) ou (c) n'est pas remplie, **la contribution algorithmique est déclarée non démontrée**. Ce résultat est publié tel quel, dans l'article et dans la thèse. On ne change pas après coup le budget, les concurrents, le critère ou le jeu de test pour obtenir un succès.

**8. Résultat non concluant.** Si, pour une comparaison, moins de 20 questions donnent des résultats différents entre S7 et C, cette comparaison est déclarée **non concluante** : l'échantillon ne permet pas de trancher. Ce n'est ni un succès ni un échec, et c'est déclaré comme tel.

**9. Conséquences.** En cas d'échec ou de résultat non concluant, les études 1 (propagation) et 2 (protocole) restent publiables. La thèse présente alors V comme une hypothèse testée et non confirmée.

## RU

**1. Подтверждающая гипотеза.** При одинаковом бюджете проверок выборочная политика V (конфигурация S7) даёт более высокую точность, чем две конкурирующие политики. Политика V решает отдельно для каждого случая, проводить ли проверку в точках A2, A7 или A10. Конкурирующие политики:
- **C-fixe** — проверка всегда в одной и той же точке контроля, лучшей на калибровочной выборке;
- **C-risque** — проверка случаев с наибольшей оценкой риска. Оценка риска — логистическая регрессия по тем же сигналам, обученная на калибровочной выборке.

**2. Данные.** Тестовая выборка MedQA (английский язык, 4 варианта ответа): 500 вопросов, файл `medqa_test.jsonl` (SHA-256 `9a0f7846095ea698e4ac509d3adfad293670fa077285c5052ddd0722477c31c1`). Вопросы, ответ на которые не удалось распознать после двух попыток, засчитываются как неверные; их число указывается.

**3. Основной критерий.** Точность — доля вопросов, в которых выбран эталонный вариант ответа.

**4. Бюджет.** B = 1 проверочный вызов на случай в среднем по тестовой выборке (допустимое отклонение ±5 %), одинаково для S7, C-fixe и C-risque. Дополнительный анализ — при B = 0,5.

**5. Фиксируется до открытия теста.** Идентификаторы моделей M1–M4; промпты; параметры V (ρ, q, β, оценённые на калибровочной выборке); λ; точные определения C-fixe и C-risque. Всё это записывается в файл `gel.json` с хешем SHA-256. Тест запускается один раз.

**6. Правило успеха.** Для каждого сравнения вычисляется D = точность(S7) − точность(C) на одних и тех же вопросах; используется парный бутстреп по вопросам (10 000 выборок, зерно 2026). Метод считается **успешным**, если выполнены **все три условия**:
- (а) нижняя граница одностороннего интервала после поправки Холма на два сравнения (общий уровень α = 0,05, односторонний) **строго положительна** и для C-fixe, и для C-risque;
- (б) точный критерий Макнемара указывает в ту же сторону;
- (в) доля верных ответов, испорченных проверкой в S7, превышает соответствующую долю для C-fixe не более чем на 2 процентных пункта.

**7. Правило неудачи.** Если не выполнено хотя бы одно из условий (а), (б) или (в), **алгоритмический вклад признаётся недоказанным**. Этот результат публикуется в статье и в диссертации в исходном виде. Бюджет, конкурирующие политики, критерий и тестовая выборка задним числом не меняются.

**8. Неопределённый результат.** Если для какого-либо сравнения менее 20 вопросов дают разные результаты у S7 и C, это сравнение признаётся **неопределённым**: объёма выборки недостаточно для вывода. Это не успех и не неудача, и так это и указывается.

**9. Последствия.** При неудаче или неопределённом результате исследования 1 (распространение) и 2 (протокол) остаются пригодными для публикации. В диссертации V представляется как проверенная, но не подтверждённая гипотеза.
