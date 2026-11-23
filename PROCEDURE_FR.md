# sma-fiab — procédure pas à pas

*Système multi-agents de la thèse, banc textuel MedQA. Version 1.0 du 19 novembre 2026, avant le pilote.*

Ce code est l'instrument expérimental des études 1 à 3. Il a été testé uniquement **en mode simulé** : aucun appel réel n'a pu être fait depuis mon environnement, qui n'a pas accès à OpenRouter. Les chiffres obtenus en mode simulé sont fabriqués par le simulateur et n'ont aucune valeur scientifique. Le premier vrai résultat sera celui de votre pilote.

La documentation du code (commentaires, aides, messages, rapports) est en anglais ; les noms internes sont restés en français, avec un glossaire dans `README.md`. Les messages d'erreur sont donc en anglais, par exemple `OPENROUTER_API_KEY is not set`, `Call failed after 5 attempts` ou `STOPPED: Spent ... >= limit`.

## 1. Contenu de l'archive

| Fichier | Rôle |
|---|---|
| `config/modeles.json` | modèles M1 à M4 (identifiants et prix vérifiés le 19.11.2026), attribution des rôles, paramètres |
| `prompts/*.txt` | les 10 consignes, en anglais : A1, V_A2, A4, A5 (requête puis décision), A6, A8, V_A7, V_A10, débat |
| `sma/llm.py` | client OpenRouter : journal, cache, coût, limite de dépense, mode simulé |
| `sma/agents.py` | agents LLM et contrôle de la fiche par code (A2) |
| `sma/controle.py` | A7 (conflits), A9 (vote, classement, score de fiabilité), A10 (seuil de renvoi, alerte de décalage) |
| `sma/orchestre.py` | orchestrateur O : configurations S0 à S6 et **arbre de vérification** |
| `sma/politique.py` | politiques V, C-fixe et C-risque, évaluées sur l'arbre |
| `lancer.py` | exécute le système sur un fichier de questions (reprise automatique) |
| `rejeu.py` | étude 1 : interventions contrôlées (fiche, avis, placebo) et rejeu de l'aval |
| `analyse_pilote.py`, `etude1.py`, `etalonner.py`, `etude3.py` | rapports, gel des paramètres, critère d'échec |
| `donnees/` | les quatre fichiers du banc textuel ; empreintes SHA-256 vérifiées le 19.11, identiques à celles du 11.11 |
| `injecter.py`, `sources_a5.py`, `Critere_echec_preenregistre_v1.1.md` | repris de l'archive du 11.11 ; seuls les commentaires ont été traduits en anglais |
| `tests/` | 10 tests unitaires sans appel de modèle |

## 2. Ce que le système fait pour un cas

1. **A1** (M1) écrit la fiche de cas. Chaque fait porte une citation exacte du cas.
2. **A2-code** signale, sans LLM, les faits douteux :
   - citation absente du cas ;
   - négation incohérente avec la citation ;
   - valeur absente de la citation.

   Les alertes sont montrées aux agents.
3. **Panel**, sans échange entre les agents :
   - **A4** (M1) : clinicien direct ;
   - **A5** (M2) : écrit une requête, reçoit 3 extraits de manuels (BM25), puis répond ;
   - **A6** (M3) : contradicteur, qui écrit d'abord l'hypothèse concurrente.

   Les trois voient le cas et la fiche.
4. **A7** classe le désaccord : AUCUN, CONFIANCE (unanimes, mais une confiance inférieure à 60) ou RÉPONSE. En cas de désaccord sur la RÉPONSE, **A8** (M4) arbitre sur des arguments anonymes : un seul bloc par option, ni auteur ni nombre de voix.
5. **Décision S6** : la réponse unanime, sinon celle de l'arbitre.

**Les trois vérifications** (ce sont les « points de contrôle » de V) :

| Point | Vérificateur | Information nouvelle apportée | Effet |
|---|---|---|---|
| A2 | V_A2 (M2) | confrontation fait par fait avec le texte, guidée par les alertes du code | fiche corrigée, puis panel relancé |
| A7 | V_A7 (M4) | 6 extraits de manuels : 3 pour chacune des deux options candidates | remplace la décision |
| A10 | V_A10 (M3) | citations du cas contre la réponse proposée | bascule vers l'autre candidate **seulement si le code retrouve au moins une citation mot pour mot dans le cas** |

**L'arbre.** Pour chaque cas, `lancer.py --configs arbre` calcule les 8 chemins : vérifier ou non en A2, en A7 et en A10. Toute politique, à n'importe quel budget, s'évalue ensuite **sans nouvel appel**, sur exactement les mêmes réponses. Les comparaisons de l'étude 3 sont donc parfaitement appariées, et les ablations ne coûtent rien.

Le prix de ce choix : environ 18 appels par cas au lieu de 7. Il est compris dans l'estimation de la section 4.

## 3. Installation (une fois)

```
python -m venv venv
venv\Scripts\activate            (Windows)   |   source venv/bin/activate   (Linux/Mac)
pip install requests numpy scipy scikit-learn rank_bm25 pytest
python -m pytest -q tests        -> 10 passed
python lancer.py --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote --simule
python analyse_pilote.py --sortie sorties/pilote_simule
```

Le mode simulé écrit dans un dossier `..._simule`, jamais mélangé avec les vrais résultats.

**Corpus de A5** (environ 212 Mo, une seule fois) :

```
python sources_a5.py telecharger
python sources_a5.py chercher "betamethasone fetal lung type II pneumocytes surfactant" 3
```

La première recherche construit l'index BM25. Comptez quelques minutes et plusieurs Go de mémoire vive ; c'est à mesurer chez vous. Ensuite, l'index est relu depuis `corpus/bm25.pkl`.

**Clé OpenRouter.** Tapez-la seulement dans votre terminal, jamais dans le code, dans un fichier ou dans notre conversation :

```
PowerShell :  $env:OPENROUTER_API_KEY = "votre_cle"     $env:MAX_USD = "10"
Linux/Mac  :  export OPENROUTER_API_KEY="votre_cle"     export MAX_USD=10
```

Fixez aussi une limite de 10 $ sur la clé, dans votre compte OpenRouter. `MAX_USD` arrête le programme avant ce plafond. C'est une seconde sécurité, pas la seule.

## 4. Le pilote (50 questions)

**Étape 1 : essai sur 3 cas.**

```
python lancer.py --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote --limite 3 --workers 1
```

Ouvrez `sorties/pilote/journal_appels.jsonl` et vérifiez trois choses :
- les réponses brutes sont du JSON ;
- `modele_servi` correspond au modèle demandé ;
- le coût est renseigné, avec `cout_source` égal à `openrouter`.

**Étape 2 : le pilote complet.** Les 3 cas déjà faits ne sont pas refaits.

```
python lancer.py --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote
python rejeu.py  --donnees donnees/medqa_pilote.jsonl --sortie sorties/pilote --v_a2
python analyse_pilote.py --sortie sorties/pilote
```

**Étape 3 : lire `rapport_pilote.md`.** Les règles de décision sont fixées dès maintenant, pour ne pas les choisir en voyant les résultats :

| Contrôle | Règle |
|---|---|
| Secondes tentatives (section 2) | plus de 5 % pour un composant → retoucher sa consigne (format seulement), puis refaire le pilote |
| Écart d'exactitude entre M1, M2 et M3 (section 5) | plus de 15 points → remplacer le moins bon par un modèle d'une autre famille et refaire S0 pour ce modèle |
| Projection de coût (section 3) | plus de 10 $ → réduire d'abord les référentiels (`--k_s1 3`), pas les jeux d'étalonnage ni de test |
| Modèles servis (section 4) | un fournisseur instable → imposer le fournisseur dans `config/modeles.json` (`provider`) |
| Fiches vides ou presque | revoir la consigne A1 |

Ma propre estimation, faite avec les longueurs réelles des consignes et des longueurs de réponse supposées, est d'environ **4 $ au total** :

| Poste | Estimation |
|---|---|
| Pilote | 0,27 $ |
| Étalonnage et étude 1 | 1,06 $ |
| Test, avec tous les référentiels | 1,96 $ |
| Décalage | 0,66 $ |

Le pilote donnera le vrai chiffre.

**Ne tirez aucune conclusion scientifique du pilote.** Sur 50 questions, l'intervalle de confiance est d'environ ±14 points. Le pilote sert seulement à régler le système.

## 5. Après le pilote : geler

Une fois les consignes stables, faites un commit Git et une étiquette `v-pilote-ok`. À partir de là, plus aucune modification : ni des consignes, ni du code, ni de `config/modeles.json`. `etalonner.py` enregistre leurs empreintes, et `etude3.py` signale toute modification ultérieure.

## 6. Étalonnage et étude 1 (300 questions)

```
python lancer.py   --donnees donnees/medqa_etalonnage.jsonl --sortie sorties/etalonnage --configs arbre
python rejeu.py    --donnees donnees/medqa_etalonnage.jsonl --sortie sorties/etalonnage --v_a2
python etude1.py   --sortie sorties/etalonnage
python etalonner.py --sortie sorties/etalonnage
```

`etude1.md` contient les résultats de votre premier article expérimental :
- la propagation par transfert, avec ses intervalles de confiance ;
- le **ρ net** : la propagation moins le bruit mesuré par le placebo ;
- les résultats par type de corruption ;
- la part des corruptions détectées par le code ;
- la part réparée par V_A2.

`gel.json` et `gel.sha256` figent tout ce que le critère v1.1 demande de figer. Déposez l'empreinte sur OSF **avant** l'étape 7.

## 7. Test (une seule fois) et décalage

```
python lancer.py --donnees donnees/medqa_test.jsonl         --sortie sorties/test     --configs S0,S1,S2,S3,S5,arbre
python lancer.py --donnees donnees/medxpertqa_decalage.jsonl --sortie sorties/decalage --configs arbre
python etude3.py --gel sorties/etalonnage/gel.json --test sorties/test --decalage sorties/decalage
```

`etude3.md` contient :
- le verdict du critère : SUCCÈS, ÉCHEC ou NON CONCLUANT ;
- le budget B = 0,5 en analyse secondaire ;
- les ablations de V (sans ρ, sans q, sans β) ;
- les configurations de référence S0 à S6 ;
- S8, le renvoi au médecin, sur MedQA puis sur MedXpertQA.

Si une commande s'interrompt (réseau, limite de dépense), relancez-la : les cas terminés sont gardés, et les appels déjà payés sont relus depuis le cache. Les réponses brutes de l'API ne sont jamais modifiées.

## 8. Choix que j'ai faits et que vous devez valider avec Irina Leonidovna

1. **Ce que fait chaque vérification** (section 2). C'est le cœur de la méthode. Ces définitions sont les miennes et doivent être assumées par vous.
2. **L'arbre complet.** Il coûte environ deux fois plus d'appels, mais rend l'étude 3 exactement appariée et rend les ablations gratuites.
3. **Correction de la formule de gain.** Le document du 2 novembre écrivait `(1 − p)·β·q`. Comme β est défini ici directement comme P(juste → faux | vérification), le facteur q compterait l'effet deux fois. Le code utilise donc `gain = p·ρ·q − (1 − p)·β − λ·c`.
4. **ρ ne joue qu'au point A2.** En A7 et en A10, la vérification porte directement sur la décision, donc ρ = 1. La contribution candidate « utiliser la propagation mesurée pour décider » n'est donc testée qu'en A2, et l'ablation « V sans ρ » dira si elle sert à quelque chose. C'est une faiblesse possible de la contribution C2, à connaître dès maintenant.
5. **Étiquette approchée pour p en A2** : « V_A2 a trouvé quelque chose à corriger ». Ce n'est pas une vérité de terrain, car sans médecin les erreurs naturelles de la fiche ne sont pas connues.
6. **Lecture de la condition (b) du critère v1.1.** J'ai pris la lecture stricte : b > c et p exact de McNemar, ajusté par Holm, inférieur à 0,05. **Écrivez cette précision dans une version 1.2 datée du critère avant d'ouvrir le test.** Elle est déjà notée dans `gel.json`.
7. **Simplifications par rapport au plan du 11.11** :
   - A7 ne détecte pas encore les conflits « sur les faits » ;
   - l'arbitre ne peut pas demander la vérification d'un fait ;
   - A9 ne choisit pas la réponse : la règle S6 décide, et A9 fournit le score de fiabilité et le second candidat ;
   - S1 utilise 5 tirages.
8. **Les cliniciens voient le cas brut et la fiche.** Une fiche corrompue peut donc être compensée par la lecture du cas. C'est précisément ce que l'étude 1 mesure. `rejeu.py --drapeaux masques` mesure en plus la propagation quand les alertes du code sont désactivées.
9. **Placebo.** Remettre les faits dans un autre ordre change parfois la réponse d'un modèle, même à température 0. Le ρ net retire ce bruit : sans placebo, on surestimerait la propagation.

## 9. Резюме (по-русски)

Реализована мультиагентная система для текстового набора MedQA:
- шесть ролей на языковых моделях: Qwen3-30B, Llama-3.3-70B, Gemma-4-31B, GPT-4o-mini;
- программные модули контроля;
- оркестратор с журналом всех вызовов, кэшем и повторным прогоном переходов.

Для каждого случая строится полное «дерево проверок»: 8 вариантов проверки в точках A2, A7 и A10. Поэтому политика выборочной проверки V и конкурирующие политики C-fixe и C-risque сравниваются на одних и тех же ответах без дополнительных обращений к моделям.

Исследование 1 выполняется методом контролируемого вмешательства с последующим повторным прогоном. Вмешательства: искажение карты случая, замена мнения одного агента и плацебо-перестановка фактов. Плацебо позволяет вычесть шум.

Код проверен только в режиме имитации: 10 модульных тестов и полный прогон всех этапов. Научной ценности имитационные числа не имеют. Ожидаемая стоимость всей программы — около 4 долларов. Следующий шаг — пилот на 50 вопросах.

Руководителю на согласование выносятся:
- определения трёх проверок;
- исправление формулы выигрыша;
- строгое прочтение условия (б) критерия неудачи, которое нужно оформить как версию 1.2 до открытия теста;
- то, что ρ используется только в точке A2.
