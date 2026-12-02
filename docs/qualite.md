# Qualité des données

Ce document liste les règles qui écartent un item du brut avant la table
`articles_propres`, et les contrôles vérifiés après chaque passage.
Constats faits le 30/11/2026 sur 610 items bruts (12 sources).

## 1. Normalisation (on corrige, on ne rejette pas)

| Transformation | Pourquoi | Exemple observé |
|---|---|---|
| HTML et entités retirés du titre et de l'extrait | les flux en contiennent | — |
| Espaces multiples réduits | lisibilité, comparaison des titres | — |
| Préfixe de rubrique retiré du titre | `Justice. Financement libyen…` | groupe EBRA, Nice-Matin |
| Rubrique en minuscules, sans accents | `Société` / `societe`, `Monde` / `monde` | 12 sources, 2 à 4 graphies par rubrique |
| Date en UTC | comparaison entre sources | déjà fait à la collecte |
| Extrait borné à N caractères | bornage : extrait court | 300 caractères (≈ 2 phrases ; assez pour le TD 5) |

## 2. Règles d'exclusion

| Id | Ce qu'elle écarte | Pourquoi | Exemple observé | Nb au 30/11 (1) |
|---|---|---|---|---|
| R01_gabarit | titre contenant `$content` | page de gabarit non rendue | `Vidéo. $content.TitleNoTags` | 2 |
| R02_video | titre commençant par `VIDÉO.` / `VIDEO.` / `Vidéo.` | le lien mène à une vidéo, pas à un article ; limite : perd quelques vraies infos, taux suivi dans le rapport | `VIDÉO. Plafonds effondrés…` | 4 (désactivée, §5) |
| R03_programme_tv | titre contenant « programme télé » / « programme TV » | pas une information | « …notre programme télé et podcast de la semaine » | 1 |
| R04_horoscope | rubrique `horoscope` | pas une information | non observé au 30/11 | 0 (codée, 0 au 01/12 sur 1 390 items) |
| R05_publi | rubrique ou titre ancré : « publi-communiqué », « contenu sponsorisé », « en partenariat avec » | contenu payé | non observé au 30/11 | 0 (codée, 0 au 01/12 sur 1 390 items) |
| R06_jeux | rubrique `jeux` | pas une information | non observé au 30/11 | 0 (codée, 0 au 01/12 sur 1 390 items) |
| D01_doublon_exact | même lien, ou même titre normalisé, déjà gardé | même article publié par deux titres d'un groupe | Sarkozy, Trogneux, Mabille ×2 (EBRA) | 17 (2) |
| D02_doublon_approx | Jaccard des mots des titres ≥ 0,7, entre sources différentes (paire Rima Hassan : 0,722 mesuré par le test) | même dépêche, titre retouché | « Rima Hassan condamnée… » / « Paris. Apologie… : Rima Hassan condamnée… » | 31 (2) |

(1) Mesuré le 30/11/2026 avec `python -m gazette.comptage` sur 680 items bruts
(la collecte a continué depuis le constat sur 610) : 673 gardés, 7 rejetés.
(2) Mesuré le 01/12/2026 avec `python -m gazette.comptage` sur 1 359 items bruts,
après R01-R03 : 1 305 gardés, D01 = 17, D02 = 31 (32 avant la restriction aux sources
différentes, voir §5). Limite : chaque item est comparé à tous les articles gardés,
coût O(n²) ; acceptable sur un jour de collecte, à borner (fenêtre de dates) au-delà.

Les règles sont appliquées dans l'ordre ; un item rejeté garde l'id de la
première règle qui l'écarte (table `rejets`).

## 3. Règles écartées et faux positifs

Une recherche naïve sur les mots-clés (« concours », « jeu », « partenaire »)
aurait rejeté de vrais articles : « concours Miss France », « le jeu des
adversaires des Bleus », « les partenaires d'Antoine Dupont ». Les règles
sont donc ancrées (début du titre, rubrique), jamais « le mot apparaît ».

Le même sujet traité par plusieurs journaux (les élections en Espagne,
3 articles) n'est pas un doublon : c'est le regroupement par thèmes (TD 5).

## 4. Contrôles après chaque passage

Automatisés depuis le 01/12 : flow Prefect `controles` (`src/gazette/controles.py`), lancé
après le nettoyage à chaque passage, sur les articles écrits en base dans les 24 dernières
heures. Un contrôle en échec écrit un `ERROR` dans Prefect et envoie une alerte Discord
(`src/gazette/alerte.py`) ; le flow ne passe pas en échec (qualité des données, pas panne).

| Contrôle | Seuil | Constat au 30/11 (brut) | Constat au 01/12 (base, 1 390 items) |
|---|---|---|---|
| Aucun titre vide | 0 | 0 | 0 |
| Aucun encodage cassé (`Ã`, `â€`) | 0 | 0 | 0 |
| Aucune date dans le futur (marge 45 min, depuis le 02/12) | 0 | 0 | 0 |
| Taux de rejet d'une source | ≤ 80 % | 4 % au plus (humanite), R01-R03 seules | 18 % au plus (leprogres, dont 13 copies EBRA en D01) |

**Marge du contrôle « date dans le futur »** (décidée le 02/12, `TOLERANCE_DATES_FUTURES_MIN`
dans `controles.py`) : un article n'est compté que si `publie_le` dépasse l'heure du
contrôle de **plus de 45 min**. Pourquoi 45 :

- **au-dessus de la dérive mesurée** : le 02/12, 15 contrôles en échec ; en base, 94 articles
  des 12 sources avaient `publie_le` après `traite_le`, de 1 s à **29 min 35 s** ; 0 le 01/12
  (1 906 articles). Cause probable, en cours de vérification : l'horloge de la VM Docker en
  retard après la veille du Mac (journal du 02/12). 45 min laisse 15 min de marge ;
- **en dessous d'une erreur de fuseau** : un flux qui donnerait l'heure de Paris comme heure
  UTC aurait **1 h d'avance** (en hiver). Avec 60 min de marge, ses articles ne
  dépasseraient jamais le seuil : erreur invisible. Avec 45 min, tout article contrôlé moins
  de 15 min après sa publication dépasse le seuil ; la collecte passant toutes les 30 min,
  l'erreur ressort dès les premiers passages.

Écarté : 60 min (proposé d'abord), qui masque l'erreur de fuseau à +1 h.

**Rapport qualité** : artefact Prefect `rapport-qualite` (onglet Artifacts) mis à jour à
**chaque nettoyage** (toutes les 30 min) : le bilan du passage + le tableau des 24 h
glissantes, une version par passage (historique conservé). Le passage de 7 h (flow
`rapport-quotidien`) en écrit en plus la photo dans le journal ; à la demande :
`docker compose exec app python -m gazette.rapport`.

## 5. Journal des ajustements

| Date | Règle | Changement | Pourquoi |
|---|---|---|---|
| 30/11/2026 | R02_video | désactivée (`regles.toml` : `false`) | mesure sur 680 items : 4 rejets, tous ladepeche, tous de vraies informations (rugby, fait divers) ; `normaliser` retire déjà le préfixe `VIDÉO.` du titre |
| 01/12/2026 | R02_video | désactivation maintenue | sur 1 329 items, R02 aurait aussi écarté 1 item lemonde (format vidéo probable) ; 4 vraies infos perdues sur 680 |
| 01/12/2026 | D02_doublon_approx | seuil 0,7 validé, comparaison limitée aux sources différentes | revue des 32 paires mesurées : 1 faux positif, 2 articles météo nicematin distincts (Jaccard 0,75) ; monter le seuil aurait perdu la paire Rima Hassan (0,722) ; D02 passe à 31 |
| 02/12/2026 | contrôle dates futures | marge de 45 min | 94 articles en avance de 29 min au plus, toutes sources, le 02/12 seulement : décalage d'horloge probable ; 45 et non 60 pour garder visible une erreur de fuseau à +1 h (§4) |
