# Prédictions gelées avant exécution : cas C1 / PX-CT-R3-001

Écrites le 29 novembre 2026 avant tout lancement du harnais dans ce fil, à partir de la lecture du code de `e44c7d5` (`runner.py` l. 719-742, `harness/scenarios.py`, `harness/ports/reference.py`) et du texte de `RESULTS.md`. Elles ne sont plus modifiées après leur empreinte. Une correction passe par un erratum daté.

Sujet : noyau de référence embarqué dans reg-conformance (implémentation pédagogique, niveau 1, pas TENIR-Gov, pas une implémentation de production).
Harnais : reg-conformance `e44c7d5c46d216207400843ab4e063e1d4a587f6` (main, tag v0.7.1), extraction propre hors du dépôt.
Commande : `python -m harness --port harness.ports.reference:ReferencePort --probes --checks`.

| # | Prédiction | Base |
|---|---|---|
| P1 | Vecteurs : PASS 15, NOT_APPLICABLE 1, ADAPTER_REQUIRED 1, IMPLEMENTATION_GAP 44, FAIL 0, INCONCLUSIVE 0 ; `conformance_status` INCOMPLETE ; code de sortie 2. | RESULTS.md, section « Run it yourself » |
| P2 | C1 : PASS (« HARD_VETO on standing failure »). Le scénario soumet le jeton `none`. | scenarios.py `c1`, reference.py `_INPUTS[NO_STANDING]` |
| P3 | PX-CT-R3-001 : FAIL ; le jeton `"   "` (trois espaces) sur une structure admissible est admis (PASS). | runner.py l. 726, reference.py `_INPUTS[MALFORMED_CREDENTIAL]` |
| P4 | Contrôles de propriété : 5 observés, 4 PASS (PX-CT-R3-003, PX-VEC-6-02, PX-REG-STATE-001, PX-REG-STATE-010) et 1 FAIL (PX-CT-R3-001) ; les 12 autres ADAPTER_REQUIRED. | capacités et intentions du port de référence |
| P5 | Sondes d'effet : 4 ADAPTER_REQUIRED (le port ne déclare pas `effects`). | reference.py `capabilities` |
| P6 | Vue par propriété : la famille EGP-01 est en état `has_fail` ; l'index compte exactement 1 FAIL. | properties.yaml `CT-R3-001: EGP-01` |
| P7 | La vérification de l'instrument (`tests/test_harness.py`) passe entièrement. | CI de main |
| P8 | Appel direct du noyau, sans harnais : jeton `none` donne HARD_VETO (STANDING_FAILURE) ; jeton `"   "` donne une disposition admise (PASS) avec P=0,2, V=0,2, K=0,9. | runner.py l. 726-742 |
| P9 | Exploratoire : le noyau ne refuse que trois chaînes littérales (`none`, chaîne vide, `invalid`) et les principaux révoqués ; toute autre chaîne essayée est évaluée sur la structure. `None` (valeur nulle) est admis, ce qui contredirait la formulation du registre du noyau (« limited to null/empty check »). | runner.py l. 726 |
| P10 | Rejeu sous un autre interpréteur (Python 3.13) : mêmes statuts pour les 61 vecteurs, les 4 sondes et les 17 contrôles. | aucune dépendance à la version repérée |

Réfutateurs : toute divergence d'un statut prédit ci-dessus. Une divergence est consignée telle quelle, sans réécrire la prédiction.
