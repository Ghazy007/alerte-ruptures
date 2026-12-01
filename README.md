# Accès Santé IDF

[![Tests](https://github.com/Ghazy007/alerte-ruptures/actions/workflows/tests.yml/badge.svg)](https://github.com/Ghazy007/alerte-ruptures/actions/workflows/tests.yml)
[![Collecte ANSM](https://github.com/Ghazy007/alerte-ruptures/actions/workflows/collecte.yml/badge.svg)](https://github.com/Ghazy007/alerte-ruptures/actions/workflows/collecte.yml)

**Site en ligne : https://ghazy007.github.io/alerte-ruptures/**

Accès Santé IDF rassemble en un seul endroit deux informations dont les patients ont besoin et qu'ils trouvent difficilement :

1. **Mon médicament est-il disponible ?** Le statut officiel de chaque médicament signalé par l'ANSM (rupture, tension, remise à disposition), avec une recherche instantanée.
2. **Où trouver un médecin traitant ?** Une carte des maisons de santé, centres de santé et CPTS d'Île-de-France, et les démarches dans l'ordre.

Un tableau de bord analyse en plus l'historique des ruptures déclarées depuis 2014.

## Le problème

| Constat | Chiffre | Source |
| --- | --- | --- |
| Assurés sans médecin traitant (2025) | 6,3 millions | Cour des comptes, via vie-publique.fr |
| Déclarations de ruptures ou risques de rupture | 436 en 2014, 4 925 en 2023 | ANSM, data.ansm |
| Français touchés par une pénurie en 12 mois | 1 sur 10 | Baromètre France Assos Santé 2026 |

Les données existent, mais elles sont dispersées : un tableau de 300 lignes sur le site de l'ANSM, des fichiers Excel annuels, un répertoire FINESS de 16 000 établissements.

## Fonctionnalités

- **Médicaments** : recherche tolérante (accents, majuscules, molécule), filtres par statut, lien vers la fiche ANSM et ses alternatives officielles.
- **Ma recherche de médecin traitant** : le site prépare une liste d'appels priorisée (structures signalées comme acceptant de nouveaux patients d'abord, puis par distance), donne quoi dire au téléphone, enregistre le résultat de chaque appel et oriente vers la CPTS puis la CPAM si rien n'aboutit.
- **Signalements collaboratifs** : chaque résultat d'appel (accepte, liste d'attente, n'accepte pas) peut être partagé anonymement et apparaît sur la carte pendant 60 jours. Base Supabase (PostgreSQL) avec sécurité au niveau des lignes : le public peut ajouter, jamais lire la table brute ; le site lit une vue agrégée. Sans configuration, le site fonctionne en mode local.
- **Où trouver mon médicament ?** : pour un médicament en rupture ou en tension, les 5 pharmacies les plus proches parmi les 3 380 d'Île-de-France, avec appel direct et la question à poser.
- **Médecin traitant** : carte de 762 structures (maisons de santé, centres de santé hors dentaire et ophtalmologie, CPTS), recherche par ville ou code postal, géolocalisation, structures les plus proches avec téléphone et itinéraire, guide des démarches.
- **Tableau de bord** : évolution annuelle des déclarations, causes, classes thérapeutiques, mesures prises par l'ANSM, médicaments les plus souvent déclarés.
- **Compréhensible par tous** : « comment ça marche » en 3 étapes, explication de chaque statut, « que faire » sur chaque fiche, guide en cas de rupture, conduite à tenir le soir et le week-end.
- **Mes médicaments suivis** : un clic sur ☆ Suivre, et le site signale les changements de statut à la visite suivante. Les données restent dans le navigateur (localStorage), sans compte.
- **Application installable (PWA)** : ajout à l'écran d'accueil, fonctionnement hors connexion grâce à un service worker « réseau d'abord ».
- **Mise à jour automatique** : collecte toutes les 3 heures, analyse historique chaque semaine, sans serveur à maintenir.

### Services en préparation

| Service | Ce qui manque pour le lancer |
| --- | --- |
| Notification de retour d'un médicament | Un service d'envoi de notifications web |
| Demande de disponibilité aux pharmacies (moteur anti-spam testé, `supabase/demandes.sql`) | Pharmacies inscrites, service d'envoi, hébergement HDS — voir [docs/demandes-pharmacies.md](docs/demandes-pharmacies.md) |
| File d'attente territoriale pour le médecin traitant | CPTS pilotes — voir [docs/medecin-traitant.md](docs/medecin-traitant.md) |
| Partage des signalements entre patients | Créer le projet Supabase (voir `supabase/GUIDE.md`) |
| Espace professionnels (déclaration des places) | Vérification d'identité des professionnels (Pro Santé Connect) |
| Stock en pharmacie près de chez soi | Accord avec des pharmacies ou un fournisseur de données |
| Espace CPTS | CPTS pilotes et hébergement certifié HDS |
| Toute la France | Intégration du répertoire FINESS national |
| Version « facile à lire » | Rédaction et tests avec des utilisateurs |

## Architecture

```mermaid
flowchart LR
    subgraph Sources publiques
        A[Page ruptures ANSM]
        B[data.ansm<br/>historique xlsx]
        C[FINESS<br/>open data IDF]
    end
    subgraph GitHub Actions
        D[alerte_ruptures.py<br/>toutes les 3 h]
        E[structures.py<br/>toutes les 3 h]
        F[analyse_historique.py<br/>chaque semaine]
        T[Tests pytest<br/>à chaque push]
    end
    A --> D --> G[(ruptures.json<br/>ruptures.db)]
    C --> E --> H[(structures.json)]
    B --> F --> I[(historique.json)]
    G & H & I --> J[GitHub Pages<br/>index.html]
    J --> K[Navigateur du patient]
```

### Choix techniques

| Choix | Pourquoi |
| --- | --- |
| Site statique + fichiers JSON | Aucun serveur à maintenir ni à sécuriser, hébergement gratuit, très rapide. |
| GitHub Actions comme planificateur | Exécution programmée gratuite, historique des exécutions consultable, secrets gérés. |
| SQLite pour l'historique des statuts | Une base fichier suffit pour quelques centaines de médicaments et garde la trace de chaque changement. |
| Aucune donnée personnelle | Le site n'a pas de compte ni de formulaire : aucune donnée de santé liée à une personne n'est collectée. La géolocalisation reste dans le navigateur. |
| Leaflet + OpenStreetMap, Chart.js | Bibliothèques libres, légères et largement utilisées. |

## Lancer le projet en local

```bash
pip install -r requirements.txt
python alerte_ruptures.py        # ruptures.json + ruptures.db
python structures.py             # structures.json
python analyse_historique.py     # historique.json
python -m http.server 8000       # puis http://localhost:8000
```

Tests :

```bash
pip install pytest
pytest -v
```

## Cadre juridique et données

- Les signalements portent sur des **structures** (numéro FINESS), jamais sur un médecin nommé : pas de nom, pas de note, pas de texte libre.
- Aucune donnée personnelle du patient : résultat, condition éventuelle, date, identifiant aléatoire de l'appareil (anti-doublon).
- Affichage limité à 60 jours, conservation 12 mois, modération possible, procédure de correction pour les structures.
- Pages [mentions légales](mentions-legales.html) et [confidentialité](confidentialite.html).
- À faire valider par un juriste avant une ouverture large au public.

## Collaborations

- **Affiche à imprimer** avec QR code pour pharmacies et maisons de santé (`affiche.html`).
- En préparation : CPTS pilotes, associations de patients.

## Limites connues

- L'ANSM ne publie que les médicaments d'intérêt thérapeutique majeur : une rupture locale dans une pharmacie n'apparaît pas.
- Le répertoire FINESS ne dit pas si une structure accepte de nouveaux patients ; le site oriente vers les structures, il ne garantit pas une place.
- Le filtrage des centres de santé spécialisés (dentaire, ophtalmologie) se fait d'après leur nom.
- L'historique détaillé de l'ANSM est publié une fois par an.

## Prochaines étapes

- Signalement collaboratif « ce médecin accepte de nouveaux patients », avec modération.
- Alerte de retour d'un médicament (notifications web) et application installable (PWA).
- Extension à d'autres régions.

## Avertissement

Ce site n'est pas un conseil médical. En cas de rupture, ne modifiez jamais un traitement sans l'avis d'un médecin ou d'un pharmacien. Projet étudiant indépendant, sans lien avec l'ANSM, l'ARS ou l'Assurance maladie.

## Sources

- ANSM, [disponibilité des produits de santé](https://ansm.sante.fr/disponibilites-des-produits-de-sante/medicaments)
- ANSM, [data.ansm](https://data.ansm.sante.fr/)
- Région Île-de-France, [répertoire FINESS](https://data.iledefrance.fr/explore/dataset/finess/)
