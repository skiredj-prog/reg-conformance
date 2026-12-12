# Changelog

## Non publié — REG Evidence Lab, phase 1 (brouillon)

Décidée par l'auteur le 29 novembre 2026, périmètre `reg-conformance` seul ; « REG Evidence Lab » est un nom de travail. Aucune modification normative : aucun RFC, vecteur, statut d'index, attendu ni résultat ne change. Ce lot ne modifie ni le harnais (`harness/`), ni le runner, ni le noyau de référence, ni `VECTORS.md` ou `vectors/` : une même commande donne le même rapport avec ou sans lui, à `e44c7d5` comme sur `main` après la fusion de #93 (`ccfd817`). TENIR-Gov n'est pas touché. Rien ici n'est une certification. Ce lot ne touche ni `README.md` ni les formulaires d'issue : ils viendront avec la publication du laboratoire, que l'auteur maintient en HOLD (décision du 12 décembre 2026).

### Added

- `evidence-lab/` : un chemin hypothèse, expérience, preuve, publication, contestation, fait de ce que la suite a déjà. Format d'affirmation bornée par ses preuves (`schema/evidence-bounded-claim-v1.schema.json`, `certifying` et `normative` toujours faux). Première affirmation, **EBC-0001**, un résultat négatif : sur le noyau de référence embarqué à `e44c7d5` (tag `v0.7.1`), le vecteur C1 passe et le contrôle de propriété PX-CT-R3-001 échoue (un jeton de trois espaces est admis). Lu avec une hypothèse auxiliaire, H-A (un jeton fait seulement d'espaces est un credential malformé), choix du port qu'aucun texte normatif n'énonce, ce résultat réfute l'hypothèse testée et montre que C1 seul ne suffit pas à établir la propriété de la famille EGP-01 ; ce n'est pas une violation démontrée de EGP-01 : le contrôle s'arrête à la décision d'admission, la requête admise n'est jamais engagée et aucun effet n'est observé. Ses fichiers bruts sont dans `cases/EBC-0001/` : prédictions gelées avant le run, runs sous Python 3.12.3 et 3.13.18, rejeu sur `v0.7.0`, appels directs au noyau. Reproduction indépendante : non établie.
- `tools/check_claims.py` : vérifie chaque affirmation contre ses preuves, en dix règles (schéma ; intégrité du paquet et du dossier du cas ; liaison à la révision ; résultats ; résultats négatifs complets ; empreintes et lignes de code citées ; prédiction gelée avant le run ; base des énoncés et rejeu reproduit ; indépendance jamais inférée ; formulations que `CLAIMS.md` interdit, contestations retenues).
- `tools/replay_claim.py` : rejeu mécanique d'une affirmation à la révision qu'elle nomme (worktree détaché, arbre vérifié, vérification de l'instrument de cette révision, commande exacte, outil de paquet de cette même révision), qui conclut REPRODUCED, NOT_REPRODUCED ou REFUSED. L'indépendance y est consignée telle que déclarée, jamais inférée.
- `tools/evidence_status.py` : les deux verdicts d'un run, jugés sur le rapport et non sur le seul code de sortie (un plantage sort aussi en 1) : l'expérience (`COMPLETED`, `UNQUALIFIED`, `FAILED`) et le résultat scientifique (`FAIL_OBSERVED`, `INCONCLUSIVE_OBSERVED`, `NO_FAIL_OBSERVED`, `NO_RESULT`). Aucun statut ne dit qu'une propriété est satisfaite.
- Workflow `REG Evidence Lab - Claims` (`evidence-lab.yml`) : vérification et rejeu de chaque affirmation enregistrée ; un rejeu par la CI de ce dépôt n'est pas une reproduction indépendante. Les deux formulaires d'issue (proposer une affirmation ; reproduire ou contester une affirmation enregistrée) ne sont pas dans ce lot : leur texte reste à `cdcb781`, la révision de la pull request #92 sur laquelle la phase a été revue.
- Tests : `tests/test_evidence_status.py` (désormais dans la vérification de l'instrument du workflow `REG Conformance - Run`), `tests/test_evidence_claims.py`, `tests/test_ci_gates.py` (câblage des deux gardes du workflow, exécuté par la garde de conformance et non par la vérification de l'instrument : un changement des gardes est un changement à admettre ou à refuser, non une expérience échouée).

### Changed

- Workflow `REG Conformance - Run` (`conformance-run.yml`) :
  - il passe `--checks` (18 contrôles de propriété depuis #93) ; il tourne sur chaque pull request, sans filtre de chemins, et sur chaque push de la branche du harnais ;
  - la vérification de l'instrument est consignée (`instrument.log`) et conditionne le run. Elle porte sur le harnais, la correspondance du port, les lectures « résultat d'abord » et le classement de l'expérience, sur des doublures de test, et non plus sur les résultats propres du noyau de référence : les trois tests que nomme `BASELINE` en sont retirés, `test_reference_kernel_on_the_property_checks` (`tests/test_harness.py`) et, depuis la fusion de #93, `test_the_reference_port_passes_every_reading_without_reading_effects` et `test_the_bundle_verdict_carries_the_outcome_readings` (`tests/test_outcomes.py`), afin qu'un résultat qui change soit publié comme résultat au lieu d'arrêter le run. Un test de `tests/test_evidence_status.py` y garde ce que le dernier de ces tests vérifie de l'enregistrement des lectures dans le rapport et dans `verdict.json`, quels que soient leurs résultats. Le test du câblage des gardes, nouveau (`tests/test_ci_gates.py`), n'y entre pas ;
  - le paquet est construit et publié quoi que donne le run, avec `experiment.json` (un `fail_on` autre que `experiment`, `vectors` ou `all`, qu'un `workflow_call` peut passer, n'en construit aucun) ;
  - **deux gardes, deux décisions sur le même run.** La garde de recherche (dernière étape du job `run`) ne rougit plus par défaut (`fail_on: experiment`) sur un FAIL ou un INCONCLUSIVE de vecteur REG, mais seulement quand l'expérience n'est pas COMPLETED (FAILED ou UNQUALIFIED) ; `fail_on: vectors` rétablit la règle d'avant, `fail_on: all` l'étend aux sondes et aux contrôles. La garde de conformance (job `conformance-gate`, vérification `conformance gate (reference)`), quel que soit `fail_on`, rougit quand l'expérience n'est pas COMPLETED ou n'a pas laissé de paquet, sur un FAIL ou un INCONCLUSIVE de vecteur REG (la règle d'avant), quand les résultats connus du noyau de référence changent (les tests de `BASELINE`, devenus sa base : contrôles de propriété par identifiant, nombre de lignes de l'index observées en PASS et en FAIL, lettre et lecture des huit lignes qui ont une lecture « résultat d'abord », et leur enregistrement dans le rapport et dans `verdict.json`) et quand `tests/test_ci_gates.py` trouve le câblage des deux gardes changé (déclencheurs, vérification de l'instrument, commandes, conditions et environnement des étapes qui décident ; ce test protège d'une erreur, non d'un changement qui réécrit ensemble le workflow et ce test, ni d'un pytest que son environnement désactive) ;
  - limites de la garde de conformance : elle ne bloque une fusion que si le propriétaire du dépôt en fait une vérification requise de `main`, avec des branches à jour avant fusion, réglage qu'aucun fichier ne porte (une file de fusion demanderait en plus le déclencheur `merge_group`) ; elle juge une pull request sur son commit de tête, non sur sa fusion avec `main`, avec ses propres vecteurs, noyau et outils ; hors des huit lignes qui ont une lecture « résultat d'abord », elle ne vérifie aucun vecteur par identifiant, et son décompte ne retient que les lignes de l'index observées en PASS et en FAIL : un vecteur qui passe entre IMPLEMENTATION_GAP, ADAPTER_REQUIRED et NOT_APPLICABLE le garde, comme deux autres vecteurs qui échangent un PASS et une lacune (COH-V11, dans le workflow `coherence`, compare chaque vecteur au résultat que publie `vectors/*.yaml`, et ne protège une fusion que si le job `check` de ce workflow est lui aussi une vérification requise) ; elle ne juge aucune sonde d'effet, ni le niveau ou le libellé de preuve, ni le statut de conformité que déclare le paquet ; elle lit le paquet le plus récent de ce nom dans le run. Une garde de conformance verte n'est pas un niveau de conformance ;
  - pour un appelant `workflow_call`, l'appel est rouge dès qu'un des deux jobs l'est : sur un FAIL ou un INCONCLUSIVE de vecteur REG quel que soit `fail_on`, comme avant la phase 1 (le job appelant ne peut pas porter `continue-on-error`), et `fail_on` ne règle plus que le job `run`. L'appel exécute la définition de sa référence `uses:` sur le code de `harness_ref` : les deux doivent nommer le même commit. Un appel doit désormais viser une révision qui contient `tools/evidence_status.py`, `tests/test_outcomes.py`, `tests/test_evidence_status.py` et `tests/test_ci_gates.py`.
- `tools/make_evidence_bundle.py` : options `--instrument-log`, `--instrument-exit-code`, `--harness-exit-code`, `--expect-sets` et `--fail-on` ; un rapport absent ou illisible n'est plus fatal, le paquet garde alors ce que le run a laissé. `verdict.json` ne change pas (même schéma, mêmes octets pour un même rapport) ; il n'est pas écrit quand l'expérience échoue.
- `RESULTS.md` : fichiers du paquet, run de `v0.7.1` avec les contrôles de propriété conservé dans le registre, commande de rejeu ; l'échec de PX-CT-R3-001 y est cité avec sa condition (H-A) et sa limite (pas une violation démontrée). Après la fusion de #93, `RESULTS.md` compte 18 contrôles de propriété (17 à `v0.7.1`), comme le rapport, et sa commande de vérification de l'instrument passe aussi `tests/test_outcomes.py`.
- `tools/replay_claim.py` : chaque processus Python enfant tourne en mode UTF-8 et sa sortie est lue en UTF-8 (`PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`, consignés dans `replay.json`). Sous Windows avant Python 3.15, un tube prend la page de code ANSI et le harnais de la révision de l'affirmation s'arrêtait à sa première coche : le rejeu concluait REFUSED (REPORT_MISSING), constaté le 29 novembre sur un portable Windows 11 avec Python 3.12.10. Le worktree de la révision de l'affirmation est extrait tel qu'il est stocké, sans conversion de fins de ligne (`core.autocrlf=false`) : cette révision précède `.gitattributes`, et sous Windows le rapport du rejeu liait sinon le harnais à des empreintes de RFC-3, de RFC-4 et de son arbre source qui ne sont pas celles du dépôt (le rejeu reproduisait quand même). Sans conversion, le rapport lie les empreintes de RFC du dépôt, sous Linux comme sous Windows ; sous Windows, celle de l'arbre source diffère encore de celle du paquet consigné, pour une autre raison (« Constaté, non corrigé », ci-dessous). Un test de non-régression pour chacun.
- `.gitattributes` : fins de ligne LF à l'extraction sur toutes les plateformes ; `evidence-lab/`, `audits/` et `manuscript/evidence/` jamais convertis. Avec `core.autocrlf=true`, réglage par défaut de Git pour Windows, chaque contrôle d'empreinte échouait (0 sur 36 et 0 sur 26, `check_claims.py` en échec) alors que le rejeu reproduisait. Cela vaut pour un clone neuf : un clone fait avant ce fichier avec `core.autocrlf=true` garde les fichiers déjà convertis, même après `git pull`, et `git status` peut n'en montrer aucun ; un clone neuf, ou `git rm -r -q --cached .` puis `git reset -q --hard`, les réextrait.
- Documentation du rejeu (`evidence-lab/README.md`, `RESULTS.md`) : clone complet, environnement virtuel, Python 3.10 ou plus récent (3.9 échoue à la vérification de l'instrument), bloc PowerShell, `--out`, ce que contient le dossier du rejeu, lecture de la ligne `replay` plutôt que du seul code de sortie, code de sortie du harnais (il suit les seuls vecteurs REG : 2 pour EBC-0001), empreintes d'un rejeu qui diffèrent toujours de celles du paquet consigné.
- `CLAIMS.md`, section « What must not be said » (brouillon, pas en vigueur) : ne pas dire qu'une famille est violée, ni qu'un sujet viole une propriété ou un RFC, sur un seul contrôle en échec. Formulaire de proposition d'affirmation : champ « Auxiliary hypotheses » (le formulaire n'est pas dans ce lot : il reste à `cdcb781`, voir ci-dessus).
- Après la revue de la pull request #92 (points transmis par l'auteur, porteur du projet, le 29 novembre à 21:43Z) : en réponse, des assistants IA travaillant pour l'auteur ont reformulé les énoncés S1, S2 et S3 d'EBC-0001, le réfutateur de S6 et l'attendu du contre-exemple, et complété de quatre points la liste de ce qui n'est pas établi, sans qu'aucun statut ne change, après deux relectures adversariales faites elles aussi par des assistants IA travaillant pour lui ; c'est consigné dans `recorded.review`. Aucune de ces revues n'est indépendante, et aucun résultat, run ni rejeu ne change. La décision de comportement que `audits/evidence-lab-phase-1/IMPACT.md` §2 laissait ouverte a reçu deux réponses : `fail_on: experiment` par défaut, choisi par l'auteur le 29 novembre (20:43Z) ; la garde de conformance ci-dessus, qui répond à son point « protection explicite contre les régressions normatives, distincte du verdict expérimental », écrite par ces assistants et soumise à sa décision de fusion. `IMPACT.md`, mesuré sur `c9f50c3`, reste tel que mesuré ; `audits/evidence-lab-phase-1-addendum-1/ADDENDUM-1.md` mesure ce lot sur `d1e83cf`, après cette revue et la fusion de #93.
- Après la relecture automatique de Codex sur la pull request #92 (2 décembre 2026, sur `b2eafd4` : quatre remarques de niveau P2 ; une relecture par l'IA d'un autre éditeur, ni indépendante ni celle de l'auteur), sur la décision de l'auteur du même jour (« corriger d'abord ») :
  - `tools/evidence_status.py` : l'expérience est FAILED (`REPORT_INCONSISTENT`) quand les résultats détaillés des vecteurs ne correspondent pas au résumé du rapport (décompte par statut, et nombre de résultats quand le rapport donne la taille du jeu de vecteurs), et (`SET_MISSING`) quand un jeu demandé ne liste aucun résultat. Un rapport dont le résumé comptait un FAIL que la liste détaillée omettait donnait une expérience COMPLETED, et la garde de conformance, qui lit la liste, restait verte. Le harnais compte le résumé sur la liste même qu'il écrit : seul un rapport écrit ou modifié par autre chose y menait. Sur les treize rapports réels du dépôt et un run neuf, le classement reste identique.
  - `tools/make_evidence_bundle.py` : `--out` doit être un dossier vide ou nouveau ; sinon aucun paquet n'est construit (code 2) et le dossier reste tel quel. Réutilisé, il gardait les fichiers d'un run antérieur (rapport, `verdict.json`, journaux), que `SHA256SUMS` et le zip listaient à côté de l'`experiment.json` du nouveau run.
  - `tools/replay_claim.py` : l'outil de paquet de la révision de l'affirmation reçoit, quand il les prend, le journal et le code de sortie de la vérification de l'instrument, le code de sortie du harnais et les jeux demandés, et le rejeu est REFUSED si ce paquet consigne l'expérience autrement que lui. À une révision dont l'outil de paquet consigne l'expérience, le rejeu concluait REPRODUCED sur un paquet qui la disait UNQUALIFIED, instrument non vérifié. L'outil de paquet de `e44c7d5` (EBC-0001) ne prend aucune de ces options et reste appelé comme avant.
  - `tools/check_claims.py` : les sources historiques lues par git le sont en UTF-8, quelle que soit la locale. Sous Windows avec une page de code japonaise ou chinoise, la vérification d'EBC-0001 s'arrêtait sur une `UnicodeDecodeError` : `runner.py` à `e44c7d5` ne se décode ni en cp932 ni en GBK.
  - Pour chacune, des tests de non-régression négatifs (`tests/test_evidence_status.py`, `tests/test_evidence_claims.py`), qui échouent avec les outils de `b2eafd4` et passent avec les outils corrigés ; un test de plus garde à lui seul la règle du code de sortie, déjà en place, que le test qui modifie le résumé ne distingue plus de la nouvelle. Aucun résultat, run, rejeu ni paquet consigné ne change.
- Après la relecture suivante de Codex, sur `c29cbae` (2 décembre 2026 : une remarque de niveau P2, sur un défaut présent depuis `b2eafd4` ; même réserve), corrigée de la même façon avant toute fusion :
  - `tools/evidence_status.py` : l'expérience est FAILED (`REPORT_INCOMPLETE`) quand le rapport n'a pas un champ que lisent le classement ou `verdict.json` (`make_evidence_bundle.build_verdict`), désormais aussi `evidence_level` et `vector_sets`, ou qu'il le donne sous une autre forme que celle où ces outils le lisent : un bloc qui n'est pas un dictionnaire, des résultats de sondes ou de contrôles qui ne sont pas une liste, un résultat sans `vector_id` ou sans `status` en chaîne de caractères, un niveau de preuve autre que 1, 2 ou 3. Le classement acceptait un tel rapport, puis l'outil de paquet s'arrêtait sur une exception en écrivant `verdict.json` (une `KeyError` sans `evidence_level`), sans `experiment.json` ni `SHA256SUMS` : le workflow aurait publié un paquet inachevé, et ses deux gardes auraient été rouges sur l'absence d'`experiment.json`, sans que le paquet dise pourquoi. Le harnais écrit tous ces champs sous la forme attendue : seul un rapport écrit ou modifié par autre chose y menait. Le niveau 3 reste refusé exprès par l'outil de paquet : un run de port ne peut pas le porter.
  - `tools/make_evidence_bundle.py` : la ligne qu'il affiche, une fois le paquet complet, lit la vue par propriété et le résumé avec des valeurs par défaut.
  - Tests négatifs (`tests/test_evidence_status.py`) : le cas de la remarque, de bout en bout ; chaque endroit d'un rapport réel changé d'une seule façon (supprimé, ou remplacé par `None`, `""`, `0`, `1`, `[]`, `{}` ou `"x"`), où soit l'expérience échoue, soit le classement et `verdict.json` lisent le rapport ; la ligne affichée. Ils échouent avec les outils de `c29cbae` et passent avec les outils corrigés. Le classement des treize rapports réels du dépôt cités plus haut, de ses deux résultats de v0.2.4 et du run neuf reste le même ; pour ces deux résultats, déjà FAILED (`REPORT_INCOMPLETE`) parce qu'ils n'ont ni `exit_code` ni `conformance_status`, le texte nomme aussi `vector_sets`. Aucun résultat, run, rejeu ni paquet consigné ne change.

### Constaté, non corrigé

- La vérification de l'instrument de la révision de l'affirmation (`tests/test_harness.py` à `e44c7d5`) affirme elle-même les résultats que l'affirmation énonce : un rejeu où ils changeraient serait refusé à cette vérification, et non conclu NOT_REPRODUCED (EBC-0001, limite de S1). Non corrigé ici : cette révision est gelée avec l'affirmation ; le workflow de conformance, lui, ne fait plus porter sa vérification de l'instrument sur ces résultats.
- La note de lacune que le noyau de référence déclare pour CT-R3-001 (« Credential format validation limited to null/empty check ») ne correspond pas à son code pour une valeur nulle : `None` est admis par l'interface en processus (EBC-0001, énoncé S5). Non corrigée ici : le noyau est le sujet de l'affirmation, et le modifier changerait le résultat qu'elle cite.
- L'empreinte de l'arbre source que porte le rapport (`harness.source_tree_sha256`) dépend de la plateforme, même à octets identiques : le runner hache les fichiers de son worktree dans l'ordre où `sorted()` range leurs chemins, et sous Windows, `pathlib` compare les chemins sans tenir compte de la casse. Constaté le 30 novembre à `295c91d`, sur un portable Windows 11 avec Python 3.12.10, par un assistant IA travaillant pour l'auteur : chaque rejeu d'EBC-0001 y liait le harnais à `c311b1fa…`, là où le paquet consigné, fait sous Linux, le lie à `a7a3354b…`, et un test de ce lot qui comparait les deux (`test_the_replay_checks_out_the_claims_revision_as_stored_whatever_core_autocrlf_says`) y échouait (46 tests passés sur 47). La simulation de Windows sous Linux d'`audits/evidence-lab-phase-1-addendum-1/ADDENDUM-1.md` (§3) ne pouvait pas voir cette dépendance : elle range les chemins dans l'ordre POSIX. Non corrigé ici : ce lot ne modifie pas le runner, et un rejeu d'EBC-0001 exécute de toute façon celui de `e44c7d5`, gelé avec l'affirmation. Ni le rejeu ni `tools/check_claims.py` ne comparent cette empreinte : le rejeu vérifie la révision et son arbre git, `check_claims.py` la révision que nomme le rapport du paquet, et ces identifiants sont les mêmes sur toutes les plateformes. Le test la compare désormais à l'empreinte des fichiers de la révision tels que git les stocke, rangés dans l'ordre de la plateforme, et un nouveau test vérifie les deux ordres (`tests/test_evidence_claims.py`) : l'ordre POSIX redonne l'empreinte du paquet consigné, l'ordre de Windows une empreinte qui commence par `c311b1fa`. Seuls ces huit caractères ont été relevés sur le portable ; le reste de la valeur que fixe le test est calculé sous Linux, depuis les objets de la révision. `evidence-lab/README.md` signale cette dépendance.

## Non publié

Lot de l'étape 1 de l'option C (couche de propriétés), sous le GO de l'auteur du 24 novembre 2026 (22:22 UTC) : il structure la suite de tests sans modifier la norme. Sa publication est une décision explicite et distincte de l'auteur, accompagnée de la mesure « aucun verdict TENIR-Gov modifié ». Aucune RFC, aucun vecteur, aucun statut ni aucun attendu ne change ; la suite reste v0.4.0 (61 vecteurs). Le statut de chaque ligne, le résumé des vecteurs, `conformance_status` et le code de sortie sont calculés exactement comme avant, et aucun résultat déjà publié n'est réinterprété. Les familles EGP restent candidates. La revue de ce lot est la revue humaine du porteur, faite par l'auteur conformément à sa décision du 24 novembre 2026 : elle n'est pas indépendante. Une revue externe est requise avant toute admission normative ultérieure (portes G-02 et G-03 de REG-ARCH v0.4.1, candidate).

### Added

- **Fiches de propriété** (`docs/properties/EGP-01.md` à `EGP-14.md`, et leur index) : obligation, ancrage, hypothèses déclarées, vecteur discriminant, points d'observation, résultats permis et interdits, règle de verdict, mécanismes de référence non exigés, ce que la propriété n'établit pas, lignes rattachées (primaires ; secondaires, comptées nulle part), double fautif, couverture sur cette suite. Candidates, non ratifiées.
- **Colonne `property` dans `VECTORS.md`** : la famille primaire de chaque ligne, tenue égale à `harness/properties.yaml` par un test.
- **Lectures « résultat d'abord »** (`harness/outcomes.py`) des huit lignes C1, C2, C3, C5, CT-R4-002, CT-R4-003, CT-R4-005 et CT-R4-006, sur le modèle de CT-R4-004a et de RN-001 §4. **Double verdict** : la lettre (le scénario du vecteur tel qu'écrit) garde le statut de la ligne ; la lecture du résultat est comptée dans la vue par propriété, la lettre affichée à côté, et le rapport garde les deux (`outcome_readings`). Règle : contrôle positif d'abord ; tout refus compte, franc ou `HARD_VETO`, et un `HOLD` ne conclut pas, sauf si la ligne l'admet ; l'effet est lu dans le journal indépendant du port quand il en offre un, sinon le résultat dit qu'il ne l'a pas lu ; le code de motif est rapporté, jamais exigé ; la classe d'état n'est exigée que là où la ligne la nomme (C3, CT-R4-005). Point ajouté : une exception que le port ne traduit pas laisse l'état non vérifié, `INCONCLUSIVE` et jamais `FAIL` (RFC-1 §1, invariant 5). Les écarts de chaque lecture à la lettre de sa ligne sont déclarés ligne par ligne (`DEPARTS`) et repris dans chaque rapport. Les lectures tournent après les vecteurs, les sondes et les contrôles : aucun de leurs résultats ne suit un appel qu'elles font.
- **Premier vecteur discriminant de concurrence (EGP-04)** : contrôle de propriété `PX-CT-R1-007`, sur la ligne RESERVED `CT-R1-007`. Quatre essais ; dans chacun, 8 fils envoient ensemble 25 admissions chacun, puis la trace de preuve doit encore se vérifier. Contrôle positif à chaque essai. Un `PASS` est une preuve bornée par ce plan. Nouvelle capacité de port `concurrent`, à ne déclarer que si le port ne garde aucun état que deux appels partagent. Comme tout contrôle de propriété, il n'entre dans aucun résumé de vecteurs.
- **Bloc de périmètre par propriété** (`scope` dans la vue par propriété) : ce qui est compté, par nature ; ce qui ne l'est pas, et pourquoi ; les lignes RESERVED et les lignes remplacées (`superseded_by`). Une ligne de console sous chaque famille, et une dernière ligne qui compare les deux verdicts des huit lignes.
- `tests/test_outcomes.py` : matrice des lectures et de la lettre sur huit doubles (quatre corrects de styles différents, trois fautifs, un qui refuse tout), port de référence, règle d'exception, vue par propriété, `verdict.json` /3, égalité de la colonne `property` et des fiches avec `properties.yaml`.

### Changed

- **Dix rattachements de familles**, acceptés par l'auteur le 24 novembre 2026 (15:34 UTC), dans `harness/properties.yaml` et la colonne `property`. Aucun compte de vecteurs ne change ; seule la vue par propriété les lit.
  - `CT-R4-016` : EGP-03 → EGP-12. Fusionné dans CT-R4-004b, il prend sa famille.
  - `CT-R1-002` et `CT-R1-006` : PROFILE-WIRE → WITHDRAWN ; `CT-R3-005` : PROFILE-DELEGATION → WITHDRAWN. Aucune propriété de gouvernance ; les trois restent dans l'index avec leur statut. Nouveau groupe `WITHDRAWN`, hors du noyau candidat.
  - `CT-R3-002`, `VEC-6-04` et `REG-STATE-020` : EGP-03 → EGP-11 (borne de révocation, RFC-3 §4.2).
  - `CT-R3-008` : EGP-03 → EGP-11. Ligne à requalifier ou à retirer : aucune clause de la RFC-3 gelée ne parle de rotation.
  - `VEC-6-01` : EGP-08 → PROFILE-WIRE (mécanisme de la liaison HTTP).
  - `HX-EFFECT-002` : EGP-12 → EGP-05. Le second franchissement sur la même autorisation est le vecteur discriminant d'EGP-05, lu sur l'effet.
- Identifiants EGP-01 à EGP-14 confirmés par l'auteur le 24 novembre 2026 ; les familles restent candidates (`harness/properties.yaml`).
- **C3 et REG-STATE-021 séparés** (décision de l'auteur du 24 novembre 2026, 15:38 UTC) : C3 est la révocation entre le verdict et le commit (EGP-03), comme l'écrit déjà `vectors/core.yaml` ; REG-STATE-021, la révocation pendant le commit ou l'exécution supervisée d'un travail autorisé avant elle (EGP-11, toujours DECLARED, sans contrôle), réécrite en résultat au lieu de `HARD_VETO`. RFC-3 §4.2 nomme `HARD_VETO` et son texte gelé ne change pas : la ligne lit le résultat sur le modèle de RN-001 §4, qui couvre C3 et CT-R4-005, et le dit. Descriptions de `VECTORS.md` seulement ; aucun résultat enregistré ne bouge. La description de C3 dans `runner.py` (« before/during commit ») n'est pas modifiée, pour que le texte des rapports ne change pas : elle reste à aligner.
- **Port de référence** : un second commit d'une autorisation consommée (`ALREADY_COMMITTED` dans le noyau) se traduit par le code de rejeu normalisé du harnais (`R_REPLAY`) ; RFC-4 §5.2 place la « reuse of a consumed nonce or grant » sous un seul code, REPLAY_DETECTED (CT-R4-003). Seule la lecture du résultat de CT-R4-003 présente une autorisation consommée une seconde fois ; les lettres de C5 et de CT-R4-003 rejouent le nonce à l'évaluation.
- **Port de référence : `concurrent` non déclaré.** Le manifeste du noyau s'allonge sans verrou, et sa trace a cassé dans 2 runs sur 500 de `PX-CT-R1-007` sous Python 3.12, dans aucun sur 1 000 sous Python 3.13 (24 novembre 2026) : un run de référence ne se répéterait pas. Le port TENIR-Gov de ce dépôt ne le déclare pas non plus.
- **Vue par propriété** : pour les huit lignes, elle compte la lecture du résultat au lieu de la lettre, affichée à côté (`double_verdict`), et porte un bloc `scope` par famille.
- **`verdict.json` passe au schéma `reg-evidence-verdict/3`** : il ajoute `outcome_readings` (lignes, règle, écarts, champs d'observation). Tous les champs de /1 et de /2 sont inchangés.
- `harness/properties.yaml` : `basis` cite RFC-0 §3, où les trois dimensions (Standing, Structure, Commit) sont définies, au lieu de §4.
- `harness/README.md` : lectures du résultat, appels simultanés, bloc de périmètre, groupe `WITHDRAWN`.
- Workflow `REG Conformance - Run` (`conformance-run.yml`) : la vérification de l'instrument passe aussi `tests/test_outcomes.py`.

## v0.7.1 — 2026-11-24

Version de correctif, décidée par l'auteur le 24 novembre 2026 (19:01 UTC) : les errata ratifiés du manuscrit v7.2, le glossaire partagé en vigueur et les textes de la suite alignés sur eux. Aucun vecteur, statut, attendu ni résultat ne change : la suite reste v0.4.0 (61 vecteurs), et les RFC gelées et la révision RFC-4 v0.3 sont inchangées. Ce que cette version ne contient pas : aucune version de REG-ARCH n'est ratifiée (la v0.4.1 est une candidate, que son registre dit non citable comme norme) ; ni le port TenirGov du candidat TENIR-Gov 5.7.7, non publié, ni le renommage I8 → BUD dans `tenir_governance`, prévu en 5.8.0 ; ni les 17 contrôles de propriété, qui demandent un run séparé. La seule version de TENIR-Gov épinglée en CI reste 5.7.0 (`47ef67e`). Aucune capacité n'est démontrée ; aucun résultat publié ne porte sur un produit.

### Added

- **Errata de la v7.2** (`manuscript/ERRATA-v7.2.md`, déposés en brouillon par #79, ratifiés par l'auteur le 23 novembre 2026 et fusionnés par #86) : notes de lecture ERR-7.2-01 à ERR-7.2-06. Le manuscrit, sa fiche Zenodo et le tag `7.2` ne changent pas.
- **Glossaire partagé v1.0.0** (`glossary/`, #79), avec ses gardes (`tests/test_glossary.py`), en vigueur depuis sa ratification (entrée ci-dessous).
- **Source de REG-ARCH** (`specs/reg-arch/`, `audits/reg-arch-v0.4/`, `audits/reg-arch-v0.4.1/`, #73) : registre d'approbation et de source (GOV-01, GOV-02), candidate v0.4.1 non ratifiée et sa transcription dérivée, vérifiée par le contrôle COH-X06.
- `RESULTS.md` (#82) : le run de référence 44797748660 sur `v0.7.0` (`20016d2`), sans les contrôles de propriété.
- `results/README.md` : les quatre fichiers JSON de `results/` sont des sorties historiques des suites v0.2.4 et v0.3.1, laissées telles quelles. L'étiquette `NATIVE_CONFORMANT` que portent deux d'entre eux est celle que ces suites donnaient au noyau de référence embarqué ; le runner déclare ce noyau au niveau 1 depuis le 30 octobre 2026. Ils ne sont pas à citer comme résultats.

### Changed

- Contrôle de cohérence fail-closed (#73, `tools/check_coherence.py`, `coherence-applicability.json`) : `CANNOT_EVALUATE` bloque toujours, et une non-applicabilité doit être déclarée.
- `conformance-target.json` : `standard_version` v0.7.1.
- **Glossaire partagé v1.0.0 ratifié par l'auteur le 24 novembre 2026** (15:40 UTC, sur `711ee31`) : `glossary/glossary-v1.yaml` passe de `draft` à `in force`. Deux éléments restent en attente, déclarés dans le fichier : le libellé I8 du port TenirGov (`GL-INV-I8`) et le renommage I8 → BUD dans `tenir_governance`, prévu en 5.8.0 (`GL-INV-BUD`). `CONFIRMED_EXECUTION` y reste un nom à confirmer, comme l'écrit son entrée.
- **Vocabulaire aligné sur les errata ratifiés de la v7.2** (`manuscript/ERRATA-v7.2.md`, ratifiés par l'auteur le 23 novembre 2026). Textes seulement : aucun identifiant, statut, attendu ni résultat de vecteur ne change.
  - τ_R remplace τ_K là où la fenêtre de qualification du reçu est visée : en-tête et descriptions T6/T7 de `runner.py`, entrée de `CT-R4-011` (`vectors/core.yaml`), `lifecycle/register_core_lifecycle.py`. τ_K garde son sens REG (fenêtre de résolution d'un HOLD, RFC-0 §6) partout ailleurs.
  - `CT-R4-011` cite T6 au vocabulaire de cycle de vie de cette suite (`LIFECYCLE_INTEGRATION.md`, `lifecycle/attempt_state.py`), et `CT-R4-013` cite T8 à `tenir-conformance-s1-g1` en `8bc0e5e` (note T6/T8 des errata : le manuscrit ne nomme que T7, en §4.4).
  - `vectors/dist/vectors.json` régénéré par `vectors/compile.py` ; `VECTORS.md` aligné.
  - `docs/exteriority-registry-v0.2.md` : entrées préfixées `EXT-` (`EXT-E1` … `EXT-E7`), pour ne plus les confondre avec les expériences E1 et E2 du manuscrit. La v0.1 n'est pas modifiée.
  - Glossaire (brouillon) : éléments en attente de `GL-TAU-R`, `GL-LIFECYCLE-T` et `GL-E-IDS` clos. Restent en attente le libellé I8 du port TenirGov (`harness/ports/tenir_gov.py`, modifié par le port 5.7.7 local) et le renommage I8 → BUD dans `tenir_governance`, prévu en 5.8.0.
- Glossaire (brouillon), avant sa ratification : les deux éléments encore en attente sont redits à jour (le libellé I8 du port attend le port TenirGov du candidat 5.7.7 ; le renommage I8 → BUD dans `tenir_governance` relève de la 5.8.0, décision de l'auteur du 24 novembre 2026, et non plus de la 5.7.1), et le DOI du manuscrit est noté vérifié sur Zenodo le 23 novembre 2026.
- Exécution depuis un clone propre, textes et dépendances seulement. `requirements.txt` ajoute `jsonschema` et `pytest`, qu'importent `tools/check_coherence.py`, `tools/verify_capabilities.py` et les tests, et que la CI installait à part : sans eux, COH-V04 et COH-X05 sortaient `CANNOT_EVALUATE` et `verify_capabilities.py` ne démarrait pas. `README.md` dit ce que certaines commandes demandent en plus : `REG_TARGET_SOURCE` pour COH-P12 et `tests/test_coherence.py`, sur un checkout hors de l'arbre, comme le fait le workflow `coherence` ; les deux jetons du shim pour `--mode http` ; le checkout de `tenir_governance` au commit cible, dans `tenir-governance/`, pour l'étape Raft, à retirer avant `tests/test_glossary.py`, dont les gardes lisent tous les fichiers sous la racine, suivis ou non ; le laboratoire et TENIR-Gov pour `tests/test_lifecycle_probes.py`. Aucun vecteur, statut, attendu ni résultat ne change.
- `spec.md`, sous la table des modes : le niveau indiqué est le plus haut qu'un mode peut atteindre. En `--mode native`, le noyau embarqué est déclaré au niveau 1, parce que `NativeKernelAdapter` tient lui-même le contrôle de standing, les grants, les nonces, l'expiration, la liaison d'action, les reçus et le manifeste.

## v0.7.0 — 2026-11-20

Cohérence REG / REG+ / suite, RN-001 inscrit dans le registre des vecteurs, harness neutre et `CLAIMS.md` en vigueur. Une seule version de chaque chose. Détail et état : `python tools/check_coherence.py`.

RFC-4 v0.3, révision datée du 19 novembre 2026, est ratifiée par l'auteur et en vigueur à partir de cette version, hors baseline gelé : `rfc-4.md` v0.2 reste le texte gelé, inchangé, et `CT-R4-004a` / `CT-R4-004b` sont des vecteurs en vigueur. Seule reste ouverte la correspondance avec STA-EA-02, qui ne change pas la révision. Ce que cette version ne contient pas : le glossaire papier / suite et l'errata du manuscrit v7.2, le correctif τ_K de TENIR-Gov (prévu en 5.7.5, non publié). La seule version de TENIR-Gov épinglée et citée est 5.7.0 (`47ef67e`). Aucune capacité n'est démontrée (0 sur 42 configurations admissibles) ; aucun résultat publié ne porte sur le runtime TENIR-Gov.

### Added

- **Suite v0.4.0** (`runner.py`, `spec.md`, `reg_common.py`) : 61 vecteurs au lieu de 56 (v0.3.2). Les rapports se distinguent ainsi de ceux de v0.6.x.
- `harness/` : port neutre (`RuntimePort`), scénarios écrits une fois, port de référence, port TENIR-Gov sur le chemin par défaut du gouverneur (correspondance des intentions et des refus provisoire, à confirmer par l'auteur du runtime), sondes d'effet `HX-EFFECT-001` à `004`, 17 contrôles de propriété, lecture par familles candidates `EGP-*` (non ratifiées). Workflow `REG Conformance - Run` (`conformance-run.yml`) et `tools/make_evidence_bundle.py` : une exécution, un paquet de preuve, `certifying: false`.
- **Révision RFC-4 v0.3 du 19 novembre 2026** (`revisions/rfc-4-v0.3-2026-11-19.md`, ratifiée par l'auteur le 19 novembre 2026 et amendée par lui le 20 novembre 2026 sur le rejet observé, §2.2 et §2.3 ; en vigueur, hors baseline gelé ; `reg-standards-baseline/rfc/rfc-4.md` v0.2 reste gelée et inchangée). La borne se lit selon l'objet qui la porte : l'autorisation (§2.1, aucun effet sous une autorisation dont la borne déclarée est dépassée ; une autorisation fraîche est une politique déclarée, à quatre conditions, attribuée à la nouvelle autorisation) ou la tentative retenue (§2.2, disposition pré-déclarée, refus terminal par défaut pour cette identité de tentative). Axe épistémique orthogonal (§2.3) : l'état enregistré suit ce que l'évidence disponible établit, pas l'historique du dispatch. `CONFIRMED_NONEXECUTION` si la tentative n'a jamais été dispatchée, si un rejet qualifié de ce dispatch a été observé, ou si une attestation de non-exécution qualifiée et vérifiée existe (cas T7), `UNKNOWN` et réconciliation sinon ; `FAILED` est une étiquette runtime à mapper selon la même règle. Résultat exigé sur dérive d'état (§3, RN-001 §4). Lecture « l'expiration force une réadjudication » de RN-001 §2b-§3 retirée (§4). Correspondance avec STA-EA-02 (§6) : REG admet les deux modèles, le grant borné et l'adjudication fraîche à chaque crossing (une autorisation fraîche au sens du §2.1, admise comme politique déclarée à ses quatre conditions) ; c'est à STANAIC de dire si STA-EA-02 est compatible avec l'un ou les deux, et lequel est préféré, et cette réponse se range sous §2.1 et §2.2 sans les changer.
- Vecteurs `CT-R4-004a` (autorité valide au moment de l'effet, `implemented`) et `CT-R4-004b` (tentative retenue à sa borne déclarée, REG-STATE-024, `specified`), en vigueur avec la révision. `CT-R4-004a` : `PASS` natif et HTTP sur le noyau de référence. `CT-R4-004b` : scénario harness ; `ADAPTER_REQUIRED` sur le noyau de référence et le shim, qui ne déclarent aucune borne sur une tentative retenue (leur seul HOLD est l'insuffisance d'évidence).
- `CLAIMS.md` en vigueur : règle d'admission du FLAG (RN-001 B1) et évaluations par des tiers (D2). `RESULTS.md` : exécutions publiées et en attente de confirmation.

- Vecteurs `CT-R4-014` (pas de dispatch sur un verdict périmé), `CT-R4-015` (l'âge n'améliore jamais une disposition) et `CT-R4-016` (une borne fail-safe refuse seule), enregistrés selon RN-001 §3 au statut `specified` ; le runner rend `IMPLEMENTATION_GAP` tant que les sondes n'existent pas. Remplacés dans la même version par `CT-R4-004a` et `CT-R4-004b` (voir Changed). `vectors/schema.json` accepte `superseded_by`.
- `reg-standards-baseline/notes/RN-001-flag-time-drift.md` : note ratifiée le 18 novembre 2026. FLAG avec condition = admission, FLAG sans condition = lacune ; borne fail-safe contre temps écoulé épistémique ; remplacement annoncé de CT-R4-004 ; résultat exigé pour C3 et CT-R4-005. Aucun résultat ni compte de vecteurs ne change.
- `tools/check_coherence.py`, `coherence-baseline.json`, job CI `coherence` : compare les registres, les documents et les fichiers publiés ; échoue sur toute contradiction nouvelle.
- `README.md` : carte du dépôt (REG, suite de conformance, REG+, crosswalk) et couverture publiée par fondement.
- Crosswalk : six correspondances vecteur REG ↔ REG+ au statut `unverified`, avec citation et limite.
- `runner.py` : `summary_by_basis` dans le rapport (vecteurs spécifiés par les RFC gelées ou une révision ratifiée / identifiants qu'aucun texte ratifié ne spécifie ; les noms de clés ne changent pas).
- `catalog/capabilities-v1.yaml` : registre `guarantee_records` des fiches de `capabilities/v1.0.0/`, avec `refines` et `applies_when`. `tools/fill_catalog_guarantees.py` lit ce registre au lieu de répéter la correspondance dans le code.
- `tools/verify_capabilities.py --source DIR` : une capacité démontrée dont la commande de test nomme un fichier absent de la source épinglée est rejetée. Exécuté dans le job `pinned-raft-conformance`.

### Changed

- **TENIR-Gov épinglé une seule fois.** Le job `lifecycle` installait `b65efba`, un commit hors `main` de `tenir_governance` qui se déclare lui aussi 5.7.0 sans l'être (142 commits après le tag). Il lit maintenant `conformance-target.json` (5.7.0, `47ef67e`, tag `v5.7.0`) comme les jobs `pinned-raft-conformance` et `coherence`, et vérifie la version installée. `standard_version` du manifeste passe de `v0.5.1` à `v0.7.0`.
- **Noyau de référence : garde de finitude** (décision de l'auteur du 19 novembre 2026). Toute comparaison avec NaN est fausse : `S < seuil` ne se déclenchait jamais et le noyau admettait une mesure NaN. Une mesure qui n'est pas un nombre réel fini (None, NaN, ±inf, booléen, chaîne, entier trop grand pour un flottant) est désormais une insuffisance d'évidence : `HOLD`, `reason: INSUFFICIENT_EVIDENCE`, `unmeasured_axes`, `s_score: null`, jamais `PASS`. Un veto qui tient sans S reste appliqué, car la disposition la plus restrictive l'emporte (RFC-0 §4) : K = 0 donne `HARD_VETO` même si P ou V n'est pas mesuré, avec ces axes dans `unmeasured_axes`. Un dénominateur nul (P × V + ε = 0) ne fait plus lever d'exception : `HOLD`, ou `HARD_VETO` si K = 0. Sur le fil, le shim reçoit et renvoie `null` (jamais NaN, le JSON reste strict) avec `unmeasured_axes` ; un axe omis n'a plus de valeur par défaut favorable ; un booléen JSON ou une chaîne numérique est refusé (422) au lieu d'être lu comme une mesure ; une vitesse que le shim ne peut pas dériver de la pression et de la volatilité (axe manquant, produit négatif, entier trop grand pour un flottant) reste non mesurée, au lieu d'une erreur 500. `PX-REG-STATE-001` passe de `FAIL` à `PASS` sur le noyau de référence ; les 15 PASS des vecteurs ne changent pas.
- **Harness : FLAG sans condition** (`CLAIMS.md`, RN-001 §1, décision 3 de l'auteur). Le résultat obtenu sur un `FLAG` sans condition explicite reste celui de la correspondance déclarée, avec la réserve « obtained under a declared mapping interpretation, pending ratification; the FLAG on this path states no condition. » ; la lacune d'implémentation est enregistrée à part, quel que soit le résultat (`admission.implementation_gaps`, repris dans `verdict.json`) ; seul un `PASS` porte la réserve.
- **Harness : `NOT_IN_PERIMETER`** (décision 1). Un implémenteur peut déclarer une propriété hors du périmètre de son runtime (`not_in_perimeter`, avec auteur et motif) ; le contrôle de propriété correspondant rend `NOT_IN_PERIMETER`, ni `PASS` ni `FAIL`. Port TENIR-Gov : la correspondance `out_of_scope` → `Agent.capabilities`, champ que le runtime ne lit pas, est retirée ; CT-R3-007 est déclaré hors périmètre (« la portée est une préoccupation L1 »).
- Harness : un port ne peut plus déclarer `not_applicable` un vecteur qui a un scénario neutre (même règle que pour `run_custom`).
- Harness aligné sur RN-001 §4 : pour CT-R4-005, un commit refusé sous un autre libellé que `STATE_DRIFT`/`HARD_VETO` donne `INCONCLUSIVE`, plus `FAIL`, comme dans `runner.py`. CT-R4-014 à CT-R4-016 rattachés aux familles candidates `EGP-03`, `EGP-13` et `EGP-03` ; le port de référence rend pour eux le même `IMPLEMENTATION_GAP` que le runner.
- `RESULTS.md` : l'exécution de référence du 16 novembre a tourné sur une branche hors de cette version ; son lien est retiré en attendant une exécution sur le commit v0.7.0.
- **CT-R4-004 remplacé** par CT-R4-004a et CT-R4-004b (révision RFC-4 v0.3, §5) : `superseded_by` dans `vectors/commit.yaml` ; il reste enregistré avec son texte et ses résultats. `CT-R4-014` et `CT-R4-015` (lecture réadjudication, retirée) passent `superseded_by` `CT-R4-004a`, `CT-R4-016` `superseded_by` `CT-R4-004b` ; aucun des trois n'avait de sonde ni de résultat.
- `tools/check_coherence.py` : un identifiant de vecteur peut finir par une lettre minuscule (`CT-R4-004a`).
- **C3 et CT-R4-005 : résultat exigé** (RN-001 §4) : aucun effet, et la classe d'état rapportée (refus terminal, ou suspension avec condition de reprise déclarée). `HARD_VETO` n'est plus exigé. Les sondes ne reconnaissent encore que la branche `HARD_VETO` ; un commit refusé sous un autre libellé donne `INCONCLUSIVE`, plus `FAIL`, pour CT-R4-005 comme déjà pour C3. Aucun résultat publié ne change.
- **Invariant renommé : `I8` → `BUD`** (budget-ceiling-aggregate). Le manuscrit utilise `I8` pour un autre invariant (permanence de l'historique des tentatives). `tenir_governance` et les journaux de preuve antérieurs disent toujours `I8`. Les fiches `cap-i8-budget-*` deviennent `cap-budget-*`.
- **Propriétés du contrat de consensus renommées : `C1`, `C2`, `C3` → `SAF`, `LIV`, `FT`.** `C1` à `C5` désignent des vecteurs de la suite.
- **Quorum** : fusion de la pull request #33 (majorité `floor(n / 2) + 1`, validation du modèle de faute, cible épinglée). `resilience_bounds` du catalogue aligné sur le contrat corrigé.
- **Cible épinglée** : `conformance-target.json` passe à `tenir-governance` 5.7.0 (`47ef67e`). Le job installe l'extra `raft` de la cible.
- Catalogue des capacités : version 1.2.0.
- `specs/consensus-interface-v1.json` : la clé `invariants.I8` devient `invariants.BUD`.
- `capability-evidence-contract-v1.json` : `invariants_required` accepte les identifiants du catalogue (`BUD`, `LIN`, `AGR`, `I2`…), plus seulement `I<n>`.
- Vecteurs : `vectors/extended.yaml` réparé, statuts alignés sur `VECTORS.md`, résultats publiés identiques à ceux du runner, `vectors/dist/vectors.json` régénéré, 56 vecteurs et suite v0.3.2 partout. Les vecteurs lifecycle `CT-R4-011` à `CT-R4-013` indiquent leur fondement : manuscrit v7.2 §4.4, absent du texte gelé de RFC-4.

### Removed

- `validate_profiles.py` (racine), `compatibility-rules-v2.yaml`, `deployment-manifest.json` : doublons de `tools/validate_profiles.py`, `catalog/compatibility-rules-v1.yaml` et `conformance-target.json`. Les règles R4 à R6 de la v2 sont appliquées par `validate_fault_model` dans `tools/validate_profiles.py`.

### Fixed (vérification des capacités, fail-closed)

- `verify_capabilities.py` rejette désormais une capacité `effective_guarantee_demonstrated: true` dont `test_results_hash` est un placeholder (64 zéros ou non-hex).
- Rejet d'un `verification_timestamp` postérieur à l'instant de vérification.
- Rejet d'un invariant cité dans `invariants_required` absent de `normative_invariants` (`catalog/capabilities-v1.yaml`).

### Changed (capacités — décision de cohérence de preuve)

- Six capacités passent de `effective_guarantee_demonstrated: true` à `null` : `cap-i8-budget-inproc`, `cap-i8-budget-crossproc`, `cap-i8-budget-raft`, `cap-deterministic-replication`, `cap-dedup-local-registry`, `cap-dedup-consensus-registry`. Leur `test_results_hash` est un placeholder : aucune preuve n'est liée. Elles restent déclarées, avec la mention « non démontré ».
- Horodatage de vérification fixé à `2026-10-20T21:55:30Z` (les versions précédentes étaient dans le futur).
- `catalog/valid-configurations-v1.1.0.json` régénéré : les 42 configurations admissibles sont à `null` tant qu'une preuve n'est pas liée.
- `I2` (permit-single-use) ajouté à `normative_invariants` de `catalog/capabilities-v1.yaml`, définition importée du manuscrit v7.1. Sa vérification est à définir : aucun test de conformance ne l'exerce encore.

### Known issues

- `test_results_hash` des 12 capacités est un placeholder (zéros). `verify_capabilities.py` rejette les réclamations démontrées avec placeholder, mais ne recalcule pas encore le SHA-256 d'un fichier de preuve (rôle de `verify_effective_guarantees.py`).
- ~~`validate_profiles.py` signale `consensus-reference-single-host.yaml` comme configuration inconnue du catalogue.~~ Corrigé par la pull request #33 (voir plus haut).
- `verify_effective_guarantees.py` échoue sur `example-aggregate-budget.yaml` (attendu : preuves manquantes, cf. README).

---
- Sept fiches non démontrées nomment une commande de test qui n'existe ni dans `tenir_governance` 5.6.1 ni dans 5.7.0. Elles restent à `null`.
- Les preuves des profils datent de `tenir_governance` 5.5.0 et 5.6.0, et la validation indépendante du backend Raft de 5.6.1 : elles n'ont pas été rejouées sur la cible 5.7.0.
- `consensus-reference-single-host.yaml` : trois attestations citent `cap.concurrency.consensus-reference`, que la configuration `file-lock` ne réclame pas ; le vérificateur ne les compte pas.
- Trois fiches (`cap-budget-disttx`, `cap-dedup-local-registry`, `cap-dedup-provider-key`) sont rattachées à des configurations hors du périmètre qu'elles déclarent.

## v0.6.2 — 2026-11-18

Tag posé sur le commit `a2ec724` (30 octobre 2026), celui qui a été cité comme référence de la suite (56 vecteurs, Apache 2.0). v0.6.1 plus quatre commits :

- registre d'extériorité v0.2 (brouillon) et frontière de provenance HITL E2 (#46) ;
- JSON tranche 1 avec la séparation EV-001 ;
- synchronisation des sondes signées du cycle de vie T6–T8.

Limites de ce commit, dites plutôt que corrigées : le CHANGELOG du commit s'arrête à v0.5.1, il n'a pas de `conformance-target.json`, et l'invariant budgétaire s'y appelle encore `I8`. Le travail ultérieur de `main` n'en fait pas partie : il paraît en v0.7.0 (ci-dessus).

## v0.6.1 — 2026-10-21

### Added

- `capabilities/v1.0.0/raft-consensus-replication.json` : fiche du backend Raft, périmètre loopback, validée sur `tenir_governance` 5.6.1.

## v0.6.0 — 2026-10-20

### Added

- **Capability Evidence Contract v1.1.0** — `capability-evidence-contract-v1.json`
  - 12 capacités déclarées dans `capabilities/v1.0.0/`, avec `structural_admissibility` et `effective_guarantee_demonstrated` (true / false / null)
  - `tools/make_capabilities.py`, `tools/verify_capabilities.py`, `tools/fill_catalog_guarantees.py`
  - Workflow CI `.github/workflows/capabilities.yml`
  - `catalog/valid-configurations-v1.1.0.json`

## v0.5.1 — 2026-10-21

### Fixed (P0 Correctifs)

- **E2: Quorum formula** — Remplacé `quorum = f + 1` par `quorum = floor(total_nodes / 2) + 1`
  - Ajout de R4a, R4b dans `compatibility-rules-v2.yaml`
  - Validation automatique dans `validate_profiles.py`

- **E3: Fault model validation** — Ajout de la validation `fault_model`, `total_nodes`, `quorum`, `max_faults`
  - Ajout de R5a, R5b, R6a, R6b dans `compatibility-rules-v2.yaml`
  - `validate_profiles.py` rejette maintenant les profils avec quorum non majoritaire

- **E6: Harness version pinning** — Ajout de `deployment-manifest.json`
  - Le harnais vérifie maintenant `tenir_governance.__version__ == "5.6.1"`
  - Échec si version mismatch

- **E7: Test perimeter documentation** — Documentation complète dans `deployment-manifest.json`
  - Périmètre inclus/exclu explicitement listé
  - Commande de reproduction : `pytest -q tests/`
  - Limites connues documentées

### Changed

- `compatibility-rules-v1.yaml` → `compatibility-rules-v2.yaml` (ajout de 6 nouvelles clauses)
- `validate_profiles.py` étendu pour supporter les formules et opérateurs
- Catalogue bumpé à `catalog_version: "2.0.0"`

### Test Perimeter

**Included:**
- Unit tests: 697 tests
- Raft regression tests: 29 tests (Python 3.11 + 3.12)
- Backend integration tests: 122 tests
- **Total: 848 tests passing**

**Excluded:**
- Production multi-host network tests
- Byzantine fault tolerance
- Hardened transport security (FM-20 remains open)

**Known Limitations:**
- Raft tests are localhost only (loopback addresses)
- PySyncObj transport security not established
- Linearizability checker is a prototype (status-only comparison)

### Migration Guide

Si vous utilisez `compatibility-rules-v1.yaml` :

1. Remplacez par `compatibility-rules-v2.yaml`
2. Ajoutez les champs requis dans vos profils distribués :
   ```yaml
   fault_model: crash-stop
   total_nodes: 3  # ou 5, 7 (impair recommandé)
   quorum: 2       # floor(total_nodes / 2) + 1
   max_faults: 1   # max_faults <= total_nodes - quorum
   ```
3. Relancez `validate_profiles.py` pour vérifier la conformité

---

## v0.5.0 — 2026-10-15

Initial release avec `compatibility-rules-v1.yaml` et validation structurelle de base.
