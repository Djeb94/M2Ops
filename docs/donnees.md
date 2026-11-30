# Dictionnaire de données — La gazette

Version du 30/11/2026 (TD 3). Couvre le stockage brut et la table `sources`.

## 1. Stockage brut : `articles_bruts/`

**Format** : un fichier JSON par article, `articles_bruts/<source>/<id>.json`.
**Écriture** : idempotente. Le fichier est créé en mode exclusif ; s'il existe déjà, l'article est ignoré. Deux passages de suite ne créent aucun doublon (`tests/test_brut.py`, preuve : `docs/preuves/td3_passage_idempotent.txt`).
**Versionnement** : hors Git (`.gitignore`) et hors image Docker (`.dockerignore`). Monté en volume dans le conteneur `app`.

| Champ | Type | Exemple | Origine | Règle |
|---|---|---|---|---|
| `id` | texte (16 car.) | `0d602598f674e05a` | calculé | 16 premiers caractères du SHA-256 de `source\|lien`. Clé naturelle de l'article. |
| `source` | texte | `lemonde` | `sources.csv` (slug) | identique au nom du sous-dossier |
| `lien` | texte (URL) | `https://www.lemonde.fr/pixels/article/...` | `<link>` du flux | URL de l'article chez l'éditeur |
| `titre` | texte | `Ce que l'on sait de la panne d'Outlook…` | `<title>` | balises HTML retirées, espaces de bord retirés |
| `resume` | texte | `Plusieurs services de Microsoft…` | `<description>` / `summary` | extrait fourni par l'éditeur, HTML retiré ; jamais le texte intégral |
| `publie_le` | date ISO 8601, UTC | `2026-11-13T10:42:43+00:00` | `<pubDate>` / `updated` | convertie en UTC ; `null` si absente |
| `recupere_le` | date ISO 8601, UTC | `2026-11-30T09:58:37+00:00` | horloge du collecteur | heure de la première écriture |
| `rubrique` | texte ou `null` | `pixels`, `International` | `<category>`, sinon 1er segment non numérique de l'URL | `null` si aucune des deux |
| `payload` | objet JSON | — | entrée feedparser complète | sans les clés `media_*`, `content*`, `links`, `image*`, `author*` (bornage : ni images, ni texte intégral, ni noms de personnes) |

**Limites connues**
- Un article republié avec un titre corrigé mais le même lien est ignoré : le brut garde la première version reçue.
- `id` tronqué à 16 caractères : risque de collision négligeable à notre volume (quelques centaines d'articles par jour).
- Le `resume` peut contenir des espaces insécables (`\xa0`) : à normaliser au TD 4.

## 2. Table `sources` (PostgreSQL)

**Rôle** : référentiel des sources et état de leur collecte. Créée par migration versionnée.
**À compléter par Gaël** : outil de migration, nom du fichier de migration, valeurs par défaut.

| Colonne | Type | Rôle |
|---|---|---|
| `nom` | texte | identifiant de la source (slug) |
| `type` | texte | `PQN` ou `PQR` |
| `url_flux` | texte | adresse du flux RSS |
| `actif` | booléen | `false` = source en sommeil, ignorée par le collecteur |
| `derniere_reussite` | horodatage UTC | dernière collecte réussie |
| `echecs_consecutifs` | entier | remis à 0 à chaque réussite ; à 3, la source passe en sommeil |
| `etag` | texte | dernier `ETag` reçu, renvoyé en `If-None-Match` |
| `last_modified` | texte | dernier `Last-Modified` reçu, renvoyé en `If-Modified-Since` |

## 3. Journal de collecte

Une ligne par source et par passage, dans les journaux Prefect :
`source=<slug> recus=<n> ecrits=<n> ignores=<n> duree_s=<s>`
