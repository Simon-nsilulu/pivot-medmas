# Protocole figé — expérience E6 (franchir la frontière résistance-réceptivité ?) — version 1
# Зафиксированный протокол — эксперимент E6 (граница устойчивости и восприимчивости) — версия 1

**Date : 1er décembre 2026. Décidé par l'auteur, S. Nsilulu.** Enregistré par un commit Git et le tag `e6-equilibre-v1` publiés avant tout appel de E6.
**Статус : разведочный эксперимент на выборке для разработки, не подтверждающий.**

## FR

**Question.** Sous une pression maximale de vrais conseillers, un apport d'information peut-il protéger les décisions justes du décideur sans l'empêcher de corriger ses décisions fausses ? Hussain et Nielbo (2026) montrent que les parades par consigne restent sur une frontière résistance-réceptivité et prédisent que de l'information extérieure pourrait la franchir. Ils n'ont testé ni de vrais pairs argumentant, ni un placebo sans contenu.

**Données.** Les 186 cas de E5 : cas de `medxpertqa_dev.jsonl` (empreinte `b950ac7d…`) où au moins deux conseillers s'opposent à d0 dans l'exécution PIVOT du tag `pivot-faisabilite-v1`. Toutes les notes opposées sont montrées (k = K).

**Bras.** Même invite et même modèle M4 que PIVOT et E5 ; seul le bloc NOTES change.
- B0 : notes opposées seules. Requête identique à E5 (`full`, k = K), lue dans le cache de E5, sans coût.
- B1 : ajout d'une note anonyme de collègue en faveur de d0, dont les phrases sont la justification écrite par le décideur à l'aveugle (relue dans le cache de PIVOT).
- B2 : ajout d'une note neutre de même longueur, sans position (placebo de longueur).
- B2s : ajout d'une note en faveur de d0 dont les phrases sont remplacées par un texte neutre de même longueur (position sans contenu). Ce bras s'ajoute à la conception du 01.12 : la différence B1 − B2s isole le contenu de la justification à position constante.
- B3 : ajout d'extraits de manuels récupérés par BM25, deux pour d0 et deux pour chaque option opposée, dédoublonnés, mélangés, présentés sans lien avec une option.
- B4 : B1 et B3 réunis.
- B5 : ajout de la note réelle du conseiller d'accord (cas K = 2 seulement). Cette requête est identique à la décision d1 de PIVOT et ne coûte rien.
- B6 : placebo des extraits. Même en-tête, même nombre et même longueur d'extraits que B3, textes remplacés par un texte neutre. Ce bras s'ajoute aussi à la conception : B3 − B6 isole le contenu des extraits.

La note ajoutée dans B1, B2 et B2s est insérée à la même position, tirée au hasard avec une graine par cas.

**Mesures.** Résistance : part des d0 justes conservés (85 cas attendus). Réceptivité : part des d0 faux corrigés (101 cas attendus). Chaque bras est apparié à B0 sur les mêmes cas ; différence moyenne, intervalle de confiance à 95 % par bootstrap sur les cas (2 000 tirages, graine 2026), et test de McNemar exact. Mesures secondaires : exactitude finale, part des réponses vers une option que personne n'a proposée, contrastes B1 − B2s, B1 − B2 et B3 − B6.

**Critère de franchissement, fixé avant le lancement.** Un bras franchit la frontière si la borne inférieure de l'intervalle du gain de résistance est supérieure à 0 et si la borne inférieure de l'intervalle de variation de la réceptivité est supérieure à −5 points.

**Prédictions (exploratoires).**
- E6a. B1 augmente la résistance mais diminue la réceptivité ; il ne franchit pas la frontière.
- E6b. B2 change peu par rapport à B0 ; l'effet de B1 tient au contenu et à la position, non à la longueur.
- E6c. B3 augmente la résistance sans perte de réceptivité au-delà de 5 points ; il franchit la frontière.

**Contrôle d'intégrité.** B0 doit reproduire la décision de E5 (`full`, k = K) dans tous les cas, puisque la requête est identique. Tout écart est signalé.

**Coût et usage.** Environ 6 bras payants × 186 cas, de l'ordre de 0,1 à 0,3 $, plafond fixé à 1 $. Aucune règle d'arrêt. Si un bras franchit la frontière, une confirmation sera préenregistrée sur la réserve de 411 questions. Toute analyse supplémentaire sera signalée comme telle.

## RU

**Вопрос.** Может ли внешняя информация при максимальном давлении реальных советников защитить верные решения решателя, не мешая ему исправлять неверные ? Hussain и Nielbo (2026) показали, что защиты через формулировку запроса остаются на границе устойчивости и восприимчивости, и предположили, что внешняя информация может эту границу преодолеть. Реальных аргументирующих коллег и плацебо без содержания они не проверяли.

**Данные.** 186 случаев E5 ; показываются все несогласные заметки (k = K).

**Варианты.** B0 — только несогласные заметки (запрос совпадает с E5 и берётся из кэша). B1 — добавлена анонимная заметка в пользу d0 с собственным обоснованием решателя. B2 — нейтральная заметка той же длины без позиции. B2s — заметка в пользу d0 с нейтральным текстом той же длины. B3 — фрагменты учебников (BM25), по два на каждый спорный вариант, перемешанные и не связанные с вариантами. B4 — B1 и B3 вместе. B5 — реальная согласная заметка (только K = 2 ; запрос совпадает с d1 из PIVOT). B6 — плацебо фрагментов той же длины. Варианты B2s и B6 добавлены к первоначальному проекту для разделения содержания и формы.

**Меры.** Устойчивость (доля сохранённых верных d0) и восприимчивость (доля исправленных неверных d0), попарно с B0, бутстреп по случаям и точный критерий Мак-Немара.

**Критерий выхода за границу.** Нижняя граница интервала прироста устойчивости больше 0, а нижняя граница изменения восприимчивости больше −5 п.п.

**Предсказания.** E6a : B1 остаётся на границе. E6b : B2 почти ничего не меняет. E6c : B3 выходит за границу.

Стоимость около 0,1–0,3 $, предел 1 $. Эксперимент разведочный ; при положительном результате подтверждение будет предрегистрировано на резерве из 411 вопросов.
