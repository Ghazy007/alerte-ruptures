# Trouver un médecin traitant : la solution

## Ce qui existe déjà sur le site

1. **La carte** de 762 maisons de santé, centres de santé et CPTS.
2. **La liste d'appels intelligente** : les structures les plus prometteuses d'abord, quoi dire au téléphone, le suivi des appels.
3. **Les signalements entre patients** : chaque résultat d'appel aide les suivants, pendant 60 jours.

Ces outils aident à chercher. Mais le problème de fond reste entier : **le patient ne sait pas qui a de la place, et le médecin qui a de la place ne sait pas qui en a besoin.**

## La solution : la file d'attente territoriale (en préparation)

Le même principe que pour les pharmacies : **la demande vient au professionnel, au lieu que le patient fasse le tour.**

1. **Le patient dépose sa demande une seule fois** : sa zone et son profil (adulte, enfant, plus de 70 ans). Aucune information médicale.
2. **Chaque structure ou CPTS partenaire reçoit un récapitulatif hebdomadaire anonyme** : « 14 personnes cherchent un médecin traitant à moins de 2 km de chez vous, dont 3 enfants et 4 personnes de plus de 70 ans. »
3. **Quand un médecin a des places, la structure le déclare en un clic** : « nous pouvons accueillir 5 patients ».
4. **Le site prévient les 5 premiers patients**, par ordre de priorité (les profils prioritaires définis par la CPTS, puis l'ancienneté de la demande), avec les coordonnées de la structure.
5. **Le patient confirme sous 48 heures**, sinon la place passe au suivant.

## Pourquoi c'est réaliste

- **Les CPTS en ont besoin** : faciliter l'accès à un médecin traitant fait partie de leurs missions, et l'Assurance maladie suit leurs résultats sur ce point.
- **Peu d'effort pour les médecins** : un récapitulatif par semaine et un clic, au lieu de dizaines d'appels de patients au secrétariat.
- **Équitable** : un ordre transparent (priorité, puis ancienneté), au lieu du « premier qui tombe sur le bon créneau d'appel ».
- **Peu de données** : ni diagnostic, ni nom transmis tant que le patient n'a pas accepté une place.

## Ce qui reste à faire

| Étape | Pourquoi |
| --- | --- |
| 2 ou 3 CPTS pilotes | Valider le récapitulatif hebdomadaire et le délai de réponse |
| Comptes patients et hébergement adapté | Une demande de médecin traitant liée à une personne est une donnée personnelle ; selon les informations demandées, un hébergement certifié HDS peut être nécessaire |
| Vérification des structures (Pro Santé Connect) | Seule une vraie structure de santé peut déclarer des places |
| Validation juridique | Règles de priorité et information des patients |

## L'ordre de déploiement

1. Aujourd'hui : carte, liste d'appels, signalements entre patients (en ligne).
2. Ensuite : activation du partage des signalements (Supabase).
3. Puis : pilote de la file d'attente territoriale avec une CPTS.
