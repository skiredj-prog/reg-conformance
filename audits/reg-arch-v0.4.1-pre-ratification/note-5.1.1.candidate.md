# Note 5.1.1 : formulation finale proposée (candidate)

**Statut : CANDIDATE, non adoptée.** Ce texte répond à DEC-10 de la directive
PMO-REG-ARCH-DEC-2026-12-02 (« formulation finale de la note 5.1.1, à soumettre pour adoption
distincte »). Il ne modifie ni la candidate figée, ni la proposition v0.1
(`specs/reg-arch/v0.1/amendments/note-5.1.1-two-kernel.md`), ni le registre. Son adoption est une
décision distincte du propriétaire. Rédigé par une IA ; non revu par un humain.

**Emplacement visé :** REG-ARCH v0.4.1, §5.1, après REG-ARCH-007 et avant §5.2 (lignes 203 à 219
de la transcription). La proposition v0.1 visait le même emplacement dans la v0.1.

## Texte proposé

<!-- partie-lecture:debut -->
**Note 5.1.1 : neutralité d'implémentation des portes.**

REG-ARCH-007 exige des portes de contrôle explicites et des décisions traçables. Il n'impose
aucune architecture interne : ni nombre de composants, ni composition de mécanismes
d'évaluation, ni technologie.

Une implémentation satisfait REG-ARCH-007 par les éléments observables de chaque porte (identité,
entrées, demande, conditions, autorité, refus, effets, trace, frontière), quelle que soit sa
structure interne.

La structure d'une implémentation ne permet pas de présumer qu'elle réalise une garantie de
REG-ARCH. Une telle revendication exige la déclaration de raffinement de REG-ARCH-026.
<!-- partie-lecture:fin -->

<!-- exemple:debut -->
*Exemple (informatif).* TENIR-Gov compose deux noyaux, un scoring continu et une membrane
d'invariants discrets, comme choix d'implémentation. Une architecture alternative peut satisfaire
les mêmes contrats sans reproduire cette structure interne. Cet exemple ne vaut ni constat de
conformité de TENIR-Gov, ni nomination d'une autorité.
<!-- exemple:fin -->

## Écarts par rapport à la position recommandée de DEC-10

Le propriétaire tranche chacun de ces trois points.

1. **TENIR-Gov passe dans un exemple informatif.** DEC-10 place la phrase sur TENIR-Gov dans la
   position elle-même. La proposition la sort de la partie de lecture : un nom de produit dans le
   corps d'une norme se lirait comme une référence privilégiée. REG-ARCH-026 dit déjà
   qu'« aucune implémentation particulière » n'est présumée (ligne 552).
2. **Une phrase est ajoutée sur le raffinement.** DEC-10 ne la contient pas. Elle empêche de lire
   l'exemple comme un constat de conformité. La note de `tenir_governance` dit aujourd'hui
   « conforme à REG-ARCH-007 » sans déclaration de raffinement (registre des contradictions,
   C-25).
3. **Le texte dit « noyaux ».** DEC-10 emploie ce mot ; la proposition v0.1 disait « deux-kernel ».

## Différences avec la proposition v0.1

- La cible passe de la v0.1 à la v0.4.1. La v0.1 a été remplacée par la v0.4 (registre, ligne 20).
- La proposition v0.1 disait « vise à produire » et renvoyait la conformité effective à « la
  vérification du contrat complet de la porte et des preuves associées ». La formulation finale
  renvoie au mécanisme qui existe désormais pour cela : la déclaration de raffinement de 026.
- La liste « une porte unique, trois composants ou un autre mécanisme » devient une règle
  générale : aucune architecture interne n'est imposée.
- Les garde-fous de la v0.1 sont gardés dans l'exemple : ni constat de conformité, ni nomination.

## Effets d'une adoption

- La ligne 83 de la liste « avant toute ratification » du registre peut être cochée.
- La note `REG-ARCH_Note_2-Kernel.md` de `tenir_governance` devra être alignée par une décision
  distincte dans ce dépôt (C-25).
- Les annexes candidates ne changent pas. Les contrats de portes ne décrivent que des éléments
  observables et ne supposent aucune structure interne.

## Sources

| Clé | Source | Ligne | Citation |
|---|---|---|---|
| DEC10-1 | Directive PMO-REG-ARCH-DEC-2026-12-02, copie sha256 fde33b87…cdb92 | 154 | REG-ARCH exige des portes de contrôle explicites et des décisions traçables. Il n'impose pas une architecture à deux noyaux. |
| DEC10-2 | idem | 156 | TENIR-Gov utilise deux noyaux composés — scoring continu et membrane d'invariants discrets — comme choix d'implémentation. |
| DEC10-3 | idem | 158 | Une architecture alternative peut satisfaire les mêmes contrats sans reproduire cette structure interne. |
| RA-007 | specs/reg-arch/v0.4.1-candidate/REG-ARCH.md | 203 | **REG-ARCH-007 —** Porte explicite. Toute porte DOIT définir : |
| RA-026 | specs/reg-arch/v0.4.1-candidate/REG-ARCH.md | 552 | aucune identité de composants et aucune implémentation particulière ne sont présumées. |
| N511-3 | specs/reg-arch/v0.1/amendments/note-5.1.1-two-kernel.md | 3 | **Document visé :** REG-ARCH v0.1 · §5.1, après REG-ARCH-007 et avant §5.2. |
| N511-10 | specs/reg-arch/v0.1/amendments/note-5.1.1-two-kernel.md | 10 | Cette composition **vise à produire** des décisions de passage répondant à REG-ARCH-007. |
| N511-16 | specs/reg-arch/v0.1/amendments/note-5.1.1-two-kernel.md | 16 | Ne vaut pas constat de conformité de TENIR-Gov, ni nomination de l’autorité d’admission. |
| REG-20 | specs/reg-arch/README.md | 20 | La préface de la v0.4 déclare que celle-ci s'y substitue. |
| REG-83 | specs/reg-arch/README.md | 83 | Adopter ou écarter la note 5.1.1 (deux kernels). |
| TG-NOTE | tenir_governance@1881c90 (v5.7.6), REG-ARCH_Note_2-Kernel.md, sha256 8cb90275… | 5 | Cette composition produit une porte unique avec refus explicite, conforme à REG-ARCH-007. |
