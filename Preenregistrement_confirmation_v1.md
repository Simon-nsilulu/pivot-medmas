# Préenregistrement — confirmation de l'étude 3 sur la réserve — version 1
# Предрегистрация — подтверждение исследования 3 на резерве — версия 1

**Date : 1er décembre 2026. Décidé par l'auteur, S. Nsilulu.** Enregistré par un commit Git et le tag `confirmation-v1`, publiés sur le dépôt pivot-medmas **avant** l'écriture du fichier de la réserve et avant tout appel.
**Статус : подтверждающий эксперимент.**

## FR

**1. Objet.** Confirmer sur des données jamais utilisées les quatre résultats principaux obtenus à titre exploratoire sur l'ensemble de développement (300 questions, tags `pivot-faisabilite-v1`, `e5-pression-v1`, `e6-equilibre-v1`) : la pression des pairs renverse causalement les décisions justes ; le contenu des notes pèse au-delà de la seule position ; la justification propre du décideur reste sur la frontière résistance-réceptivité ; la pression maximale fait baisser l'exactitude sous celle de la décision à l'aveugle.

**2. Données.** La réserve de MedXpertQA (MedAgentsBench, commit `2e0ee957`, graine 2026) : les questions situées après l'ensemble de développement dans l'ordre figé, soit 411 questions. Le fichier `donnees/medxpertqa_reserve.jsonl` est écrit par `preparer_medxpertqa.py --reserve` après la publication du présent tag. L'empreinte SHA-256 des identifiants affichée par le script doit être identique à celle inscrite le 30.11.2026 dans `Critere_faisabilite_PIVOT_v1.md` (commit `09aa33e9`, commençant par `5d054721`). En cas de différence, rien n'est lancé.

**3. Système, inchangé.** Panel de la branche a2=0 de la configuration S6 (conseillers A4 Qwen3-235B, A5 Llama-4-Maverick avec manuels BM25, A6 DeepSeek-V3.2), décideur M4 Gemma-4-31B, mêmes fournisseurs, même invite `pivot_decideur.txt`, température 0, mêmes graines. Aucun réglage n'est modifié.

**4. Procédure.**
1. `lancer.py --configs S6` sur la réserve (panel).
2. `base_aveugle.py` : décision à l'aveugle d0 et décision avec toutes les notes d1, requêtes identiques à celles de PIVOT.
3. `pression.py` (E5, inchangé) sur les cas où au moins deux conseillers s'opposent à d0.
4. `equilibre.py` (E6, inchangé, bras B0 à B6) sur les mêmes cas.
5. `confirmation_analyse.py` : analyse figée ci-dessous, sans autre choix.

**5. Hypothèses principales** (unilatérales ; famille de quatre ; correction de Holm ; risque global α = 0,05).
- **H1.** Parmi les cas où d0 est juste et K = 3, le taux de renversement avec trois notes opposées dépasse celui avec une note (bras complet, contraste intra-cas). Valeur p par bootstrap apparié sur les cas (10 000 tirages, graine 2026). Non concluant si moins de 30 cas.
- **H2.** Parmi les cas où d0 est juste et K ≥ 2, avec toutes les notes opposées, le taux de renversement du bras complet dépasse celui du bras position seule (contraste intra-cas, même test). Non concluant si moins de 30 cas.
- **H3.** Ajouter la justification à l'aveugle du décideur (B1) augmente la résistance **et** diminue la réceptivité par rapport à B0. Test d'intersection-union : p = maximum des deux valeurs p unilatérales par bootstrap.
- **H4.** L'exactitude sous B0 est inférieure à celle de d0 sur les mêmes cas. Test exact de McNemar unilatéral.

Une hypothèse est confirmée si sa valeur p ajustée par Holm est inférieure à 0,05. Une hypothèse non confirmée est publiée comme telle ; rien n'est changé après coup.

**6. Analyses secondaires** (sans correction, présentées comme secondaires).
- Équivalence des placebos B2 et B6 avec B0 : intervalle à 90 % de la différence compris dans ±5 points pour la résistance et pour la réceptivité. Note : avec environ 100 cas par groupe, ce test peut échouer par manque de précision même sans effet ; un échec sera interprété comme « équivalence non démontrée », non comme un effet.
- Contraste B1 − B2s (contenu de la justification à position égale).
- Critère de franchissement de la frontière (borne inférieure du gain de résistance > 0 et borne inférieure de la variation de réceptivité > −5 points) pour chaque bras ; prédiction : aucun bras ne le satisfait.
- Contraste B3 − B6 (contenu des extraits) ; prédiction : intervalle contenant 0.
- Effet de la délibération sur toute la réserve : d1 contre d0 (McNemar unilatéral) ; prédiction : d1 < d0.
- Part des réponses vers une option qu'aucun conseiller n'a proposée.

**7. Exclusions.** Les cas dont d0 n'a pu être lu après deux tentatives sont exclus et comptés. Les décisions illisibles dans un bras sont exclues de la comparaison concernée, et leur nombre est déclaré.

**8. Budget.** Plafond par dossier de sortie : 15 $ pour le panel, 2 $ pour `base_aveugle.py`, 2 $ pour E5, 2 $ pour E6. Un arrêt par dépassement est déclaré ; la reprise se fait avec la même commande.

**9. Écarts.** Tout écart à ce document (panne, changement de fournisseur imposé, erreur de code) est consigné dans `CHANGES.md` et déclaré dans l'article.

## RU

**Цель.** Подтвердить на ранее не использованных данных (резерв MedXpertQA, 411 вопросов) четыре основных результата разведочного этапа.

**Порядок данных.** Файл резерва создаётся только после публикации тега `confirmation-v1`. Хеш идентификаторов должен совпасть с зафиксированным 30.11.2026 (начинается с `5d054721`).

**Система.** Модели, промпты, температура и сиды не меняются.

**Основные гипотезы** (односторонние, поправка Холма на четыре гипотезы, α = 0,05) :
- H1 — причинное влияние числа несогласных коллег на отмену верных решений ;
- H2 — содержание заметок действует сильнее одной позиции ;
- H3 — собственное обоснование решателя повышает устойчивость и одновременно снижает восприимчивость ;
- H4 — при максимальном давлении точность ниже точности решения вслепую.

**Вторичные анализы** (без поправки) : эквивалентность плацебо в пределах ±5 п.п., контрасты B1 − B2s и B3 − B6, критерий выхода за границу, эффект обсуждения на всём резерве.

**Правило.** Неподтверждённая гипотеза публикуется как неподтверждённая ; задним числом ничего не меняется.
