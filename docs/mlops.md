# MLOps : thèmes du jour (TD 5)

Chaque jour, le pipeline regroupe les articles propres des dernières 24 h en thèmes, les
nomme et les stocke. Chaque exécution (un **run**) est tracée en base : quelles données,
quels paramètres, quel modèle, quelles métriques, quels résultats.

## 1. La chaîne

```
articles_propres (24 h) → embeddings (cache) → k-means (10) → nommage TF-IDF → themes + articles_themes
                                                                          ↘ runs (traçage)
```

| Étape | Code | Choix | Pourquoi |
|---|---|---|---|
| Fenêtre | `themes.articles_fenetre` | `publie_le` (sinon `recupere_le`) dans les 24 h avant le run | bornage du TD : les thèmes **du jour** |
| Texte | `embeddings.texte` | titre + extrait (≤ 300 car.) | ce que l'on a le droit de stocker ; l'extrait précise un titre court |
| Vecteurs | `embeddings.Encodeur` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` via `fastembed` (ONNX, CPU), 384 dimensions, normalisés | multilingue (français), léger (0,22 Go), gratuit, sans PyTorch ; écartés : API payante (clé, coût), PyTorch (image beaucoup plus lourde) |
| Cache | table `embeddings` (`article_id`, `modele`) | un article n'est vectorisé qu'une fois par modèle | ne pas recalculer ; changer de modèle recalcule tout |
| Regroupement | `themes.regrouper` | **k-means, 10 thèmes** (scikit-learn), graine fixe ; HDBSCAN reste disponible (`methode: hdbscan`) | demandé : une dizaine de thèmes larges pour l'édition, chaque article classé ; HDBSCAN donnait ~80 thèmes fins, et réglé pour ~10 thèmes il laissait 65 à 80 % des articles en bruit (mesures §5 bis) ; écartés : regroupement hiérarchique (un groupe fourre-tout), BERTopic (toute la chaîne d'un bloc) |
| Nommage | `themes.nommer` | TF-IDF où un document = un groupe ; les mots les plus discriminants, sans mots vides (`config/mots_vides_fr.txt`) | v1 du sujet : explicable, sans LLM ni coût |

## 2. Paramètres : `config/clustering.yaml`

Tous les paramètres sont dans ce fichier ; chaque run en copie le contenu dans `runs.params`.
Modifier un paramètre = un commit (versionné par git) + le run suivant le trace.

YAML imposé par le sujet ; pas de dépendance nouvelle (`pyyaml` est déjà installé avec Prefect).
Le modèle est téléchargé **à la construction de l'image Docker** (`Dockerfile`), puis
`HF_HUB_OFFLINE=1` : à l'exécution, aucun accès réseau, toujours la même version du modèle.

## 3. Quand le run tourne

Lancé par le pipeline, jamais à la main : `collecte_toutes` (toutes les 30 min) enchaîne
collecte → nettoyage → contrôles, et au passage de **7 h** (heure de Paris) le rapport
quotidien puis le flow Prefect `themes` (`flow.regrouper_themes`).

## 4. Où lire les runs

| Question | Où regarder |
|---|---|
| Quels runs, avec quel statut ? | table `runs` (`statut` : `en_cours`, `ok`, `echec`) ; flow runs `themes` dans Prefect (http://localhost:4200) — `runs.run_id` = id du flow run Prefect |
| Quelles données ? | `runs.fenetre_debut`, `fenetre_fin`, `nb_articles`, `hash_entree` (sha256 des id, titres, extraits triés par id : même hash = même entrée) |
| Quel modèle ? | `runs.modele`, `runs.modele_version` (révision Hugging Face + version de fastembed) |
| Quels paramètres ? | `runs.params` (copie de `config/clustering.yaml`) |
| Quelles métriques ? | `runs.metriques` : `nb_themes`, `taille_mediane`, `part_bruit`, `silhouette` (cosinus, hors bruit ; `null` si moins de 2 thèmes), `vecteurs_calcules` (hors cache) |
| Quels résultats (artefacts) ? | `themes` (nom, mots-clés, taille) et `articles_themes` (un article → un thème, `numero` NULL = bruit), liés par `run_id` |
| Vue rapide dans Prefect | onglet **Artifacts**, clé `themes-du-jour` : métriques + thèmes de chaque run (une version par run, historique conservé) |

Les thèmes actuellement retenus sont ceux du dernier run `ok` :

```sql
SELECT t.nom, t.taille, t.mots_cles
FROM themes t
WHERE t.run_id = (SELECT run_id FROM runs WHERE statut = 'ok' ORDER BY termine_le DESC LIMIT 1)
ORDER BY t.taille DESC;
```

Commandes (dans le conteneur Postgres) :

```bash
docker compose exec postgres psql -U gazette -d gazette -c \
  "SELECT run_id, statut, nb_articles, metriques FROM runs ORDER BY demarre_le DESC LIMIT 5;"
```

## 5. Thèmes du jour : runs du 01/12/2026

Deux runs lancés pour vérifier la chaîne (sur la pile Docker, base réelle) :

| run_id | Fenêtre (UTC) | Articles | Vecteurs calculés | Thèmes | Taille médiane | Bruit | Silhouette | Durée |
|---|---|---|---|---|---|---|---|---|
| `a851d507…` | 30/11 10:28 → 01/12 10:28 | 944 | 944 | 80 | 4 | 45,1 % | 0,337 | 9 min 38 s |
| `3c4ddf5d…` | 30/11 10:39 → 01/12 10:39 | 978 | 43 (cache) | 85 | 4 | 44,2 % | 0,331 | 4 s |

Modèle : révision `faf4aa422582`, fastembed 0.9.1. Paramètres : `min_cluster_size` 3,
`min_samples` 2. Ces thèmes sont ceux du run `3c4ddf5d-8a58-4940-b774-d213f171ca02` (depuis, voir §5 bis).
Les 12 plus gros :

| Taille | Nom | Mots-clés |
|---|---|---|
| 52 | sarkozy · nicolas · libyen | sarkozy, nicolas, libyen, financement, appel |
| 46 | droite · espagne · législatives | droite, espagne, législatives, extrême, parti |
| 23 | france · coupe · finale | france, coupe, finale, tirage, sud |
| 17 | grève · salaires · mobilisation | grève, salaires, mobilisation, décembre, journée |
| 17 | noël · saint · marché | noël, saint, marché, décembre, sapins |
| 16 | larcher · primaire · gérard | larcher, primaire, gérard, présidentielle, droite |
| 12 | accord · mélenchon · tondelier | accord, mélenchon, tondelier, luc, écologistes |
| 11 | bassin · petit · marchand | bassin, petit, marchand, léon, pékin |
| 11 | vih · sida · épidémie | vih, sida, épidémie, lutte, personnes |
| 10 | gaza · israël · guerre | gaza, israël, guerre, crimes, tirs |
| 10 | provence · trophées · économie | provence, trophées, économie, aides, calendriers |
| 9 | ukraine · guerre · zelensky | ukraine, guerre, zelensky, ukrainienne, kiev |

**Premières remarques (matière du TD 6, pas encore une évaluation)** :
- les gros thèmes correspondent aux sujets de la veille (Sarkozy, Espagne, Coupe de France) ;
- 80 puis 85 thèmes à quelques articles près : la stabilité d'un run à l'autre est à étudier ;
- 45 % des articles en bruit : à relire pour savoir si ce sont des sujets isolés (attendu)
  ou des thèmes manqués ;
- certains noms sont peu parlants (« bassin · petit · marchand ») : à relire à la main.

## 5 bis. Passage à 10 thèmes (01/12/2026)

Objectif : une dizaine de thèmes larges au lieu de ~80. Mesuré sur la fenêtre de 24 h du
01/12 (901 articles dont le vecteur était en cache, sans écrire en base) :

| Méthode | Thèmes | Bruit | Silhouette |
|---|---|---|---|
| HDBSCAN `min_cluster_size` 3, `min_samples` 2 (avant) | 81 | 45,1 % | 0,334 |
| HDBSCAN 15 / 2 | 10 | 65,6 % | 0,265 |
| HDBSCAN 3 / 10 | 10 | 83,1 % | 0,515 |
| HDBSCAN 20 / 2 | 9 | 67,6 % | 0,279 |
| **k-means k = 10** (graine 0) | 10 | 0 % | 0,091 |
| k-means k = 10 (graine 1) | 10 | 0 % | 0,090 |
| hiérarchique ward, 10 groupes | 10 | 0 % | 0,044 |
| hiérarchique average cosinus, 10 groupes | 10 | 0 % | 0,004 (un groupe de 792) |

Thèmes k-means (graine 0), taille · nom : 128 homme · mort · novembre ; 122 provence ·
novembre · france ; 116 vih · femmes · france ; 112 présidentielle · lisnard · teddy ;
101 noël · décembre · avent ; 97 club · ligue · finale ; 69 sarkozy · nicolas · libyen ;
65 grève · décembre · salaires ; 52 guerre · russie · ukraine ; 39 espagne · législatives · droite.
Avec la graine 1, les mêmes 10 thèmes à quelques dizaines d'articles près.

À lire : la silhouette baisse (0,33 → 0,09) parce que des thèmes larges sont moins
compacts, et chaque article est rangé quelque part, y compris les faits divers isolés.
Certains groupes sont des fourre-tout (« homme · mort · novembre » = faits divers ;
« provence · novembre · france » = presse régionale) : à vérifier à la relecture du TD 6.

Premier run réel en k-means (flow `themes`, base réelle) : `fa1a555c-402f-4184-b698-4480572eaad2`,
fenêtre 30/11 13:13 → 01/12 13:13 UTC, 1 016 articles, 120 vecteurs calculés (reste en cache),
10 thèmes, taille médiane 100,5, bruit 0 %, silhouette 0,079, durée 9,5 s. Thèmes (taille · nom) :
172 france · hausse · eau ; 159 mort · homme · viols ; 131 noël · décembre · provence ;
125 présidentielle · teddy · riner ; 101 bassin · marchand · finale ; 100 pandas · beauval · tsunami ;
90 grève · décembre · mobilisation ; 56 sarkozy · nicolas · libyen ; 45 russie · ukraine · guerre ;
37 espagne · droite · législatives.

## 6. Pour le TD 6 : relecture de deux journées

À remplir après relecture à la main des thèmes de deux journées : ce qui est bon, ce qui
est absurde, une hypothèse sur pourquoi.

## 7. Limites connues

- Le premier run a mis **9 min 38 s** pour vectoriser 944 articles (mesuré), bien plus que
  prévu ; cause non identifiée (CPU alloué à Docker Desktop ? construction d'image en
  parallèle ?). Les runs suivants ne vectorisent que les nouveaux articles (43 : 4 s).

- La version du **code** n'est pas tracée dans `runs` (pas de sha git dans l'image) ; le
  tag de l'image publiée par la CI (`<date>-<sha>`) permet de la retrouver.
- Modifier `config/clustering.yaml` reconstruit la couche Docker du modèle (re-téléchargement).
- Le cache `embeddings` n'est pas purgé : à aligner sur la rétention de `articles_propres` (1 an).
