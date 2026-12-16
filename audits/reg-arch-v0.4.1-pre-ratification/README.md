# Annexes candidates de pré-ratification de REG-ARCH v0.4.1 (lots A, B et C)

**Statut : CANDIDATE, non normatif.** Ce répertoire rassemble les pièces candidates du dossier
de pré-ratification de REG-ARCH v0.4.1 (chantier CH-03) : machines de cycle de vie LC-01 à
LC-09, contrats des portes G-01 à G-14 et G-Écart, dossiers des décisions D-01 à D-09,
registre des contradictions, traçabilité, une ébauche de déclaration de raffinement, une
synthèse et un rapport de revue contradictoire, avec les tests qui les exercent. Il n'amende
pas la candidate figée (`specs/reg-arch/v0.4.1-candidate/`), ne ratifie rien et ne qualifie
aucune implémentation.

Mandat : directive PMO-REG-ARCH-DEC-2026-12-02 du 2 décembre 2026. Lot A : D-01, D-03, D-05,
note 5.1.1, contradictions. Lot B : D-02, D-04, contrats des portes, tests de modèle,
traçabilité. Lot C : D-06 à D-09, reprises et vérification. Statuts en vigueur :
`RATIFICATION_HOLD`, `NATIVE_REFINEMENT_HOLD`, `MERGE_HOLD`. Base : `main` à `ccfd817`,
transcription `REG-ARCH.md` de sha256 `2e65722c…f846`.

Périmètre de D-03 (arbitrage du propriétaire, 2 décembre 2026, 23:47 UTC,
`REG_ARCH_DEC03_SCOPE_CONFIRMED`) : D-03 désigne les règles du guichet (LC-06, G-14) et
relève du lot A. Les contrats de portes sont un travail distinct du lot B. Dans LC-06, seul
le dépôt (acte enregistré) passe : les décisions de complétude, d'examen et de recevabilité
restent à critères ABSENT, donc non passantes, et la clôture par G-14 reste inactive,
jusqu'à la décision D-03.

## Synthèse et revue

| Fichier | Rôle |
|---|---|
| `decisions-d01-d09.candidate.json` | Synthèse proposée pour la revue du propriétaire (conditions de sortie 1 et 2) : matrice D-01 à D-09 (proposition, fondement, propriétaire, statut, justification) ; liste L-01 à L-19 de 19 décisions proposées, 8 à ratifier, 7 à différer et 4 à exclure du périmètre ; six décisions préalables DP-01 à DP-06 ; 45 unités de la candidate ; conditions de sortie, rapport par lot, résultats liés à un SHA, risques et restrictions. Aucune disposition n'y est décidée, aucune ratification n'y est demandée. |
| `REVUE-CONTRADICTOIRE.md` | Revue contradictoire du dossier, par IA et non indépendante : constats corrigés RC-01 à RC-13, objections ouvertes OB-01 à OB-14, ce qu'une revue indépendante devrait examiner d'abord. |

## Lot A

| Fichier | Rôle |
|---|---|
| `d01-mandats.candidate.json` | Côté REG-ARCH de la matrice des mandats D-01 (0.1.11) : 31 lignes M-RA-01 à M-RA-31 dans l'en-tête commun convenu avec PTCode-01, questions Q-D01-01 à Q-D01-15. M-RA-31 couvre les responsables que REG-ARCH-022 propose (intégration, processus d'approbation, aval). Les réponses du propriétaire y sont citées mot pour mot : Q-D01-01 le 9 décembre 2026 (« Scinder en D-01a et D-01b ») ; le 10 décembre 2026, le périmètre et le titulaire de D-01b (le propriétaire), Q-D01-02 (« O-3 »), Q-D01-04 et les treize confirmations groupées de 01:19 UTC ; le 14 décembre 2026, D-01a (« Toi directement » : le propriétaire admet, réglage par défaut paramétrable par organisation) ; le 15 décembre 2026, le cumul de l'admission et de la validation des rattachements REG+ (« Non, je peux cumuler », rôles distincts). Le titulaire de Q-D01-12 reste ouvert. M-RA-03, M-RA-16 et M-RA-24 sont désignées en plus de M-RA-25 ; G-03 reste INACTIVE et aucun mandat n'est octroyé tant que la politique d'autorité versionnée n'est pas écrite. Côté traduction : v0.8, hors dépôt. |
| `d03-guichet.candidate.json` | Règles de guichet candidates GR-01 à GR-08 (D-03, 0.1.2) ; complétude (GR-03), instruction et admissibilité (GR-04) et délais (GR-08) ABSENT faute de source ; questions Q-D03-01 à Q-D03-07. |
| `d05-approbation.candidate.json` | Contrat d'approbation ambre candidat (D-05, 0.4.3) : champs, statuts DECLARED, AUTHENTICATED et VERIFIED_FOR_USE, étapes AV-01 à AV-19, points ouverts D05-Q01 à D05-Q18. Depuis la 0.4.0 : exigences de mandat (plafond, portée, expiration) et révocation par personne décidées par le propriétaire le 13 décembre 2026, résultat expérimental T-CO04 (TENIR-Gov `674c860`, FAIL) conservé, cinq périmètres de révocation proposés ; le modèle d'approbation n'est pas modifié. Depuis la 0.4.1 : réponses du 14 décembre 2026 à D05-Q15 (« Signaler sans refuser »), D05-Q16 (mandat, délégation et personne exigés ; le non consommé tombe) et D05-Q17 (lien parent obligatoire) ; l'écart entre ces réponses et le modèle y est déclaré. Depuis la 0.4.2 : réponses du 15 décembre 2026 (FLAG borné, consommé = effet engagé, suspension réversible seulement, T-CO04 FAIL non requalifié) ; le modèle lit le plafond, la chaîne de délégation et la suspension de la personne représentée, signale par un FLAG à condition explicite un plafond, une portée ou une expiration absents, et fait tomber le non consommé jusqu'à l'engagement (B28 à B34, M28 à M38). Depuis la 0.4.3 : réponses du 15 décembre 2026 à la contre-vérification R01 à R03, après une revue contradictoire d'IA hors Claude ; l'engagement refuse une approbation déjà consommée ou une autorisation non émise pour la tentative, exige la version approuvée de chaque mandat (mandats versionnés), et une suspension inscrit aussitôt l'invalidation, compte dès son instant d'effet, avec un historique conservé (D-07) ; quatre risques résiduels déclarés ; T-CO04 n'est pas assimilé à la suspension (B35 à B43, M39 à M45). Intègre deux revues d'IA du fil RV-002 (R-01 à R-16 sur `f6413f8`, N1 à N4 sur `8b7eb15`). |
| `approval_model.py` | Évaluateur du contrat d'approbation candidat. |
| `note-5.1.1.candidate.md` | Formulation finale proposée de la note 5.1.1 (DEC-10) et ses écarts motivés, à soumettre pour adoption distincte. |
| `contradictions.candidate.json` | Registre des contradictions C-01 à C-43 (0.1.5 ; C-01, C-02, C-04, C-07, C-08 et C-38 résolues par arbitrage du propriétaire ; C-43, collision du mot « admissible », proposée) et des exceptions des annexes X-01 à X-10, citations vérifiées dans leurs sources. |

## Lot B

| Fichier | Rôle |
|---|---|
| `lc-machines.candidate.json` | Neuf machines LC (0.1.4) : 54 états, 59 transitions, 28 transitions interdites, invariants, reprise, 15 points ouverts. Chaque état et chaque transition cite ses sources. |
| `gate-contracts.candidate.json` | Contrats des portes G-01 à G-14 et de G-Écart (0.1.5 ; G-03 désignée, toujours INACTIVE) : les neuf champs de REG-ARCH-007 et les six points de DEC-03, vérifications, catégories de refus, rattachement à l'hypothèse DEC-01. |
| `d04-mesure.candidate.json` | Gabarit de spécification d'une propriété mesurée (D-04) et une instance : la latence du §11 (D04-LAT-01), verdict INCOMPLETE. |
| `traceability.candidate.json` | 28 lignes (001 à 027 et 010bis) : clause → éléments des machines et des portes → tests de modèle, tests T-xx du §12, oracles A-xx, tests Capture Boundary. |
| `lc_model.py` | Interpréteur des machines et des contrats. La création d'Écart appelle l'oracle `g_ecart` de la candidate (`audits/reg-arch-v0.4.1/test_contract_oracles.py`), sans le modifier. |
| `test_annexes.py` | 162 tests de modèle, positifs et négatifs, des trois lots et de la synthèse. |
| `mutants.py` | Qualification des tests négatifs par 45 mutants connus (règle R-E du registre). |
| `report.py` | Rapport lié au SHA : statut PASS, FAIL, CANNOT_EVALUATE ou NOT_APPLICABLE par clause et par niveau. |

## Lot C

| Fichier | Rôle |
|---|---|
| `d06-matrice.candidate.json` | Matrice D-06 (0.1.1) : les sept cas de la directive (crash avant commit, crash après commit avant accusé, rejeu, collision, concurrence, journal durable absent, contournement du point de capture), lignes D06-01 à D06-07, chacun relié au contrat de la candidate et à cinq niveaux de preuve ; questions Q-D06-01 à Q-D06-03. Ne choisit aucun mécanisme. |
| `d07-conservation.candidate.json` | Politique candidate de conservation, d'accès, d'intégrité et de protection (D-07, 0.1.1) : principes P-01 à P-11, classes CL-01 à CL-10, tensions T-01 à T-05, questions Q-D07-01 à Q-D07-05. Durées, habilitations nominatives, lieux et effacement restent au propriétaire. |
| `d08-menace.candidate.json` | Modèle de menace candidat de la confiance cryptographique (D-08, 0.1.1) : cinq propriétés, menaces TM-01 à TM-14, hypothèses HC-SIG à HC-TEMOIN, principes PM-01 à PM-07, questions Q-D08-01 à Q-D08-06. Aucun mécanisme choisi. |
| `d09-validation.candidate.json` | Dossier candidat de validation réelle (D-09, 0.1.2) : éléments EL-1 à EL-6, préconditions PC-01 à PC-08, périmètres PV-01 à PV-04, questions Q-D09-01 à Q-D09-04. Aucun résultat produit ; validation native en HOLD. |
| `raffinement-lc04-tenir-gov-5.7.6.candidate.json` | Ébauche de déclaration de raffinement (026) de LC-04 vers le registre d'opérations de TENIR-Gov 5.7.6, lu au tag `v5.7.6` (`1881c90`) sans rien exécuter : 16 transitions, 36 appels, écarts RG-01 à RG-14, questions Q-RAF-01 à Q-RAF-04. Verdict 026 UNVERIFIABLE, résultat CANNOT_EVALUATE. Personne n'y revendique une garantie ; hors périmètre de ratification (L-17). |

## Lire les fichiers

- **REPRIS** : l'élément vient d'une source citée. **ADAPTÉ** : il s'en écarte, avec un
  motif. **AJOUTÉ** : proposition de ce répertoire, à examiner. [V] marque un fait vérifié
  dans sa source, [I] une inférence ou une proposition.
- Sources dans le dépôt : la candidate (RA), ses oracles (OR), le glossaire 1.0.0 (GL), le
  vocabulaire `AttemptState` (AS), la fixture de latence 0.1.3 (FX), la proposition de
  gouvernance des artefacts (AG), entre autres. Les tests vérifient chaque citation du dépôt à
  sa ligne.
- Sources hors dépôt (directives du propriétaire, fixture TENIR Workbench m4, document
  « Supporting Artifacts », banc Capture Boundary, dossiers RV-002 et RV-003, copies de
  TENIR-Gov 5.7.6) : citées par l'empreinte sha256 de la copie lue.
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
- Les revues d'IA citées (fil RV-002, revue contradictoire) ne sont ni des revues du
  propriétaire ni des revues indépendantes.

## Exécuter

Testé avec Python 3.13 et PyYAML 6.0.4 (PyYAML figure déjà dans `requirements.txt`). Depuis ce répertoire :

```
python -m unittest test_annexes      # 162 tests
python mutants.py                    # 45 mutants, code 1 si l'un survit
python report.py --out /tmp/reg-arch-annexes-report --require-clean
```

`report.py` écrit `report.json` et `REPORT.md` hors du dépôt, avec le commit, l'état de
l'arbre de travail, les versions et les empreintes des annexes et des fichiers lus. Sur un
arbre modifié, le rapport le dit : ses résultats ne sont alors liés à aucun SHA. Un fichier
ne peut pas citer le commit qui le contient : les résultats de la tête livrée figurent dans
le dossier hors dépôt et dans le corps de la PR.

Aucun workflow CI n'exécute ces tests, comme pour les contrôles de la candidate à `ccfd817`.

## Ce que les résultats établissent, et ce qu'ils n'établissent pas

Ils établissent, au SHA du rapport, que les annexes candidates sont cohérentes avec leurs
sources citées et se comportent comme leurs tests l'attendent : refus sans critère ou sans
autorité, tentative G-Écart pour un refus structurel et pour lui seul (l'oracle de la
candidate décide de la création), état cible inchangé après un refus, issue d'une
exécution engagée établie seulement par G-07, approbation D-05 refusée faute
d'authentification, de liaison à l'opération exacte ou de validité au point d'effet.
Les tests négatifs détectent les 45 mutants connus.

Ils n'établissent pas :

- la conformité d'une implémentation, TENIR-Gov ou autre : le niveau natif reste
  CANNOT_EVALUATE sans déclaration de raffinement revendiquée et acceptée (REG-ARCH-026) ;
- la justesse de la candidate ni des annexes, ni leur ratification ;
- le résultat des tests T-01 à T-13 du §12 (spécifiés, non implémentés) ni des tests
  Capture Boundary CB-T01 à CB-T04 (aucune campagne exécutée) ;
- la désignation d'une autorité (D-01) ni une valeur de seuil (D-04) ;
- l'absence d'autres défauts : les mutants ne couvrent que des défauts connus.

## Constats épinglés

Les tests `K` passent tant que le constat reste vrai. Ils échoueront le jour où la source
sera corrigée, pour que le constat soit revu plutôt qu'oublié.

| Test | Constat |
|---|---|
| K01 | L'énumération `refusal_category` de `trace-schema.json` n'a pas de valeur pour une liaison insuffisante (010bis b) : la trace d'Écart d'un tel refus ne valide pas le schéma. |
| K02 | La fixture de latence 0.1.3 utilise un état VERIFIED dans LC-01, nomme ses portes autrement que G-nn, et fait partir EV-006 de ADMITTED alors que EV-004 a été refusé. |
| K03 | Le libellé runtime s'écrit AWAITING dans le glossaire 1.0.0 et AWAITING_QUALIFICATION dans `lifecycle/attempt_state.py`. |

## Points ouverts

Chaque machine porte ses points ouverts (champ `open_points`) ; la synthèse les range sous la
décision qu'ils alimentent. Les principaux : la disposition HOLD n'a pas de valeur dans
l'enveloppe 012 (LC-04.Q01) ; l'engagement d'une exécution n'a pas de porte du catalogue
(LC-04.Q02) ; les transitions constatées échappent au triplet de 011 (LC-04.Q03) ; le reçu
G-11 n'a pas de cycle (LC-05.Q01) ; les Écarts du déploiement « shadow » n'ont pas de porte
de création (LC-08.Q01) ; lecture littérale de 010bis (b) face à la fixture du §11
(LC-02.Q02) ; LC-04 n'a pas de refus explicite depuis HOLDING (RG-10, Q-RAF-04).

## Ce que ce répertoire ne modifie pas

La candidate figée, le registre `specs/reg-arch/README.md`, les oracles et le schéma de
`audits/reg-arch-v0.4.1/`, `harness/`, `VECTORS.md`, le glossaire, les catalogues REG et
REG+, les RFC, la CI.
