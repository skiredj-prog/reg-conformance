# Annexes candidates de pré-ratification de REG-ARCH v0.4.1 (lots A, B et C)

**Statut : CANDIDATE, non normatif.** Ce répertoire propose des machines de cycle de vie
LC-01 à LC-09, des contrats pour les portes G-01 à G-14 et G-Écart, une matrice de
traçabilité des clauses 001 à 027, un gabarit de propriété mesurée (lot B), un registre des
contradictions, une matrice des mandats D-01, des règles de guichet D-03, un contrat
d'approbation D-05 et une formulation de la note 5.1.1 (lot A), avec les tests qui les
exercent. Il n'amende pas la candidate figée (`specs/reg-arch/v0.4.1-candidate/`),
ne ratifie rien et ne qualifie aucune implémentation.

Mandat : directive PMO-REG-ARCH-DEC-2026-12-02 du 2 décembre 2026, lots A (DEC-01, DEC-03
au sens de l'arbitrage ci-dessous, DEC-05, DEC-10) et B (DEC-02 machines complètes, contrats
de portes, DEC-04 propriété mesurée). Statuts en vigueur :
`RATIFICATION_HOLD`, `NATIVE_REFINEMENT_HOLD`, `MERGE_HOLD`. Base : `main` à `ccfd817`,
transcription `REG-ARCH.md` de sha256 `2e65722c…f846`.

Périmètre de D-03 (arbitrage du propriétaire, 2 décembre 2026, 23:47 UTC,
`REG_ARCH_DEC03_SCOPE_CONFIRMED`) : D-03 désigne les règles du guichet (LC-06, G-14) et
relève du lot A. Les contrats de portes de ce répertoire sont un travail distinct du lot B.
Dans LC-06, seul le dépôt (acte enregistré) passe : les décisions de complétude, d'examen
et de recevabilité restent à critères ABSENT, donc non passantes, et la clôture par G-14
reste inactive, jusqu'à la décision D-03.

## Contenu

| Fichier | Rôle |
|---|---|
| `lc-machines.candidate.json` | Neuf machines LC (version 0.1.1) : 54 états, 59 transitions, 28 transitions interdites, invariants, reprise, points ouverts. Chaque état et chaque transition cite ses sources. |
| `gate-contracts.candidate.json` | Contrats des portes G-01 à G-14 et de G-Écart : les neuf champs de REG-ARCH-007 et les six points de DEC-03, vérifications, catégories de refus, rattachement à l'hypothèse DEC-01. |
| `traceability.candidate.json` | 28 lignes (001 à 027 et 010bis) : clause → éléments des machines et des portes → tests de modèle, tests T-xx du §12, oracles A-xx, tests Capture Boundary. |
| `d04-mesure.candidate.json` | Gabarit de spécification d'une propriété mesurée (D-04) et une instance : la tranche de latence du §11, verdict INCOMPLETE. |
| `contradictions.candidate.json` | Registre des contradictions (C-01 à C-41) et des exceptions des annexes (X-01 à X-10), citations vérifiées dans leurs sources. |
| `d01-mandats.candidate.json` | Matrice des mandats D-01, côté REG-ARCH : 30 lignes M-RA-nn dans l'en-tête commun convenu avec PTCode-01, questions au propriétaire. |
| `d03-guichet.candidate.json` | Règles de guichet candidates GR-01 à GR-08 (D-03) ; complétude, admissibilité et délais ABSENT faute de source. |
| `d05-approbation.candidate.json` | Contrat d'approbation ambre candidat (D-05) : champs, statuts DECLARED, AUTHENTICATED, VERIFIED_FOR_USE, étapes AV-01 à AV-08. |
| `note-5.1.1.candidate.md` | Formulation finale proposée de la note 5.1.1 (DEC-10) et ses écarts motivés. |
| `approval_model.py` | Évaluateur du contrat d'approbation candidat. |
| `lc_model.py` | Interpréteur des deux premiers fichiers. La création d'Écart appelle l'oracle `g_ecart` de la candidate (`audits/reg-arch-v0.4.1/test_contract_oracles.py`), sans le modifier. |
| `test_annexes.py` | 81 tests de modèle, positifs et négatifs. |
| `mutants.py` | Qualification des tests négatifs par 14 mutants connus (règle R-E du registre). |
| `report.py` | Rapport lié au SHA : statut PASS, FAIL, CANNOT_EVALUATE ou NOT_APPLICABLE par clause et par niveau. |

## Lire les fichiers

- **REPRIS** : l'élément vient d'une source citée. **ADAPTÉ** : il s'en écarte, avec un
  motif. **AJOUTÉ** : proposition de ce répertoire, à examiner.
- Sources : la candidate (RA), ses oracles (OR), le glossaire 1.0.0 (GL), le vocabulaire
  `AttemptState` (AS), la fixture de latence 0.1.3 (FX), la proposition de gouvernance des
  artefacts (AG), dans le dépôt ; la fixture TENIR Workbench m4 v0.1 (M4) et la machine
  d'exécution du document « Supporting Artifacts » (SA), hors dépôt, citées par sha256.
- Chaque transition nomme son décideur : une porte du catalogue, G-Écart, un mécanisme de la
  candidate, une règle REG extérieure, une observation, un acte enregistré, un mécanisme de
  service, ou un contrat local.
- Un critère ABSENT ou une condition non renseignée donne un refus, jamais une acceptation
  implicite (DEC-03). Un contrat local PROPOSED porte des critères tirés des clauses citées.
- Option B proposée pour D-02 : une transition sans porte du catalogue est un contrat local
  versionné ; son événement DECIDED cite l'identifiant de la transition et la version du
  fichier. L'option A (une porte du catalogue par transition) amenderait le catalogue.
- Les rôles sont ceux que propose la candidate (§4), pas des nominations (REG-ARCH-004).
  Les portes G-01 à G-14 sont INACTIVE tant qu'aucune autorité n'est désignée. G-Écart,
  dont l'acteur est défini par 025, est activable sous les conditions de 025 (principal,
  capacité, portée, liaison de confiance, version active et schéma vérifiables). Une
  désignation dans un test est une hypothèse de test.

## Exécuter

Testé avec Python 3.13 et PyYAML 6.0.3 (PyYAML figure déjà dans `requirements.txt`). Depuis ce répertoire :

```
python -m unittest test_annexes      # 81 tests
python mutants.py                    # 14 mutants, code 1 si l'un survit
python report.py --out /tmp/reg-arch-annexes-report --require-clean
```

`report.py` écrit `report.json` et `REPORT.md` hors du dépôt, avec le commit, l'état de
l'arbre de travail, les versions et les empreintes des annexes et des fichiers lus. Sur un
arbre modifié, le rapport le dit : ses résultats ne sont alors liés à aucun SHA.

Aucun workflow CI n'exécute ces tests, comme pour les contrôles de la candidate à `ccfd817`.

## Ce que les résultats établissent, et ce qu'ils n'établissent pas

Ils établissent, au SHA du rapport, que les annexes candidates sont cohérentes avec leurs
sources citées et se comportent comme leurs tests l'attendent : refus sans critère ou sans
autorité, tentative G-Écart pour un refus structurel et pour lui seul (l'oracle de la
candidate décide de la création), état cible inchangé après un refus, issue d'une
exécution engagée établie seulement par G-07.
Les tests négatifs détectent les 14 mutants connus.

Ils n'établissent pas :

- la conformité d'une implémentation, TENIR-Gov ou autre : le niveau natif reste
  CANNOT_EVALUATE sans déclaration de raffinement (REG-ARCH-026) ;
- la justesse de la candidate elle-même, ni sa ratification ;
- le résultat des tests T-01 à T-13 du §12 (spécifiés, non implémentés) ni des tests
  Capture Boundary CB-T01 à CB-T04 (aucune campagne exécutée) ;
- la désignation d'une autorité (D-01) ni une valeur de seuil (D-04).

## Constats épinglés

Les tests `K` passent tant que le constat reste vrai. Ils échoueront le jour où la source
sera corrigée, pour que le constat soit revu plutôt qu'oublié.

| Test | Constat |
|---|---|
| K01 | L'énumération `refusal_category` de `trace-schema.json` n'a pas de valeur pour une liaison insuffisante (010bis b) : la trace d'Écart d'un tel refus ne valide pas le schéma. |
| K02 | La fixture de latence 0.1.3 utilise un état VERIFIED dans LC-01, nomme ses portes autrement que G-nn, et fait partir EV-006 de ADMITTED alors que EV-004 a été refusé. |
| K03 | Le libellé runtime s'écrit AWAITING dans le glossaire 1.0.0 et AWAITING_QUALIFICATION dans `lifecycle/attempt_state.py`. |

## Points ouverts

Chaque machine porte ses points ouverts (champ `open_points`) et la décision qu'ils
alimentent. Les principaux : la disposition HOLD n'a pas de valeur dans l'enveloppe 012
(LC-04.Q01) ; l'engagement d'une exécution n'a pas de porte du catalogue (LC-04.Q02) ; les
transitions constatées échappent au triplet de 011 (LC-04.Q03) ; le reçu G-11 n'a pas de
cycle (LC-05.Q01) ; les Écarts du déploiement « shadow » n'ont pas de porte de création
(LC-08.Q01) ; lecture littérale de 010bis (b) face à la fixture du §11 (LC-02.Q02).

## Ce que ce répertoire ne modifie pas

La candidate figée, le registre `specs/reg-arch/README.md`, les oracles et le schéma de
`audits/reg-arch-v0.4.1/`, `harness/`, `VECTORS.md`, le glossaire, le catalogue REG/REG+,
la CI.
