# MLOps : thèmes du jour (TD 5)

Chaque jour, le pipeline regroupe les articles propres des dernières 24 h en thèmes, les
nomme et les stocke. Chaque exécution (un **run**) est tracée en base : quelles données,
quels paramètres, quel modèle, quelles métriques, quels résultats.

## 1. La chaîne

```
articles_propres (24 h) → embeddings (cache) → HDBSCAN → nommage TF-IDF → themes + articles_themes
                                                                          ↘ runs (traçage)
```

| Étape | Code | Choix | Pourquoi |
|---|---|---|---|
| Fenêtre | `themes.articles_fenetre` | `publie_le` (sinon `recupere_le`) dans les 24 h avant le run | bornage du TD : les thèmes **du jour** |
| Texte | `embeddings.texte` | titre + extrait (≤ 300 car.) | ce que l'on a le droit de stocker ; l'extrait précise un titre court |
| Vecteurs | `embeddings.Encodeur` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` via `fastembed` (ONNX, CPU), 384 dimensions, normalisés | multilingue (français), léger (0,22 Go), gratuit, sans PyTorch ; écartés : API payante (clé, coût), PyTorch (image beaucoup plus lourde) |
| Cache | table `embeddings` (`article_id`, `modele`) | un article n'est vectorisé qu'une fois par modèle | ne pas recalculer ; changer de modèle recalcule tout |
| Regroupement | `themes.regrouper` | **HDBSCAN** (scikit-learn) | trouve seul le nombre de thèmes (il change chaque jour) et accepte le **bruit** (un fait divers isolé n'est pas un thème) ; écartés : k-means (k à deviner, chaque article forcé dans un groupe), BERTopic (toute la chaîne d'un bloc, plus dur à expliquer et à évaluer au TD 6) |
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
`min_samples` 2. Les thèmes en base sont ceux du run `3c4ddf5d-8a58-4940-b774-d213f171ca02`.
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
