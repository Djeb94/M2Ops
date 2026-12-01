# Dictionnaire de données — La gazette

Version du 01/12/2026 (TD 4). Couvre le stockage brut, la table `sources` et le contrat
des tables `articles_propres` et `rejets`.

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

**Rôle** : référentiel des sources (configuration) et état de leur collecte (mesuré).
**Création** : migration SQL versionnée `migrations/001_sources.sql`, appliquée par
`python -m gazette.migrer` au démarrage du conteneur `app`. Les migrations déjà passées sont
notées dans la table `schema_migrations` (nom du fichier, date) : relancer ne refait rien.
**Alimentation** : à chaque passage, `sources.csv` est recopié dans la table (colonnes de
configuration seulement) ; le collecteur met à jour les colonnes d'état.

| Colonne | Type SQL | Défaut | Nature | Rôle |
|---|---|---|---|---|
| `slug` | `TEXT` (clé primaire) | — | config | identifiant court, même clé que `sources.csv` et `articles_bruts/<slug>/` |
| `nom` | `TEXT NOT NULL` | — | config | nom affiché (`La Croix`) |
| `type` | `TEXT NOT NULL` | — | config | `PQN`, `PQR`, `Audiovisuel public` |
| `url_flux` | `TEXT NOT NULL` | — | config | adresse du flux RSS |
| `actif` | `BOOLEAN NOT NULL` | `TRUE` | config | **décision humaine** (`sources.csv`) : `false` = jamais collectée (ex. Le Figaro, 403) |
| `derniere_reussite` | `TIMESTAMPTZ` | `NULL` | état | dernière collecte réussie (200 ou 304) ; `NULL` = jamais réussi |
| `echecs_consecutifs` | `INTEGER NOT NULL`, `>= 0` | `0` | état | +1 par passage en échec, remis à 0 à la première réussite |
| `etag` | `TEXT` | `NULL` | état | dernier `ETag` reçu, renvoyé en `If-None-Match` |
| `last_modified` | `TEXT` | `NULL` | état | dernier `Last-Modified` reçu (tel quel), renvoyé en `If-Modified-Since` |

**Sommeil** : une source `actif = true` avec `echecs_consecutifs >= 3` est **en sommeil** : elle
n'est plus collectée et chaque passage écrit un `WARNING` dans Prefect. Ce n'est pas `actif` :
la machine constate, l'humain décide. Réveil manuel, après avoir compris la panne :
`UPDATE sources SET echecs_consecutifs = 0 WHERE slug = '<slug>';`
Compte comme échec : erreur HTTP persistante (après backoff), 404/403, timeout, flux sans item.

**Requêtes conditionnelles** (relevé du 30/11) : Franceinfo, La Croix, 20 Minutes et La Provence
répondent `304` ; Libération et L'Humanité envoient un `ETag` mais renvoient le flux complet ;
les 5 autres n'envoient aucun validateur. Si `url_flux` change, `etag` et `last_modified` sont effacés.

## 3. Journal de collecte

Une ligne par source et par passage, dans les journaux Prefect :
`source=<slug> http=<200|304> recus=<n> ecrits=<n> ignores=<n> duree_s=<s>`
(`http=304` : flux inchangé, rien téléchargé, `recus=0`). En plus :
`source=<slug> échec <n>/3` (ERROR) et `source=<slug> EN SOMMEIL (...)` (WARNING).

## 4. Contrat : `articles_propres` et `rejets`

**Rôle** : ce que l'étape de nettoyage garantit aux étapes suivantes (thèmes TD 5,
édition de 7 h, rapport quotidien). Si une garantie n'est plus tenue, c'est un incident.
**Création** : `migrations/002_articles_propres.sql`. **Producteur** : tâche Prefect de
nettoyage (normaliser → règles R01-R03 → dédoublonnage D01/D02). Chaque item brut traité
va dans **une seule** des deux tables.

### `articles_propres` : un article gardé

| Colonne | Type SQL | Garantie |
|---|---|---|
| `id` | `TEXT` (clé primaire) | même valeur que l'`id` du brut ; un article n'est jamais inséré deux fois |
| `source` | `TEXT NOT NULL` → `sources(slug)` | source connue de `sources.csv` |
| `lien` | `TEXT NOT NULL` | URL de l'article chez l'éditeur ; aucun autre article gardé n'a le même lien (D01) |
| `titre` | `TEXT NOT NULL` | sans HTML ni entités, espaces réduits, préfixe de rubrique retiré |
| `resume` | `TEXT NOT NULL`, défaut `''` | **≤ 300 caractères**, « … » compris ; `''` si le flux n'en donne pas |
| `rubrique` | `TEXT NOT NULL`, défaut `''` | minuscules, sans accents (`societe`) ; `''` si inconnue |
| `publie_le` | `TIMESTAMPTZ` | UTC ; `NULL` si le flux ne la donne pas |
| `recupere_le` | `TIMESTAMPTZ NOT NULL` | première écriture dans le brut |
| `run_id` | `TEXT NOT NULL` | passage Prefect qui a écrit la ligne |
| `traite_le` | `TIMESTAMPTZ NOT NULL`, défaut `now()` | heure d'insertion |

### `rejets` : un item écarté, et pourquoi

| Colonne | Type SQL | Garantie |
|---|---|---|
| `id` | `TEXT` (clé primaire) | même valeur que l'`id` du brut |
| `source` | `TEXT NOT NULL` → `sources(slug)` | source connue |
| `titre` | `TEXT NOT NULL` | titre normalisé, pour relire le rejet sans ouvrir le brut |
| `regle` | `TEXT NOT NULL` (indexée) | id de la **première** règle qui écarte l'item : `R01_gabarit`, `R02_video`, `R03_programme_tv`, `D01_doublon_exact`, `D02_doublon_approx` (voir `docs/qualite.md`) |
| `run_id` | `TEXT NOT NULL` | passage Prefect |
| `traite_le` | `TIMESTAMPTZ NOT NULL`, défaut `now()` | heure d'insertion |

### Fraîcheur
L'édition de 7 h ne contient que des articles publiés depuis moins de 24 h.

### Ce qu'on ne stocke pas
- Ni l'article entier, ni les images, ni les commentaires : seulement titre, extrait,
  lien, date et rubrique.
- Aucune donnée personnelle collectée : ni auteur, ni journaliste, ni lecteur. Les titres
  peuvent nommer des personnalités publiques : c'est le contenu éditorial publié, pas une
  donnée que nous collectons sur elles.
- **Limites constatées dans le brut le 01/12 (1 359 items)** : 159 `resume` dépassent
  300 caractères (max 517) ; la borne n'est tenue qu'à partir de `articles_propres`.
  Le `payload` garde `summary`/`summary_detail` et une clé `credit` (nicematin, lefigaro,
  lemonde) qui échappe au filtre `media_*`, à vérifier.

### Traçabilité
Depuis n'importe quelle ligne propre ou rejetée, on remonte à la source :

`articles_propres.id` (ou `rejets.id`) = `id` du brut = 16 premiers caractères de
`sha256("<source>|<lien>")` → fichier `articles_bruts/<source>/<id>.json` (titre et extrait
tels que reçus, `recupere_le`) → ligne `<source>` de `sources.csv` (flux, conditions
d'utilisation, décision de collecte).

### Rétention (validée le 01/12/2026)

| Données | Durée | Pourquoi |
|---|---|---|
| Brut `articles_bruts/` | 90 jours | rejouer le nettoyage si une règle change (ex. R02) ; c'est la donnée la plus risquée (extraits longs, `payload`) : on la garde le moins longtemps utile |
| `articles_propres` | 1 an | quelques Ko par article ; sert aux tendances des thèmes (TD 5) |
| `rejets` | 90 jours | rapport quotidien et calibrage des règles ; au-delà, le journal (`qualite.md` §5) suffit |
| Éditions | 30 jours accessibles, puis stockage froid jusqu'à 1 an | stockage froid = export compressé dans un volume local (budget zéro) |
| Journaux Prefect | 30 jours | diagnostic des pannes récentes |

La purge n'est pas encore automatisée.
