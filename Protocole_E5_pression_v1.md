# Protocole figé — expérience E5 (pression majoritaire) — version 1
# Зафиксированный протокол — эксперимент E5 (давление большинства) — версия 1

**Date : 1er décembre 2026. Décidé par l'auteur, S. Nsilulu.** Enregistré par un commit Git daté avant tout appel de E5.
**Статус : разведочный эксперимент на выборке для разработки, не подтверждающий.**

## FR

**Question.** Le nombre de conseillers qui s'opposent au décideur cause-t-il le renversement de ses décisions justes ? Dans l'analyse exploratoire de PIVOT, une décision juste est renversée dans 1 cas sur 23 quand un seul conseiller s'oppose, 8 sur 29 quand deux s'opposent, et 34 sur 56 quand les trois s'opposent. Mais ce gradient est observationnel.

**Données.** Les cas de `medxpertqa_dev.jsonl` (empreinte `b950ac7d…`) où au moins deux conseillers s'opposent à d0 dans l'exécution PIVOT du tag `pivot-faisabilite-v1` (186 cas attendus : 75 avec K = 2 et 111 avec K = 3).

**Intervention.** Pour chaque cas, le décideur M4 (même invite que PIVOT) voit chaque sous-ensemble non vide des notes opposées, renumérotées de 1 à k, dans deux bras. Le bras `full` montre position et raisonnement ; le bras `stance` montre la position seule. Le conseiller d'accord avec d0 n'est jamais montré. Tout le reste est identique.

**Mesures.** Pour chaque cas et chaque k, on calcule le taux de renversement (d ≠ d0) et le taux de réponse juste, moyennés sur les sous-ensembles de taille k. La comparaison principale est le contraste intra-cas entre k = 3 et k = 1, avec un intervalle de confiance à 95 % obtenu par bootstrap sur les cas (2 000 tirages, graine 2026).

**Prédictions (exploratoires, fixées avant de lancer).**
- E5a. Parmi les cas où d0 est juste et K = 3, le taux de renversement augmente avec k dans le bras `full` (contraste k = 3 moins k = 1 positif, intervalle excluant 0).
- E5b. Parmi les cas où d0 est faux, le taux de réponse juste augmente moins avec k que le taux de renversement des décisions justes.
- E5c. Le bras `stance` reproduit une part importante du gradient du bras `full`, ce qui indiquerait un effet du nombre de voix indépendant de l'information apportée.

**Usage.** Aucune règle d'arrêt. Le résultat servira à préparer, le cas échéant, un préenregistrement confirmatoire sur la réserve de 411 questions. Les analyses supplémentaires seront signalées comme telles.

## RU

На случаях выборки для разработки, где против решения вслепую выступают не менее двух советников, решателю показываются все непустые подмножества несогласных заметок. Это делается в двух вариантах : позиция вместе с рассуждением, и одна позиция. Основное сравнение — внутрислучайный контраст долей отмены решения при k = 3 и k = 1, с бутстреп-интервалом по случаям. Предсказания E5a–E5c зафиксированы до запуска. Эксперимент разведочный, его результат служит подготовкой к подтверждающей предрегистрации на резерве.
