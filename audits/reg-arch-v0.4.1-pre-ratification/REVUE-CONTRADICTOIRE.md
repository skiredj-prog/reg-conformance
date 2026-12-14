# Revue contradictoire du dossier de pré-ratification REG-ARCH v0.4.1 (CH-03)

**Statut : revue par IA, non indépendante, non revue par le propriétaire.** Elle est rédigée
par Claude (Anthropic), la famille d'IA qui a rédigé la candidate v0.4 et v0.4.1, les annexes
de ce répertoire et leurs tests. Elle cherche les failles du dossier ; elle ne vaut ni revue
indépendante, ni revue humaine, ni qualification de conformité. Rien n'est ratifié, fusionné
ni publié : `RATIFICATION_HOLD`, `NATIVE_REFINEMENT_HOLD`, `MERGE_HOLD`.

Elle répond en partie à la condition de sortie 5 de la directive PMO-REG-ARCH-DEC-2026-12-02
(« Un rapport de revue contradictoire. ») : la synthèse la classe PARTIEL (CS-5) et recommande
une revue indépendante avant toute ratification (CG-02).

## 1. Objet et méthode

**Objet.** Les annexes de ce répertoire et la synthèse `decisions-d01-d09.candidate.json`,
à la tête de la PR #96 au moment de la livraison. Un fichier ne peut pas citer le commit qui
le contient : le SHA exact figure dans le dossier hors dépôt et dans le corps de la PR. Base :
`main` à `ccfd817`, transcription de la candidate de sha256 `2e65722c…f846`.

**Méthode.**

1. Relecture des annexes contre leurs sources (candidate, directives, registre). Les tests
   vérifient chaque citation du dépôt à sa ligne ; une citation hors dépôt est épinglée par
   l'empreinte de la copie lue.
2. Les tests pris comme instrument à éprouver : qualification par 27 mutants connus
   (`mutants.py`, règle R-E) et défauts injectés, chacun devant faire échouer au moins un
   test : 20 dans l'ébauche de raffinement, 32 dans la synthèse, cette revue et le README.
   Les scripts d'injection et leurs sorties, liés au SHA, sont dans le dossier hors dépôt.
3. Deux revues d'IA reçues du fil RV-002 (CH-07) : la revue de D-05 (R-01 à R-16, sur
   `f6413f8`) et sa contre-lecture (N1 à N4, sur `8b7eb15`). Ce sont des revues d'IA, pas
   celles du propriétaire.
4. Un contre-modèle : la lecture du registre d'opérations de TENIR-Gov 5.7.6 (tag `v5.7.6`,
   `1881c90`), sans rien exécuter, a servi à éprouver la machine LC-04.

## 2. Constats corrigés pendant le chantier

Les preuves négatives sont conservées : un défaut trouvé dans un commit est corrigé par un
commit distinct, l'historique n'est pas réécrit, et les résultats de chaque commit restent
liés à ce commit. RC-04 fait exception : trouvé avant le commit du test, il n'a laissé
aucune trace dans l'historique.

| Constat | Ce qui était faux | Trouvé par | Corrigé dans |
|---|---|---|---|
| RC-01 | LC-02, LC-05, LC-06 et LC-09 n'avaient pas leurs transitions de création : un nouveau dossier pour un autre SHA ne pouvait pas être ouvert, et le test G02 affirmait ce défaut. | relecture du lot A | `64c089a` (machines 0.1.1, dont le journal le nomme « constat R-01 ») |
| RC-02 | Une création pouvait écraser une identité existante ; un appel mal formé de nouvelle tentative échouait après avoir écrit au journal. | relecture | `442db0c` (refus IDENTITY_ALREADY_EXISTS, test X13) |
| RC-03 | Des annexes déclaraient une version de base qui n'était plus celle testée. | relecture | `2ea3a30` (test S12) |
| RC-04 | Le mutant M18 a survécu à une première version du test B17, qui n'ouvrait pas la fenêtre entre contrôle et consommation : le test était trop faible. Cette version n'a jamais été commitée. | mutants | `442db0c` (B17 tel que commité) |
| RC-05 | D-01 0.1.0 reformulait les questions 1 et 2 de T01 §12.8 et plaçait la première au §12.4. | relecture | `f6413f8` (D-01 0.1.1) |
| RC-06 | Le contrat D-05 ne couvrait pas seize points relevés par la revue R-01 à R-16 (signature sur les champs signés, complétude, canal, portée de l'action dans le mandat, revérification à l'engagement, entre autres). | revue IA du fil RV-002 | `442db0c` (D-05 0.2.0) |
| RC-07 | D-05 0.2.0 renvoyait R-13 et D05-Q10 vers Q-D01-12 au lieu de Q-D01-14, et R-05 vers X11 au lieu de B07, B20 et X14. | relecture | `8b7eb15` (D-05 0.2.1, test B23, qui échoue sur 0.2.0) |
| RC-08 | Quatre failles de D-05 : racines de confiance non liées au mandat (N1), approbation non acceptée pouvant lier la tentative (N2), revérification sans relire la fenêtre courante du mandat (N3), contexte HOLD lu dans la demande (N4). | contre-lecture IA du fil RV-002 | `2ea3a30` (D-05 0.3.0, tests B24 à B27) |
| RC-09 | Le message de `5c994fb` disait toutes les portes INACTIVE ; G-Écart est activable sous les conditions de 025. | relecture | `9ca4429` (README ; le message d'origine reste tel quel) |
| RC-10 | D-09 0.1.0 datait du 5 décembre le contrôle de ses citations hors dépôt, produites le 6 décembre UTC. | relecture | `db82f20` (D-09 0.1.1) |
| RC-11 | Le README annonçait 81 tests, 14 mutants, les machines 0.1.1 et les étapes AV-01 à AV-08 de D-05. | relecture | commit de cette revue |
| RC-12 | La traçabilité 0.1.0 plaçait hors dépôt les déclarations de raffinement candidates (ligne 026) ; une ébauche, sans revendication, y est versionnée depuis `db82f20`. La synthèse reprenait la formule. Aucun statut ne change. | relecture | commit de cette revue (traçabilité 0.1.1) |
| RC-13 | La matrice D-01 ne couvrait pas les responsables que REG-ARCH-022 propose pour chaque interface externe (intégration, processus d'approbation, aval) : aucune ligne ne citait 022. | fil PTCode-01 (révision de T04, §15), vérifié par ce fil | `d00405a` (d01-mandats 0.1.4 : M-RA-31, Q-D01-15 ; test V05, qui échoue sur 0.1.3 ; traçabilité 0.1.2 ; synthèse 0.1.1) |

## 3. Objections ouvertes

Chaque objection dit ce qui pourrait être faux, ce que le dossier en dit aujourd'hui et ce qui
la trancherait. Aucune n'est levée par cette revue.

**OB-01. Circularité.** La même famille d'IA a écrit la candidate, les annexes, les tests et
cette revue. Une erreur commune traverse toutes les relectures sans être vue. Réponse du
dossier : CG-02 (revue indépendante recommandée), RK-01. À trancher par une revue humaine ou
par une IA d'une autre famille, sur la tête livrée. Le 9 décembre 2026, le propriétaire a
transmis des revues d'IA d'autres familles : elles reproduisent à `d00405a` les tests de modèle (143/143), les
27 mutants et les 20 oracles, et ne relèvent aucun défaut que le registre n'avait pas déjà. Ce
sont des revues d'IA : elles ne valent ni revue humaine indépendante ni levée de CG-02. Deux de
leurs constats restent des décisions du propriétaire (C-25, C-28). Elles observent aussi que le
DOCX de la candidate se régénère identique en texte, pas en octets ; ce fil ne l'a pas vérifié [I].

**OB-02. Les tests éprouvent la cohérence, pas la justesse.** Les 148 tests vérifient que
les annexes suivent leurs sources et se comportent comme leurs tests l'attendent. Ils ne
disent pas que les machines sont les bonnes. Les mutants ne couvrent que des défauts connus :
la lacune RG-10 de LC-04 (pas de refus explicite depuis HOLDING) est apparue à la lecture du
runtime, pas sous les 27 mutants. Réponse : RK-09 ; Q-RAF-04 figure dans ce qu'il faut
trancher avant de ratifier D-02 (L-03).

**OB-03. Dix-huit transitions ne peuvent pas passer tant que leurs critères manquent.** Sur 59 transitions, 24 sont
décidées par un contrat local ; 18 de ces contrats ont des critères ABSENT et refusent
toujours : en catégorie (a) tant qu'aucune autorité n'est désignée, en (c) ensuite (X-07),
avec dans les deux cas une tentative G-Écart. Parmi elles : le retrait LC-01.T05, les
décisions du guichet LC-06.T02 à LC-06.T05, la clôture d'un Écart LC-08.T06. C'est voulu
(DEC-03 : un critère absent ne passe pas), mais ratifier D-02 ratifierait aussi ce blocage
tant que les critères manquent. Réponse : C-37, X-07, X-08 ; L-03 et L-04.

**OB-04. Les contrats locaux sont versionnés en bloc et incomplets au regard de 007.** Un
contrat local est identifié par l'identifiant de sa transition et la version du fichier
entier (X-01) : modifier un contrat change la version de tous. Il porte un statut de
critères, une autorité et, pour 6 des 24, des vérifications nommées ; il ne porte ni Entrées,
ni Trace, ni Frontière explicites, que 007 exige d'une porte. Réponse : option B proposée
(DP-05) ; l'option A amenderait le catalogue. À trancher avec D-02.

**OB-05. Catégories de refus inférées.** Certaines catégories (a, b, c ou ordinaire) sont
des lectures littérales marquées [I] (X-10), par exemple RULES_SNAPSHOT_MISSING en (b). Une
catégorie fausse change le déclenchement de G-Écart. Réponse : X-10, DP-02.

**OB-06. La mise en attente lue comme une acceptation.** Les annexes enregistrent une
disposition HOLD comme l'acceptation de la transition EVALUATING → HOLDING (X-05, option iii
de C-14), lecture absente du texte : un lecteur peut y voir l'acceptation de l'opération.
Réponse : DP-03 ; l'option (i) amenderait 012.

**OB-07. Aucune horloge.** Le modèle reçoit l'instant comme donnée : les comparaisons de
fenêtres sont testées, la source du temps ne l'est pas (TM-03 de D-08). Aucune propriété de
délai (latence, délais du guichet, échéances) n'est éprouvée. Réponse : HC-HORLOGE reste
une hypothèse [I] ; la latence D-04 (L-07) et le guichet D-03, dont les délais GR-08 (L-05),
sont différés.

**OB-08. Rien ne suit un refus de G-Écart.** Si G-Écart refuse (manifeste actif absent,
causalité absente, collision divergente), le refus structurel source reste au journal sans
objet LC-08 : le dossier ne dit pas quelle suite gouvernée le reprend. [I] La candidate ne la
définit pas non plus. À verser au registre si le propriétaire le juge utile.

**OB-09. Couverture mince.** Dix clauses n'ont qu'un test de modèle (001, 009, 011, 012,
013, 015, 016, 019, 024, 027) ; 017 et 026 n'en ont aucun, NOT_APPLICABLE justifié.
Les tests T-01 à T-13 du §12 ne sont pas implémentés. Réponse : CS-4, limites déclarées.

**OB-10. « 26 clauses PASS » se lit mal.** Au niveau modèle, 26 clauses sur 28 passent ;
la phrase, sortie de son contexte, se lit comme une conformité. Réponse : RK-02 ; chaque
rapport rappelle que le niveau natif reste CANNOT_EVALUATE pour les 28 clauses.

**OB-11. Empreinte de collision sans JCS.** La fonction `g_ecart` des oracles de la
candidate (`test_contract_oracles.py`, l.75) calcule l'empreinte de collision par un
`json.dumps` trié, pas par la forme JCS qu'exige 025 (l.542). Le modèle appelle cette
fonction sans la modifier : il en hérite. Réponse : C-21, TM-12, Q-D08-05.

**OB-12. Les écarts lus dans TENIR-Gov ne sont pas des défauts constatés.** RG-03 (un
UNKNOWN issu d'ESCALATED reste réconciliable en CONFIRMED), RG-05 (DISPATCHING recouvre
« réclamé » et « engagé ») et RG-12 (mark_unknown ne contrôle pas l'état source) sont des
chemins permis par le code lu, non exécutés. Les présenter comme défauts serait une
affirmation nouvelle. Réponse : RK-07 ; Q-RAF-03 demande au propriétaire s'il faut transmettre
RG-03 et RG-12 comme questions à l'équipe TENIR-Gov, et Q-RAF-02 couvre RG-05.

**OB-13. La synthèse elle-même.**
- La règle qui fait d'une entrée du registre une décision préalable (DP) est la mienne : le
  registre doit lier lui-même l'entrée à une ratification, à un amendement ou à une double
  lecture. Une règle plus large ferait entrer C-17, C-18 et C-37 dans les préalables du corps.
- Proposer RATIFIER pour huit entrées avant toute revue indépendante peut se lire comme une
  invitation à ratifier tout de suite. La synthèse ne demande aucune ratification (CG-01) et
  rappelle qu'une décision ouverte n'est pas approuvée par défaut.
- Exclure le §16 du périmètre normatif est une lecture : il est placé avant la fin du corps
  normatif (l.572).
- Ratifier D-02 suppose de trancher 24 points d'abord (L-03) : le volume peut pousser à les
  confirmer en bloc, ce que RK-03 décrit.

**OB-14. Pièces hors dépôt.** Les directives, le banc Capture Boundary, les dossiers RV-002
et RV-003 et les copies de TENIR-Gov ne sont contrôlés que par empreinte ; leur conservation
n'est gouvernée par aucune politique. Réponse : RK-05 ; T-03 de D-07.

## 4. Ce que cette revue établit, et ce qu'elle n'établit pas

Elle établit que les constats RC-01 à RC-13 ont été corrigés dans les commits cités, et que
les objections OB-01 à OB-14 sont consignées avec la pièce du dossier qui y répond ou les
laisse ouvertes.

Elle n'établit pas :

- l'indépendance de la revue (OB-01) ni l'accord du propriétaire ;
- la justesse des machines, des contrats ou de la candidate ;
- la conformité d'une implémentation, TENIR-Gov ou autre ;
- l'absence d'autres défauts : une revue trouve des failles, elle ne prouve pas qu'il n'y en
  a plus.

## 5. Ce qu'une revue indépendante devrait examiner d'abord

1. Les machines LC-04 (exécution) et LC-06 (guichet), confrontées à la candidate, aux
   transitions bloquées d'OB-03 et à la lacune RG-10.
2. Les six décisions préalables DP-01 à DP-06 et la règle qui les choisit (OB-13).
3. Les 77 champs PROPOSED des contrats de portes et les catégories de refus marquées [I]
   (OB-05).
4. Le contrat D-05 face aux hypothèses HC-SIG à HC-TEMOIN de D-08.
5. L'ébauche de raffinement LC-04 → TENIR-Gov 5.7.6 : appariement des 16 transitions et des
   36 appels, et les lectures RG-03, RG-05 et RG-12.
