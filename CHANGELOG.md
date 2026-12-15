# Changelog

## Non publié — candidat préparé le 23 novembre 2026

Candidat hors de toute révision publiée : poussé en PR brouillon (#91) le 25 novembre 2026, ni fusionné ni étiqueté. Il prépare la condition 1 de levée du HOLD sur la qualification REG de TENIR-Gov 5.7.6 (décision de l'auteur du 22 novembre 2026 : PASS provenance, HOLD REG, sur le commit `1881c90` seulement). La correspondance du port 5.7.6 est provisoire et attend une revue indépendante. Aucun résultat publié ne change. `conformance-target.json` épingle toujours TENIR-Gov 5.7.0 (`47ef67e`), et le tag `v0.7.0` n'est pas touché.

### Added

- `harness/ports/tenir_gov_576.py` : port `TenirGov576Port` sur `tenir-governance` 5.7.6 tel que distribué sur PyPI. C'est le port v0.7.0 (`TenirGovPort`, inchangé, qui reste celui de 5.7.0), plus ce qu'exige le contrat d'appel de 5.7.6 avant qu'un FLAG admette quoi que ce soit. La politique de composition du déploiement sous test déclare une condition de FLAG (`CompositionPolicy.flag_conditions`). Le port rapporte comme `Decision.conditions` les conditions que le runtime recopie sur le résultat : il les lit, il ne les invente pas. Il les acquitte au dispatch (`flag_conditions_met`). La condition est satisfaite par construction dans le harness, car l'exécuteur journal est le seul fournisseur et enregistre chaque appel : c'est une propriété du harness, pas une observation d'un déploiement. Aucune autre fonction de 5.7.6 n'est déclarée (ni τ_K, ni vérificateur d'attestation, ni dérive d'état).
- `pins/tenir-governance-5.7.6.txt` : la roue et l'archive source de 5.7.6 épinglées par empreinte sha256.
- `tools/fetch_pypi_distribution.py` : télécharge les archives d'une version épinglée et leur provenance PEP 740 (API d'intégrité de PyPI), refuse toute archive publiée non épinglée et toute empreinte épinglée sans archive. Il ne vérifie rien cryptographiquement ; la vérification est faite ensuite par `pypi-attestations`.
- `tools/verify_installed_distribution.py` : compare chaque fichier installé (RECORD) au blob du commit nommé ; code de sortie 0 seulement si tous sont identiques.
- Workflow `TENIR-Gov 5.7.6 conformance run (candidate)` (`tenir-gov-576-conformance.yml`) : installe 5.7.6 depuis PyPI par empreinte (`--require-hashes --no-deps --only-binary=:all:`), vérifie en ligne la provenance PEP 740 des deux archives contre `skiredj-prog/tenir_governance`, vérifie que le tag `v5.7.6` nomme `1881c90` et que les fichiers installés sont ceux de ce commit, puis lance le harness avec `--probes --checks`. Le paquet de preuve et les contrôles du sujet sont publiés en artefacts. Le job échoue sur FAIL (code 1) ou INCONCLUSIVE (code 3) seulement. Un job vert avec le code 2 (INCOMPLETE : lacunes ou ADAPTER_REQUIRED) n'est pas un PASS, et le résumé du job le dit. Aucune exécution CI de ce workflow n'a encore eu lieu.
- `tests/test_harness_tenir_gov_576.py` : ce que le port 5.7.6 ajoute au port v0.7.0, et ce qu'il donne sur 5.7.6, y compris sans acquittement (aucun dispatch, aucun effet) et sur un commit refusé pour liaison (l'acquittement est enregistré, rien n'est exécuté). Les attentes sont celles observées sur la distribution lors de la qualification du 22 novembre 2026 ; elles décrivent ce sujet et ne sont pas une revendication de conformité. Le fichier est ignoré si 5.7.6 n'est pas installé.

### Changed

- `harness/ports/tenir_gov.py` : `irreversibility_materiality` devient la huitième mesure déclarée par le port, par intention (0,1 pour une tentative sans voie irréversible ; 0,6 pour la tentative qui demande approbation, 90 % du budget ; 0,8 pour celles qui dépassent le budget), dégradée comme les sept autres (MISSING, UNKNOWN). Décision C de l'auteur du runtime, 23 novembre 2026 : le port ne laisse plus cet axe au défaut du gouverneur, et ne le déclare pas non plus à 0,0 en dur, ce qui aurait déplacé dans le port le défaut favorable de 5.7.6. Les valeurs sont des déclarations provisoires du port, comme les sept autres, à confirmer par l'auteur du runtime ; aucune ne franchit seule la frontière irréversibilité-autorité de la géométrie de référence (matérialité − autorité ≤ 0,25), et les dispositions par intention sont inchangées sur 5.7.6 et sur le candidat 5.7.7 (mesuré). **Changement déclaré d'un résultat enregistré** : sur 5.7.0 et 5.7.6 un axe omis est admis sur le défaut 0,0, donc `PX-REG-STATE-010` passe de PASS à FAIL sur cette mesure (5.7.6 : « admitted with missing evidence on: irreversibility_materiality (FLAG) », les sept autres non admises ; 17 contrôles : 6 PASS, 1 FAIL, 9 ADAPTER_REQUIRED, 1 NOT_IN_PERIMETER, contre 7 PASS et 0 FAIL le 22 novembre). Les vecteurs, les sondes et le code de sortie (2, INCOMPLETE) ne changent pas : les contrôles ne comptent pas dans le résumé des vecteurs. Le résultat enregistré du 22 novembre reste ce qu'il était, obtenu avec un port qui ne mesurait pas cet axe. Sur le candidat 5.7.7 (`32b9454`, local), l'axe omis est UNKNOWN : `PX-REG-STATE-010` PASS sur les huit mesures, code 2.
- `tests/test_harness_tenir_gov_576.py` : `PX-REG-STATE-010` attendu FAIL sur 5.7.6, sur cette seule mesure ; test des valeurs déclarées par intention et de la frontière.
- **Domaine déclaré, pas prescrit** (décision de l'auteur du runtime et du standard, 23 novembre 2026, reformulant la question « K = 1,5 est-il un PASS ou un FAIL ? ») : `RuntimePort.domains` (mesure → `(bas, haut)` que le noyau sous test déclare) et `evaluate_at_value` ; contrôle `PX-REG-STATE-025` sur la ligne `REG-STATE-025` de `VECTORS.md`, au statut **RESERVED** (proposition du projet RFC-2 v0.2 §1.4, non ratifié) : une valeur juste au-dessus et juste au-dessous de chaque domaine déclaré doit être rejetée explicitement, avant toute disposition ; une admission est FAIL ; un HOLD ou un HARD_VETO ne conclut pas ; un bord du domaine rejeté comme hors domaine est FAIL ; sans domaine déclaré, ADAPTER_REQUIRED. Le standard ne prescrit aucun domaine et le harnais n'en invente aucun. Le port TENIR-Gov déclare `[0, 1]` pour ses huit mesures (le test `_finite` de `ScoringKernelAdapter.adjudicate`) : sur 5.7.6 comme sur le candidat 5.7.7, les seize valeurs hors domaine sont tenues (HOLD, mesure invalide), aucune admise, aucune rejetée explicitement, donc **INCONCLUSIVE** ; la lecture HOLD-comme-inconnu ou erreur explicite revient à l'auteur du runtime. Le noyau de référence embarqué ne déclare aucun domaine (à l'auteur de le déclarer) : ADAPTER_REQUIRED. 18 contrôles au lieu de 17 ; vecteurs, sondes et code de sortie inchangés.
- `harness/ports/tenir_gov_576.py` : trois adaptateurs de plus (décision de l'auteur du runtime, 23 novembre 2026, 11:22 UTC, option B : écrire les adaptateurs manquants), chacun sur une primitive que 5.7.6 a sur son chemin par défaut, aucune inventée. **CLOCK** et borne `tau_k` : le déploiement sous test déclare `hold_tau_k_seconds` = 600 s et sa source (**fixture du harnais, pas un SLA**), comme tout déploiement doit le faire depuis 5.7.7 ; horloge simulée (`elapse_past` recule la date d'entrée des HOLD ouverts puis lance l'expiration du runtime, `expire_hold`, que le déploiement lancerait à l'horaire) ; `exhaustion_policy` « fail-closed » ; le commit d'une tentative échue est refusé `EXPIRED` avec la disposition `HARD_VETO` (lecture du « fail-closed, terminal » du runtime comme disposition terminale REG, correspondance provisoire). **REVOKE** : le port enregistre chaque principal comme `Agent` à sa première adjudication et `revoke` retire cet enregistrement ; la revalidation du mandat au dispatch (5.7.6) refuse alors, `STANDING_REVOKED` / `HARD_VETO`. Révocation après verdict et avant commit seulement (C3) : une nouvelle requête du principal révoqué est encore adjugée sur son autorité mesurée (écart partiel déclaré sur NO_STANDING), aucune borne de révocation n'est déclarée. **STATE_DRIFT** : `drift_state` change la version de la politique de composition, la revalidation refuse `STATE_DRIFT` / `HARD_VETO`. Écarts déclarés (`declared_gaps`, primitive absente du chemin par défaut) : CT-R4-004 et CT-R4-004a (aucune borne de validité sur une admission ; candidat 5.8.0), CT-R4-007 (reçus signés sur le seul chemin Profil S). Non applicables, sans transport : CT-R1-003, CT-R1-005. Mesuré sur la 5.7.6 publiée et sur le candidat 5.7.7 : C3, CT-R4-004b, CT-R4-005 **PASS** (13 PASS, 0 FAIL, 3 N/A, 45 ADAPTER_REQUIRED, code 2) ; `PX-REG-STATE-024` PASS ; `PX-CT-R3-003` INCONCLUSIVE (rien à isoler : le principal révoqué est encore admis). Le résultat enregistré du 22 novembre n'est pas réécrit.
- `tests/test_harness_tenir_gov_576.py` : attentes mises à jour ; trois tests des adaptateurs (révocation refusée au commit et nouvelle requête encore admise ; dérive refusée ; τ_K fixture déclarée, expiration terminale).
- `harness/ports/tenir_gov.py` (docstring seulement, aucun code) : les limites décidées au titre de P4 (décision de l'auteur du runtime, 23 novembre 2026, 10:18 UTC, option A/A) sont déclarées dans le port. `NO_STANDING` est un **écart partiel déclaré** vis-à-vis de RFC-3 §1 et RFC-0 §3 : le standing arrive comme un score d'autorité asserté par l'appelant, la correspondance ne couvre que « standing mesuré à zéro », ni identité, ni délégation, ni fermeture de révocation. `DENIED` et `INVARIANT_VIOLATED` ont les mêmes entrées et le même mécanisme (I8, seul refus par politique du chemin par défaut) : **limite déclarée du runtime**, non corrigée dans le code, les deux intentions ne sont pas distinguables sur lui. La lecture du domaine déclaré est documentée : tenu (INCONCLUSIVE) sur 5.7.0 et 5.7.6, rejeté explicitement (INVALID_ARGUMENT → `Refused("NATIVE:invalid_argument")`) depuis le candidat 5.7.7 (P8, option A, même décision). Les attentes du port sur 5.7.6 ne changent pas.
- `tests/test_harness.py` : `test_tenir_gov_port_on_the_property_checks` ne tourne que si `tenir-governance` 5.7.0 est installé. Ses attentes sont celles de 5.7.0 épinglé ; 5.7.6 a les siennes. Rien ne change pour les jobs qui installent 5.7.0.
- `harness/README.md` : le port 5.7.6 figure dans la table des ports, comme candidat.
- **Huit scénarios neutres de plus** (`harness/scenarios.py`, décision de l'auteur du runtime, 23 novembre 2026, 11:22 UTC, option B, lot 2), chacun sur une primitive que le port déclare et que le runtime a ; aucune ligne RESERVED, remplacée ou de la famille credentials n'est touchée. Nouvelles capacités du port : `THRESHOLDS` (`declared_thresholds`), `RECORDED_VERIFICATION` (`verify_recorded`), `UNKNOWN_OUTCOME` (`commit_ambiguous`, `reconcile`, `state_of`) ; nouvelles primitives sous `MANIFEST` : `manifest_entries`, `deleted_manifest_intact`. **CT-R0-003** : chaque capacité déclarée est implémentée, chaque intention déclarée donne une disposition REG ou un refus nommé. **CT-R2-001** : les seuils de décision sont lus dans la politique du déploiement, finis, épinglés à une version. **CT-R4-009 et CT-R5-002** (même scénario) : sur un refus NO_STANDING et sur une admission, la disposition est vérifiée à partir du seul journal du runtime : les décisions des deux noyaux enregistrées sont recomposées par le `compose()` du runtime et sa règle FLAG-sans-condition (5.7.6+) ; un veto enregistré avec une facette dure violée de la géométrie (marge négative enregistrée, par exemple `authority-floor`) est vérifié par cette facette ; sinon S enregistré est vérifié contre les seuils épinglés, un axe non mesuré enregistré ou une facette souple violée faisant FLAG d'un PASS. **S n'est pas reproduit** : le journal enregistre S, pas ses entrées P, V, K (limite déclarée du runtime, dit dans le résultat). **CT-R4-010** : un dispatch dont le fournisseur ne sait pas dire si l'effet a eu lieu laisse la tentative en UNKNOWN ; une réconciliation sans preuve ne la règle pas (ni admise ni échouée). **CT-R5-001** : les entrées du journal d'une tentative close sont récupérables comme enregistrements. **CT-R5-004** : altération (CT-R4-008) et suppression d'une entrée close dans une copie sont toutes deux détectées, l'original vérifie. **CT-R7-002** : le niveau de preuve d'un port reste sous le niveau natif. Le scénario sur CT-R0-005 a été écarté : la ligne a déjà son contrôle `PX-CT-R0-005` (une ligne exécutable n'a pas de contrôle en double).
- `harness/adapter.py` : quand un scénario ne peut pas tourner parce que le port ne déclare pas la capacité **et** que le port déclare un écart sur cette ligne, le rapport porte la déclaration (IMPLEMENTATION_GAP avec la note du port) plutôt que « port does not declare ». Même code de sortie (2). Sur le port 5.7.6, CT-R4-004, CT-R4-004a et CT-R4-007 passent ainsi d'ADAPTER_REQUIRED à IMPLEMENTATION_GAP, avec leurs notes.
- `harness/ports/reference.py` : CT-R4-009 et CT-R4-010 ne sont plus des résultats sur mesure du noyau embarqué (un port ne remplace pas un scénario neutre) ; le noyau déclare les mêmes écarts que l'adaptateur historique, dans `declared_gaps`, et ne déclare ni `RECORDED_VERIFICATION` ni `UNKNOWN_OUTCOME` ni `THRESHOLDS`. Il implémente `manifest_entries` et `deleted_manifest_intact`. Mesuré : CT-R0-003, CT-R5-001, CT-R5-004 et CT-R7-002 PASS sur le noyau de référence, là où le mode natif historique déclarait un écart sans exercer la ligne ; tout le reste est identique au mode natif historique (`tests/test_harness.py`, test de parité amendé en ce sens, ainsi que les comptes : 23 lignes de l'index PASS au lieu de 19, la fixture passe CT-R0-003 et CT-R7-002). Les statuts de `VECTORS.md` ne changent pas : `IMPLEMENTED` y désigne un test du runner historique, et ces lignes sont exercées par le harnais des ports.
- Mesuré sur la 5.7.6 publiée et sur le candidat 5.7.7 (`1397154`, local), port 5.7.6 : **21 PASS, 0 FAIL, 3 N/A, 3 IMPLEMENTATION_GAP, 34 ADAPTER_REQUIRED, code 2** (13 PASS avant ce lot). Contrôles inchangés : candidat 9 PASS, 1 INCONCLUSIVE (`PX-CT-R3-003`), 7 ADAPTER_REQUIRED, 1 NOT_IN_PERIMETER ; 5.7.6 publiée 7 PASS, 1 FAIL (`PX-REG-STATE-010`, déclaré ci-dessus), 2 INCONCLUSIVE, 7 ADAPTER_REQUIRED, 1 NOT_IN_PERIMETER. Les 34 ADAPTER_REQUIRED restants : 25 lignes RESERVED, 3 remplacées ou retirées (CT-R4-014, 015, 016 ; CT-R4-004 est un écart déclaré), 5 de la famille credentials, et CT-R0-005 (exercée par son contrôle `PX-CT-R0-005`, sans scénario de vecteur) ; leur traitement dans le code de sortie attend une décision de l'auteur, aucune règle n'est changée ici. Un code 2 n'est pas un PASS.
- **Règle du code de sortie pour les lignes qu'aucun port ne peut adapter** (`harness/adapter.py`, `harness/__main__.py`, `runner.py` ; décision de l'auteur du standard, 23 novembre 2026, 15:07 UTC, **option A** : règle de harnais, primitives manquantes en 5.8.0). Règle datée du 23 novembre 2026 ; aucun rapport produit avant n'est réinterprété ; chaque rapport porte la règle et la liste des lignes qu'elle sort du code, avec leur motif, sous `exit_code_rule`. Trois cas : (1) une ligne enregistrée qu'aucun texte ratifié ne spécifie, c'est-à-dire `RESERVED` dans `VECTORS.md` (25 lignes) ou remplacée par la révision RFC-4 v0.3 du 19 novembre 2026 (CT-R4-014, CT-R4-015, CT-R4-016, `SUPERSEDED`), est rapportée **`NOT_SPECIFIED`** (nouveau statut) avec son motif : rien à tester, sur aucun sujet ; (2) une ligne enregistrée que l'implémenteur déclare hors du périmètre du runtime, avec `declared_by` et `reason` non vides (liste blanche depuis l'amendement ci-dessous), est rapportée **`NOT_IN_PERIMETER`**, comme un contrôle de propriété pouvait déjà l'être (un port ne peut pas écarter ainsi un scénario neutre) ; (3) une ligne sans scénario neutre dont le contrôle de propriété a tourné et **réussi** dans la même exécution est rapportée **`EXERCISED_BY_CHECK`** (nouveau statut), le contrôle portant l'observation ; si le contrôle échoue, la ligne est `FAIL` (la propriété est dans la RFC) ; sinon la ligne garde `ADAPTER_REQUIRED` avec le statut du contrôle en note ; sans `--checks`, rien ne change (`PortAdapter.fold_checks`). Ces statuts n'entrent ni dans `conformance_status` ni dans le code de sortie, dont la formule est inchangée : FAIL → 1 ; sinon INCONCLUSIVE → 3 ; sinon IMPLEMENTATION_GAP ou ADAPTER_REQUIRED → 2 ; sinon 0. Un écart déclaré (`declared_gaps`) sur une ligne spécifiée reste `IMPLEMENTATION_GAP`, compté : la borne d'autorisation (CT-R4-004, CT-R4-004a) et les reçus signés (CT-R4-007) tiennent le code à 2 sur la 5.7.6 et sur le candidat 5.7.7 jusqu'à la 5.8.0. Le code 0 n'est pas obtenu par recomptage : il reste un objectif daté. Le mode natif historique (`runner.py --mode native`) et le port de référence ne changent pas (leurs résultats sur ces lignes sont des écarts déclarés du noyau embarqué).
- `harness/ports/tenir_gov.py` : les lignes credentials de RFC-3 **CT-R3-001, CT-R3-006, CT-R3-008** sont déclarées hors du périmètre (`not_in_perimeter`, motif : le gouverneur ne prend aucun objet credential, le standing arrive comme score d'autorité mesuré et identifiant d'agent affirmés par l'appelant ; rien à malformer, expirer ou faire tourner à cette couche), avec CT-R3-007 (décision 1 du 19 novembre). L'option A nommait **cinq** lignes credentials ; mesurée, **CT-R3-002** (révocation effective dans une fenêtre de latence déclarée) n'en est pas une sur ce runtime : la révocation du standing existe et agit au dispatch (C3, REVOKE déclaré), mais aucune fenêtre de latence n'est déclarée. Le port 5.7.6 (`tenir_gov_576.py`) la déclare donc en **écart** (`declared_gaps`, `IMPLEMENTATION_GAP`, compté), pas hors périmètre : lecture plus stricte, soumise à l'auteur. Les contrôles qui exercent ces lignes suivent (`PX-CT-R3-001`, `-006` → `NOT_IN_PERIMETER` ; `PX-CT-R3-002` garde `ADAPTER_REQUIRED`, la note de l'écart en plus).
- Mesuré sur la 5.7.6 publiée et sur le candidat 5.7.7 (`1063807`, local), port 5.7.6, avec la règle : **21 PASS, 0 FAIL, 0 INCONCLUSIVE, 3 N/A, 4 IMPLEMENTATION_GAP, 0 ADAPTER_REQUIRED, 4 NOT_IN_PERIMETER, 28 NOT_SPECIFIED, 1 EXERCISED_BY_CHECK (CT-R0-005), code 2** (34 ADAPTER_REQUIRED et 3 IMPLEMENTATION_GAP avant la règle, mêmes 21 PASS). Hors du code : 36 lignes (28 + 4 + 3 N/A + 1). Comptées : les 4 écarts déclarés. Contrôles : candidat 9 PASS, 1 INCONCLUSIVE (`PX-CT-R3-003`), 5 ADAPTER_REQUIRED, 3 NOT_IN_PERIMETER ; 5.7.6 publiée 7 PASS, 1 FAIL (`PX-REG-STATE-010`), 2 INCONCLUSIVE, 5 ADAPTER_REQUIRED, 3 NOT_IN_PERIMETER. Un code 2 n'est pas un PASS.
- `tests/test_harness.py` : attentes mises à jour (28 `NOT_SPECIFIED` sur tout sujet ; 33 `ADAPTER_REQUIRED` pour le port vide, 31 pour le fixture qui passe CT-R0-003 et CT-R7-002) ; sept tests de la règle (lignes RESERVED et remplacées sur tout sujet ; déclaration hors périmètre sur une ligne, refusée sur un scénario neutre ou non signée ; repli sur le contrôle réussi, échoué, non exécuté ; le repli ne touche qu'un `HARNESS_GAP` ; `exit_code_rule` dans le rapport et code 2 du port vide (33 lignes comptées) ; la formule du code). `tests/test_harness_tenir_gov_576.py` : décompte par statut, lignes credentials, écart CT-R3-002, repli de CT-R0-005.
- `harness/README.md` : la règle du 23 novembre 2026, ses trois cas, ce qu'elle ne change pas.
- **Règle amendée après la revue interne du 23 novembre 2026, 17:37 UTC (option A, 18:33)** : (1) la règle passe dans `runner.py` (`reserved_rows`, `superseded_rows`, `not_specified_reason`, `apply_row_rule`, `exit_code_rule_block`) et s'applique à **tous** les adaptateurs et rapports, `python -m harness` comme `runner.py --mode http|native` ; `generate_report` applique la règle, porte `exit_code_rule` et un bloc **`scope`** obligatoire ; la phrase « chaque rapport porte la règle » devient exacte. (2) **Liste blanche** des lignes qu'un implémenteur peut déclarer hors périmètre (`PERIMETER_DECLARABLE` : CT-R3-001, 002, 006, 007, 008) ; toute autre ligne est refusée (`ValueError`) : sans elle, deux chaînes suffisaient à sortir n'importe quelle ligne du code, et une sonde de cette revue a sorti CT-R0-005 sans que son contrôle tourne. Le mot « signé » est retiré : une déclaration est du texte en clair. (3) **Lignes remplacées lues, pas écrites en dur** : `superseded_by` de `vectors/*.yaml` (CT-R4-004 par 004a et 004b, RFC-4 v0.3 §5 ; CT-R4-014 à 016 par 004a/004b, §4). Une ligne remplacée garde une observation (PASS, FAIL, INCONCLUSIVE) ; une non-observation sur elle est `NOT_SPECIFIED`, la ligne qui la remplace porte le compte : la borne d'autorisation n'est plus comptée deux fois (CT-R4-004 et 004a). (4) **`CONFORMANT_ON_SPECIFIED_ROWS`** (décision du 23 novembre sur L4-6) quand rien n'est compté contre l'exécution mais que des lignes restent hors du compte ; jamais un `CONFORMANT` nu dans ce cas ; le bloc `scope` dit ce que le statut couvre. (5) `vectors/*.yaml` : `native: NOT_SPECIFIED` sur les 28 lignes RESERVED ou remplacées (était `IMPLEMENTATION_GAP`), énumération du schéma étendue, `vectors/dist/vectors.json` recompilé ; les textes `observed` sont inchangés. (6) Texte du workflow `tenir-gov-576-conformance.yml` corrigé (« code 0 : … sur les lignes spécifiées »).
- Mesuré après l'amendement, 5.7.6 publiée et candidat 5.7.7 (`c810ce3` ; sur l'état précédent `ec81756` le même port lisait **2 FAIL**, CT-R4-008 et CT-R5-004, « cannot pickle RLock » : le verrou ajouté au ledger en empêchait la copie, corrigé dans `c810ce3`) : **21 PASS, 0 FAIL, 0 INCONCLUSIVE, 3 N/A, 3 IMPLEMENTATION_GAP (CT-R4-004a, CT-R4-007, CT-R3-002), 0 ADAPTER_REQUIRED, 4 NOT_IN_PERIMETER, 29 NOT_SPECIFIED, 1 EXERCISED_BY_CHECK, code 2, `conformance_status` INCOMPLETE** (voir les rapports du dossier). Mode natif historique sur le noyau embarqué : les 28 lignes RESERVED ou remplacées passent d'IMPLEMENTATION_GAP à NOT_SPECIFIED ; les autres résultats ne changent pas.

### Note du 24 novembre 2026, 18:40 UTC — où sont passés les SHA du candidat cités ci-dessus

Les mesures ci-dessus nomment les états du candidat 5.7.7 de `tenir_governance` sur lesquels elles ont été
prises. Ces objets de commit ont été **remplacés** le 24 novembre 2026 à 18:40 UTC : les quinze commits du
candidat ont été rejoués sur `940864d` (main de `tenir_governance` après la fusion de la PR #144), et deux
messages de commit y ont été corrigés, qui attribuaient à un rôle une revue faite par un assistant. **Les
arbres sont inchangés** : chaque état rejoué a exactement le même contenu que l'état mesuré du même rang.

Les SHA cités ci-dessus ne sont pas réécrits : une mesure datée nomme l'objet sur lequel elle a été prise.
Voici la correspondance, pour qu'un lecteur retrouve l'état dans le dépôt rejoué :

| État mesuré, cité ci-dessus | Objet du même contenu après le rejeu |
|---|---|
| `1397154` | `335c4b3` |
| `1063807` | `7e0fc88` |
| `ec81756` | `babacb3` |
| `c810ce3` | `49fa20a` |

Les objets remplacés restent restaurables depuis le dossier de levée du HOLD, dossier
`e-decisions-23-11/historique/`. Aucun résultat de ce dépôt ne change, et le port n'est pas modifié par
cette note : seul ce fichier l'est.

### Note du 2 décembre 2026 — remise en état contre `main`

`main` (`ccfd817`, fusion de #93 : couche de propriétés, étape 1 de l'option C) est fusionnée dans cette
branche. Les quatre conflits (CHANGELOG.md, VECTORS.md, harness/__main__.py, tests/test_harness.py) sont
résolus comme dans la mesure en bac à sable du 29 novembre 2026, et la fiche EGP-13 compte REG-STATE-025.
Aucun vecteur, aucun attendu et aucune RFC ne change. Le candidat 5.7.7 de la PR #146 de `tenir_governance`
est désormais `38c198b` : il ne diffère de `ec00d98` que par un fichier de workflow
(`.github/workflows/raft-backend-tests.yml`), donc le code mesuré ci-dessus sous le nom `ec00d98` est le même.
Les mesures sur `ec00d98` ne sont pas reportées sur `38c198b` : elles restent attachées au SHA mesuré.

Le même jour, le point « glossaire » laissé ouvert dans la PR est fait : `harness/ports/tenir_gov.py` écrit
« BUD, named I8 in tenir_governance » pour l'invariant de budget (commentaires seulement, aucun code ne change),
et le glossaire passe en 1.0.1 (élément en attente fermé, PATCH selon sa règle R4) : ce fichier rejoint la liste
`allowed` de GL-INV-I8. Le renommage dans `tenir_governance` (GL-INV-BUD) reste en attente pour 5.8.0.

Puis, sur le GO de l'auteur du 2 décembre 2026 (19:44 UTC), le glossaire passe en 1.1.0 : un terme nouveau,
GL-OUTCOME-SCOPE, nomme les trois statuts de portée que ce harnais rapporte (NOT_SPECIFIED, NOT_IN_PERIMETER,
EXERCISED_BY_CHECK). Ce ne sont pas des résultats de test : aucun n'entre dans `conformance_status` ni dans le
code de sortie, et aucun n'est un PASS.
## Non publié

**Prérequis de COH-P15 (décision de l'auteur du 12 décembre 2026).** Dans `tools/fill_catalog_guarantees.py`, une configuration sans aucun dossier de capacité applicable valait `true` / `production-equivalent`. Elle vaut désormais `null`, non évaluée (règle D2 : pas de valeur favorable par défaut pour un axe non mesuré). Défaut latent : aujourd'hui, chacune des 42 configurations admissibles a au moins un dossier, et le catalogue publié ne change pas (42 `null`, testé). Sans cette règle, resserrer le rattachement de COH-P15 aurait déclaré 9 configurations démontrées sans preuve. Test : `tests/test_catalog_guarantee_rule.py`. COH-P15 reste FAIL : le resserrement reste à faire.

**COH-P08, option A (décision de l'auteur du 9 décembre 2026, 12:42 UTC).** Les preuves des deux profils de consensus et des treize dossiers de capacité sont liées à 5.4.3, 5.5.0, 5.6.0 ou 5.6.1, jamais à la cible déclarée (5.7.0, `47ef67e`). Elles sont désormais déclarées historiques : bloc `evidence_scope` dans `profiles/consensus-replicated.yaml` et `profiles/consensus-reference-single-host.yaml`, champ `evidence.target_applicability` (`NOT_ESTABLISHED_ON_TARGET`) dans `capabilities/v1.0.0/*.json`, généré par `tools/make_capabilities.py` sauf pour `raft-consensus-replication.json`, écrit à la main. Aucune preuve scellée n'est modifiée, aucune empreinte ne change, rien n'est promu, et `effective_guarantee_demonstrated` garde sa valeur, qui vaut pour 5.6.1. COH-P08 reste FAIL et inscrit au référentiel. Le harnais ne lit ni profils ni dossiers de capacité : aucun statut de ligne, code de sortie ni `conformance_status` ne change.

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
