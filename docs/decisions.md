# Décisions

Dépôt : https://github.com/Djeb94/M2Ops.git

## 30/11/2026 : activation des règles dans `src/gazette/regles.toml`

- **Choix** : fichier TOML lu avec `tomllib` (bibliothèque standard depuis Python 3.11).
- **Écartés** : YAML (dépendance `pyyaml` à installer) ; variables d'environnement
  (illisible dès qu'il y a plusieurs règles).
- **Garde-fou** : un nom de règle inconnu dans le fichier lève une erreur, testée en CI,
  pour qu'une faute de frappe ne désactive pas une règle en silence.
- **Source de vérité** : `regles.toml` est la seule ; pas de table `regles` en base
  (idée abandonnée le 30/11). Postgres ne garde que le résultat : `rejets.regle`
  (migration 002) contient l'id de la règle qui a écarté l'item.

## 01/12/2026 : seuil du dédoublonnage approché D02

- **Choix** : Jaccard des mots des titres ≥ 0,7, **uniquement entre sources différentes**.
- **Écarté** : monter le seuil à 0,76 (supprime le faux positif mais perd une dizaine de vrais
  doublons, dont la paire de calibrage Rima Hassan à 0,722).
- **Pourquoi** : sur 32 paires revues, le seul faux positif était interne à une source
  (2 articles météo nicematin) ; une source ne republie pas une dépêche sous un autre titre.

## 01/12/2026 : tâche de nettoyage, rapport et alerte

- **Nettoyage** : flow Prefect `nettoyage`, lancé à la fin de chaque collecte. Ne traite que
  les items bruts absents de `articles_propres` et `rejets` ; une transaction,
  `ON CONFLICT (id) DO NOTHING` (relançable). Dédoublonnage aussi contre les articles gardés
  des **48 dernières heures** (horizon de l'édition 24 h + marge ; borne le coût O(n²)).
- **Rapport quotidien** : lu en base (24 h, `GROUP BY source, regle`), produit au passage de
  7 h (heure de Paris) dans le journal Prefect ; même tableau que `gazette.comptage`.
- **Alerte** : webhook Discord (gratuit, sans dépendance : `requests` déjà présent). URL secrète
  dans `.env` (ignoré par git), variable `DISCORD_WEBHOOK_URL`. Sans URL : `WARNING`, pas d'échec.
- **Écarté** : e-mail (serveur SMTP et identifiants à gérer) ; faire échouer le flow sur une
  anomalie (mélangerait panne du pipeline et qualité des données).

## 01/12/2026 : thèmes du jour (TD 5)

- **Embeddings** : `paraphrase-multilingual-MiniLM-L12-v2` via `fastembed` (ONNX, CPU),
  téléchargé à la construction de l'image. **Écartés** : API d'embeddings (clé, coût) ;
  sentence-transformers + PyTorch (image beaucoup plus lourde).
- **Regroupement** (complété le 01/12 : 10 plus gros groupes, voir plus bas) : HDBSCAN (nombre de thèmes trouvé seul, bruit accepté). **Écartés** :
  k-means (k à fixer chaque jour, pas de bruit) ; BERTopic (chaîne complète, moins explicable).
- **Nommage** : TF-IDF par groupe, mots vides français. **Écarté** : LLM (coût, non requis).
- **Traçage** : table `runs` en Postgres (migration 003, accord de Léon le 01/12).
  **Écarté** : MLflow (un service de plus à faire tourner).
- **Paramètres** : `config/clustering.yaml` (YAML imposé par le TD ; `pyyaml` déjà présent).

## 01/12/2026 : 10 thèmes par jour

- **Demande** (Léon) : une dizaine de thèmes larges, faits divers à part. Mesures et
  relecture dans `docs/mlops.md` §5 bis.
- **Retenu** : HDBSCAN (`min_cluster_size` 5) puis les 10 plus gros groupes ; le reste en
  « autres sujets ». Faits divers mis à part (thème 0) d'après la rubrique de l'article
  (« faits divers ») ou la majorité de son groupe (faits divers / justice). Nommage : mots
  partagés par le plus d'articles du groupe et le moins ailleurs.
- **Écarté** : k-means à 10 groupes (essayé le 01/12, run `fa1a555c…`) : tous les articles
  classés mais 3 ou 4 thèmes fourre-tout (silhouette 0,08) ; HDBSCAN réglé pour ~10 groupes
  (65 à 80 % de bruit) ; hiérarchique (un groupe de 792 articles sur 901).
- **Contrepartie** : les 10 thèmes couvrent environ un quart des articles.

## 01/12/2026 : évaluation, registre, promotion (TD 6)

- **Seuils** (`config/evaluation.yaml`) : proposés d'après les runs du 01/12, validés par
  l'équipe tels quels. Garde-fous → `recale` ; dérive 2 jours de suite → `revue`.
- **Registre** : tables `versions_modele` + `registre_journal` (migration 004, accord de
  Léon le 01/12). Version = sha256 court du contenu de `clustering.yaml`. **Écarté** :
  registre MLflow (un service de plus, comme au TD 5).
- **Évaluation en CI** : idée de Léon, la CI recollecte (un passage, 12 flux) sur une base
  jetable et évalue la config de la PR. **Écarté** : un instantané de vecteurs versionné
  dans le dépôt (à rafraîchir à la main).
- **Promotion** : au démarrage de l'app (`registre deployer`), la config de l'image est
  évaluée sur les vraies 24 h puis promue ; une version déjà connue n'est pas re-promue
  (le retour arrière tient au redémarrage).


## 02/12/2026 : ne jamais lancer `docker compose down -v`

- **Règle** : `docker compose down` (sans `-v`) pour arrêter la pile ; **jamais
  `docker compose down -v`**, qui supprime les volumes nommés du projet :
  - `bruts` : le brut collecté (la seule copie, gardée 90 jours) ;
  - `pgdata` : la base Postgres (sources, articles propres, rejets, runs, thèmes, registre) ;
  - `prefect` : l'historique Prefect (runs, journaux, artefacts).
- **Pourquoi** : rien de tout cela n'est dans le dépôt ni recalculable en entier (le brut
  passé ne se recollecte pas). La perte de l'historique Prefect du 01/12 (journal) montre
  ce que coûte un état perdu, même partiel.
- **Pour recréer un service sans toucher aux données** : `docker compose up -d
  --force-recreate <service>` (vérifié sur `prefect` le 02/12 : 844 runs avant et après).

## 02/12/2026 : relecture humaine par tirage stratifié

- **Décision** (validée par Léon le 02/12) : l'échantillon de relecture tire **un article
  au hasard dans chaque groupe** (10 thèmes du jour + faits divers = 11 articles) au lieu de
  10 articles uniformément (`relecture.par_groupe: 1` dans `config/evaluation.yaml`).
  Tirage reproductible : graine = `run_id` + numéro du groupe.
- **Mesure qui la justifie** : sur les deux premières relectures, **11 articles relus sur 20
  en faits divers** (5 le 01/12, 6 le 02/12), alors qu'ils pèsent 32 % des articles rangés
  le 02/12 (83 sur 257) ; seuls 4 groupes sur 11 relus chaque jour, et **7 thèmes sans
  aucun article relu le 02/12**.
- **Ce qu'on mesure** : « bien placés sur 11 » et, pour une précision globale, la part de
  bien placés de chaque groupe pondérée par sa taille (`evaluation.precision_ponderee`).
- **Écartés** : garder le tirage uniforme et passer à 30 articles (trois fois plus de
  relecture, les petits thèmes restent souvent absents) ; un article par thème sans
  pondération (un petit thème pèserait autant que les faits divers dans le résultat).
