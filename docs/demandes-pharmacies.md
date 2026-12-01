# Demandes de disponibilité aux pharmacies

**Statut : en préparation.** Le moteur et ses règles sont écrits et testés (`supabase/demandes.sql`). Il manque l'inscription des pharmacies, le service d'envoi et l'hébergement adapté.

## Le problème

Quand un médicament est en rupture ou en tension, le patient fait le tour des pharmacies, ou les appelle une par une. Les stocks des pharmacies ne sont pas publics, et ne doivent pas l'être.

## La solution : une seule demande, plusieurs réponses

1. Le patient, connecté, demande un médicament **en rupture ou en tension** (liste officielle de l'ANSM).
2. Le moteur transmet la demande aux **pharmacies partenaires** les plus proches (5 au maximum, dans un rayon choisi).
3. Chaque pharmacie reçoit **un message** (e-mail ou SMS) avec trois boutons : **disponible**, **commandable pour le…**, **non**. Un clic suffit, sans compte.
4. Le patient reçoit les réponses, datées. Il sait où aller, et quand, sans un seul appel.

## Pourquoi on ne spamme pas les pharmacies

Les règles sont appliquées **dans la base de données**, pas seulement dans le site. Elles ne peuvent donc pas être contournées.

| Règle | Effet |
| --- | --- |
| Médicaments en rupture ou en tension uniquement | Pas de demandes pour des médicaments disponibles partout |
| 3 demandes par jour, 10 par semaine et par patient ; une seule demande en cours par médicament | Pas d'abus d'un même compte |
| 5 pharmacies au maximum par demande | Charge limitée pour chaque quartier |
| Une réponse vaut 4 heures pour **tous** les patients | Une pharmacie qui a répondu n'est plus sollicitée |
| Demandes identiques regroupées | La pharmacie reçoit « 4 patients cherchent ce médicament », pas 4 messages |
| Patient rattaché au message en attente | Pas de relance tant que la pharmacie n'a pas répondu (4 heures) |
| Plafond quotidien choisi par la pharmacie, suspension en un clic | La pharmacie garde le contrôle |

Test réalisé : 4 patients qui cherchent le même médicament au même endroit, soit **5 messages au total, un par pharmacie**, et aucun message supplémentaire à l'arrivée du 4e patient.

## Pourquoi c'est compatible avec l'interdiction de publier les stocks

- Aucun stock n'est collecté ni affiché.
- On transmet la **réponse ponctuelle** d'une pharmacie à une **question précise** posée par un patient, avec sa date et son heure.
- La réponse n'est visible que par les patients qui ont posé la question, pendant 4 heures.
- Les pharmacies **s'inscrivent volontairement** et peuvent se désinscrire à tout moment.
- C'est le patient qui pose la question, comme s'il appelait : le site ne fait pas de publicité pour une pharmacie.

## Ce qui reste à faire avant le lancement

| Étape | Pourquoi |
| --- | --- |
| Inscription des pharmacies (opt-in) | Le répertoire public FINESS ne contient aucun e-mail : on ne peut contacter que des pharmacies qui l'acceptent |
| Service d'envoi (e-mail transactionnel, SMS) | Expédier les messages créés par le moteur |
| Hébergement certifié HDS | Un compte patient associé à un médicament demandé peut révéler une maladie : ce sont des données de santé |
| Analyse d'impact (AIPD) et validation juridique | Obligatoire pour des données de santé, et pour sécuriser le cadre avec l'Ordre des pharmaciens |
| Pilote avec 5 à 10 pharmacies d'un quartier | Mesurer le délai de réponse réel et ajuster les règles |

## Évolution possible

Ouvrir la demande à **tous les médicaments**, avec des règles plus strictes (par exemple, après deux pharmacies déjà essayées sans succès), une fois le pilote validé.
