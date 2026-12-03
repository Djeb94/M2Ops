# MLOps : thèmes du jour (TD 5)

Chaque jour, le pipeline regroupe les articles propres des dernières 24 h en thèmes, les
nomme et les stocke. Chaque exécution (un **run**) est tracée en base : quelles données,
quels paramètres, quel modèle, quelles métriques, quels résultats.

## 1. La chaîne

```
articles_propres (24 h) → embeddings (cache) → HDBSCAN → 10 plus gros + faits divers à part → nommage TF-IDF → themes + articles_themes
                                                                          ↘ runs (traçage)
```

| Étape | Code | Choix | Pourquoi |
|---|---|---|---|
| Fenêtre | `themes.articles_fenetre` | `publie_le` (sinon `recupere_le`) dans les 24 h avant le run | bornage du TD : les thèmes **du jour** |
| Texte | `embeddings.texte` | titre + extrait (≤ 300 car.) | ce que l'on a le droit de stocker ; l'extrait précise un titre court |
| Vecteurs | `embeddings.Encodeur` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` via `fastembed` (ONNX, CPU), 384 dimensions, normalisés | multilingue (français), léger (0,22 Go), gratuit, sans PyTorch ; écartés : API payante (clé, coût), PyTorch (image beaucoup plus lourde) |
| Cache | table `embeddings` (`article_id`, `modele`) | un article n'est vectorisé qu'une fois par modèle | ne pas recalculer ; changer de modèle recalcule tout |
| Regroupement | `themes.regrouper` | **HDBSCAN** (scikit-learn), `min_cluster_size` 5 | trouve les vrais sujets, chacun dense ; un fait isolé reste en bruit au lieu d'être forcé dans un thème ; écartés : k-means à 10 groupes (fourre-tout, mesuré §5 bis), hiérarchique (un groupe fourre-tout), BERTopic (toute la chaîne d'un bloc) |
| Sélection | `themes.selectionner` | thèmes du jour = les **10 plus gros groupes** (numéros 1 à 10) ; le reste = « autres sujets » (`numero` NULL) | une édition de 10 sujets ; les sujets isolés ne polluent pas les thèmes |
| Faits divers | `themes.selectionner` | mis à part (thème `0`, « faits divers ») : article dont la rubrique contient « faits divers », ou groupe dont la majorité des articles a une rubrique faits divers / justice | surtout de la presse locale, sans lien entre eux ; la rubrique `justice` seule n'écarte pas un article (procès Sarkozy) |
| Nommage | `themes.nommer` | score d'un mot = part des articles du groupe qui le contiennent − part des autres articles ; sans mots vides (`config/mots_vides_fr.txt`) | explicable, sans LLM ni coût ; remplace le TF-IDF par groupe, qui choisissait des mots rares (« pandas » pour un groupe de 100 articles) |

## 2. Paramètres : `config/clustering.yaml`

Tous les paramètres sont dans ce fichier ; chaque run en copie le contenu dans `runs.params`.
Depuis le TD 6, le pipeline ne lit plus le fichier : il lit la version **en production** dans
le registre (§8). Le fichier est la proposition ; le registre dit ce qui tourne. Modifier un
paramètre = une PR, évaluée par la CI, promue au déploiement (§9).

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
| Quel verdict ? | `runs.verdict` (`ok`, `revue`, `recale`), `runs.raisons`, `runs.seuils` (copie de `config/evaluation.yaml`) ; `runs.version` = version du registre ; `runs.declencheur` (`pipeline`, `deploiement`, `ci`) |
| Quels runs, avec quel statut ? | table `runs` (`statut` : `en_cours`, `ok`, `echec`) ; flow runs `themes` dans Prefect (http://localhost:4200) — `runs.run_id` = id du flow run Prefect |
| Quelles données ? | `runs.fenetre_debut`, `fenetre_fin`, `nb_articles`, `hash_entree` (sha256 des id, titres, extraits triés par id : même hash = même entrée) |
| Quel modèle ? | `runs.modele`, `runs.modele_version` (révision Hugging Face + version de fastembed) |
| Quels paramètres ? | `runs.params` (copie de `config/clustering.yaml`) |
| Quelles métriques ? | `runs.metriques` : `nb_themes`, `taille_mediane`, `silhouette` (cosinus, sur les thèmes du jour ; `null` si moins de 2), `part_bruit` (bruit HDBSCAN), `part_hors_themes` (autres sujets + faits divers), `part_plus_gros_theme`, `part_faits_divers`, `groupes_trouves`, `vecteurs_calcules` (hors cache). Avant le TD 6, `part_bruit` voulait dire « hors thèmes » |
| Quels résultats (artefacts) ? | `themes` (nom, mots-clés, taille) et `articles_themes` (un article → un thème, `numero` NULL = bruit), liés par `run_id` |
| Vue rapide dans Prefect | onglet **Artifacts**, clé `themes-du-jour` : métriques + thèmes de chaque run (une version par run, historique conservé) |

Les thèmes en service sont ceux du dernier run du pipeline qui n'a pas été recalé :

```sql
SELECT t.numero, t.nom, t.taille, t.mots_cles
FROM themes t
WHERE t.run_id = (SELECT run_id FROM runs WHERE declencheur = 'pipeline'
                  AND verdict IN ('ok', 'revue') ORDER BY termine_le DESC LIMIT 1)
ORDER BY t.numero = 0, t.taille DESC;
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

### Essai 1 : k-means, 10 groupes imposés (abandonné)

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

### Problèmes relevés à la relecture du run k-means

- « mort · homme · viols » (159) : surtout des faits divers et de la justice, presse locale ;
- « france · hausse · eau » (172) : fourre-tout économie / société / santé ; « eau » vient de quelques articles ;
- « pandas · beauval · tsunami » (100) : fourre-tout de vie locale (routes, mairies, incendies) ;
- « bassin · marchand · finale » (101) : en fait le sport, mal nommé (« petit bassin » = Mondiaux de natation).

Deux causes : 10 groupes imposés forcent des sujets sans rapport ensemble ; le nommage
TF-IDF choisit les mots rares d'un groupe, pas ceux que ses articles partagent.

### Essai 2 (retenu) : HDBSCAN, 10 plus gros groupes, faits divers à part

Run `d336d080-a36f-40d7-a4f2-935569579e9f`, 984 articles, 0 vecteur calculé (cache), 0,9 s ;
34 groupes trouvés, 10 gardés ; taille médiane 24 ; silhouette 0,362 (thèmes du jour) ;
hors thèmes 74,8 % (autres sujets + faits divers), dont faits divers 10,6 %.

| N° | Taille | Nom | Mots-clés |
|---|---|---|---|
| 1 | 44 | sarkozy · nicolas · condamné | sarkozy, nicolas, condamné, affaire, financement |
| 2 | 34 | droite · espagne · extrême | droite, espagne, extrême, législatives, parti |
| 3 | 32 | france · ligue · finale | france, ligue, finale, coupe, sort |
| 4 | 30 | grève · décembre · mobilisation | grève, décembre, mobilisation, journée, salaires |
| 5 | 26 | noël · décembre · fin | noël, décembre, fin, calendrier, avent |
| 6 | 22 | bassin · petit · marchand | bassin, petit, marchand, léon, pékin |
| 7 | 16 | droite · larcher · présidentielle | droite, larcher, présidentielle, gérard, primaire |
| 8 | 15 | ukraine · guerre · zelensky | ukraine, guerre, zelensky, kiev, crimée |
| 9 | 14 | france · licences · canadien | france, licences, canadien, cyberattaque, exportations |
| 10 | 15 | accord · luc · mélenchon | accord, luc, mélenchon, jean, écologistes |
| 0 | 104 | faits divers | homme, novembre, procès, avoir, femme |

Relecture : 9 thèmes nets ; le n° 9 regroupe sécurité / cyber / défense (cyberattaque au
Canada, drones, risque nucléaire) avec quelques intrus, et son nom est mal choisi. « avoir »
ajouté aux mots vides après ce run. Contrepartie assumée : les 10 thèmes couvrent un quart
des articles ; le reste est en « autres sujets » (surtout local, sujets isolés).

## 6. Relecture de trois journées (TD 6)

Articles tirés au hasard par run (`python -m gazette.evaluation echantillon`), jugés à
la main : l'article est-il bien placé dans son thème ? Dix tirés uniformément les 01 et
02/12, un par thème depuis le 03/12 (décision plus bas). Fichiers dans `docs/relectures/`.

**01/12/2026, run `d336d080` : 9/10 bien placés** (`2026-12-01-d336d080.csv`, relu par Léon).

- Bon : les 5 articles « faits divers » sont bien des faits divers (procès, meurtre, viols,
  incendie, secours en montagne) ; les thèmes Sarkozy (2 articles) et droite / Larcher
  (1 article) sont nets.
- Absurde : « Allocations familiales, APL, RSA, AAH… Le calendrier 2027 des versements de
  la CAF » est rangé dans « noël · décembre · fin », sans rapport avec Noël.
- Hypothèse : « calendrier » fait partie des mots-clés du thème n° 5 (calendrier de
  l'avent) ; le titre de la CAF le contient, ce qui a dû le rapprocher du groupe alors que
  le sujet n'a rien à voir.
- Limite : l'échantillon ne touche que 4 thèmes sur 11 (dont 5 articles sur 10 en faits
  divers, le plus gros groupe) ; dix articles ne disent rien des 7 autres thèmes.

**02/12/2026, run `08c6886d` : 9/10 bien placés** (`2026-12-02.csv`, relu par Léon). Run
lancé à la main à 18 h 23 et non à 7 h (édition de 7 h ratée, voir `journal.md`) : fenêtre
du 01/12 18 h au 02/12 18 h, 993 articles, verdict ok.

- Bon : 5 des 6 articles « faits divers » en sont (procès, garde à vue, vols, élu suspendu) ;
  les thèmes Noël (2 articles), Warren Buffett et Coupe de France (1 article chacun) sont nets.
- Absurde : « Incendies dans les Bouches-du-Rhône : 800 000 personnes directement menacées,
  les pompiers sensibilisent » est rangé dans « faits divers » ; c'est de la prévention des
  risques.
- Cause (vérifiée) : ce n'est pas le regroupement. La Provence publie l'article dans sa
  rubrique « faits divers - justice premium », et la règle `rubrique_article`
  (`config/clustering.yaml`) écarte en faits divers tout article dont la rubrique le dit.
  On dépend du classement de la source.

**Bilan des deux journées : 18/20 bien placés.** Les deux erreurs ont des causes
différentes : un mot-clé partagé (« calendrier ») le 01/12, la rubrique de la source le 02/12.

**Limite : l'échantillon n'est pas équilibré entre les thèmes.** Le tirage est uniforme sur
les articles rangés dans un thème. Les faits divers pèsent 32 % de ces articles le 02/12
(83 sur 257), mais ils font 5 puis 6 des 10 articles tirés, soit 11 sur 20. Chaque jour,
seuls 4 groupes sur 11 ont été relus. Le 02/12, sept thèmes n'ont eu aucun article relu,
dont « nucléaires · réacteurs · huit », « cisjordanie · attaques · xiv » et
« artificielle · intelligence · européenne ». « 9/10 » mesure donc surtout les faits divers
et les gros thèmes.

**Décision du 02/12 : tirage stratifié par thème** (`decisions.md`). À partir du run du
03/12, un article tiré au hasard dans **chaque** groupe (10 thèmes du jour + faits divers
= 11 articles), reproductible (graine = `run_id` + numéro du thème ; le tirage d'un groupe
ne dépend pas des autres).

- Gain : chaque thème est relu chaque jour ; une erreur dans un petit thème n'est plus
  noyée sous les gros.
- Deux chiffres après chaque relecture : « bien placés sur 11 » (un par thème) et la
  **précision pondérée par la taille des thèmes** (`evaluation.precision_ponderee`) : dans
  chaque groupe relu, la part de bien placés, pondérée par la taille du groupe dans le run.
  Un faits divers mal placé pèse alors ses 83 articles, pas 1 sur 11.
- Recalculée sur les relectures déjà faites (mesure du 02/12, lecture seule) : 93,2 % le
  01/12 et 91,0 % le 02/12, contre 9/10 brut, mais sur 4 groupes relus sur 11 seulement.
- Vérifié sur le run `08c6886d` : 11 articles, un par groupe (0 à 10), identiques d'un
  tirage à l'autre.

**03/12/2026, run `8766a5e1` : 9/11 bien placés, précision pondérée 90,0 %**
(`2026-12-03.csv`, relu par Léon). C'est le premier tirage stratifié, fait sur le run de
l'édition de 7 h (fenêtre du 02/12 7 h au 03/12 7 h, 281 articles rangés dans un thème,
verdict ok). Il a tiré un article dans chacun des 11 groupes.

- Bon : faits divers, Ukraine, Noël, immobilier, Nvidia, cyberattaque et incendie sont
  bien placés, tout comme les deux articles des thèmes « présidentielle ».
- **Les deux erreurs sont dans de petits thèmes** (14 articles chacun) :
  - « Le Team Strasbourg en quête d'exploit à Dubrovnik… Eurocup » est rangé dans
    « coupe · finale · france ». C'est de l'Eurocup de basket, pas la Coupe de France.
    Hypothèse : « 8e de finale » et le vocabulaire d'une coupe européenne l'ont rapproché
    du groupe (le titre dit « Eurocup », pas « coupe »).
  - « Pourquoi les stations-service communales peinent à rester compétitives malgré le
    déblocage des stocks stratégiques » est rangé dans « réacteurs · huit · nucléaires ».
    Le sujet est le carburant. Hypothèse : le vocabulaire de l'énergie est commun aux deux.
- **Ces erreurs n'auraient pas été vues avec l'ancien tirage.** Le 02/12, avec le tirage
  uniforme, le thème nucléaire faisait partie des 7 thèmes sans aucun article relu, et la
  Coupe de France n'avait eu qu'un article. Avec 10 articles tirés uniformément parmi 257,
  un thème de 14 articles a 56,5 % de chances de n'avoir aucun article relu (calcul exact,
  tirage sans remise). Avec le tirage stratifié, chaque thème a un article relu chaque jour.
- **Pourquoi la précision pondérée (90,0 %) est au-dessus du brut (9/11 = 81,8 %)** : les
  deux groupes en erreur ne pèsent que 28 articles sur 281. Le chiffre pondéré estime donc
  qu'environ 1 article sur 10 est mal rangé ; estimation grossière, faite sur un seul
  article par thème, qui se précisera au fil des relectures. Le score brut, lui, dit que 2 thèmes sur 11
  ont au moins un défaut. Les deux mesures sont utiles et ne se remplacent pas.
- Libellé : le thème 3, « france · taux · dix », est bien formé (immobilier, taux d'emprunt),
  mais le mot « dix » ne veut rien dire pour un lecteur.

**Thèmes 5 et 6 : deux thèmes pour la présidentielle.** Le n° 5, « macron · emmanuel ·
présidentielle » (16 articles), traite de Macron et d'une candidature en 2032 : 15 titres
sur 16 citent Macron. Le n° 6, « présidentielle · lisnard · david » (15 articles), traite de
la campagne 2027 des autres candidats (Lisnard, Attal, Philippe) : aucun titre ne cite
Macron. Les deux comptent 10 titres avec « présidentielle ». Le découpage se défend (deux
angles différents) et chaque article relu est bien placé. Mais pour le lecteur de la
gazette, cela fait deux rubriques « présidentielle » le même jour, et Édouard Philippe
apparaît dans les deux (3 titres du n° 5 portent sur sa rupture avec Macron). Limite notée,
sans correctif pour l'instant : on regardera si cela se répète avant de fusionner des
thèmes proches.

**Le même article de Noël relu deux jours de suite.** « À Lançon-Provence, Noël prend ses
quartiers au Champ-de-Mars… » (La Provence, `8ddfb90425c52724`) a été tiré le 02/12
(run `08c6886d`) puis le 03/12 (run `8766a5e1`), et jugé bien placé les deux fois.

- Cause : les deux fenêtres se recouvrent. Le run du 02/12, rattrapé à la main, couvrait
  du 01/12 18 h 23 au 02/12 18 h 23 ; celui du 03/12 couvre du 02/12 7 h 00 au 03/12 7 h 00.
  Elles partagent donc onze heures, du 02/12 7 h 00 à 18 h 23. L'article, publié le 02/12 à
  9 h 45, est dans les deux. 24 des 33 articles du thème Noël du 03/12 étaient déjà dans
  celui du 02/12 (36 articles).
- Le tirage n'est pas en cause : la graine change avec le `run_id`, et retomber sur le même
  article parmi 33 était une chance sur 33.
- En régime normal, les fenêtres de 7 h à 7 h se suivent sans se recouvrir, donc le même
  article ne peut pas être tiré deux jours de suite. Seul un run de rattrapage le permet.
  Si les rattrapages se répètent, on écartera du tirage les articles déjà relus.

**Bilan au 03/12 : 27/31 bien placés sur trois relectures.** Les quatre erreurs ont quatre
causes : un mot-clé partagé (« calendrier »), la rubrique de la source, et deux
rapprochements de vocabulaire dans de petits thèmes (« finale », énergie).

## 7. Évaluation automatique (TD 6)

Après le regroupement, `evaluation.juger` compare les métriques aux seuils de
`config/evaluation.yaml` (validés par l'équipe le 01/12/2026) et enregistre le verdict sur
le run.

| Verdict | Quand | Effet |
|---|---|---|
| `recale` | un **garde-fou** franchi : moins de 5 thèmes, un thème > 25 % des articles, bruit HDBSCAN > 80 %, silhouette < 0,15 | les thèmes en base ne bougent pas (rien n'est écrit) ; ERROR dans Prefect + alerte Discord |
| `revue` | la **règle de dérive** franchie 2 runs quotidiens de suite : silhouette < 0,25 ou hors thèmes > 85 % | thèmes écrits, WARNING + alerte Discord : quelqu'un relit et décide (paramètre à changer par PR, ou retour arrière) |
| `ok` | sinon (une alerte de dérive isolée est notée dans `raisons`) | thèmes écrits |

La dérive compare au dernier run du pipeline de chacun des jours précédents
(`evaluation.precedents`) ; elle n'est pas jugée en CI ni au déploiement (pas d'historique).

**Ce qu'on mesure / ce qu'on ne mesure pas.** Les métriques internes disent si les groupes
sont séparés, de taille raisonnable, et si le bruit reste borné ; elles ne disent pas si un
thème a un sens pour un lecteur (« france · licences · canadien » a une silhouette correcte).
D'où la relecture humaine d'un échantillon :

```bash
# un article par thème, faits divers compris (reproductible : même run = même échantillon)
docker compose exec -T app python -m gazette.evaluation echantillon > docs/relectures/AAAA-MM-JJ.csv
# remplir bien_place (oui / non) et commentaire, puis enregistrer :
docker compose exec -T app python -m gazette.evaluation relecture --par leon < docs/relectures/AAAA-MM-JJ.csv
```

Résultat dans la table `relectures` (`run_id`, `article_id`, `bien_place`, `par_qui`) ; la
commande affiche aussi la précision pondérée par la taille des thèmes (§6). Le CSV reste dans
`docs/relectures/` (titres seulement, conforme au bornage).
Échantillons : `docs/relectures/2026-12-01-d336d080.csv` (9/10), `docs/relectures/2026-12-02.csv` (9/10) et `docs/relectures/2026-12-03.csv` (9/11, premier tirage stratifié, pondérée 90,0 %), enregistrés en base (voir §6).

## 8. Registre des versions

Table `versions_modele` (migration 004) : `version` (sha256 court du contenu de
`clustering.yaml`), `params`, `statut` (`candidat`, `production`, `retiree`, `recalee`),
`run_id` (run d'évaluation au déploiement), `promue_le`, `par_qui`. Une seule version en
`production` (index unique). Chaque action est tracée dans `registre_journal`.

« Quelle version tourne ce matin et avec quels paramètres ? » :

```sql
SELECT version, promue_le, par_qui, params FROM versions_modele WHERE statut = 'production';
```

ou `docker compose exec app python -m gazette.registre en-service` ; l'historique :
`python -m gazette.registre historique`.

## 9. Circuit de promotion

```
PR (clustering.yaml ou evaluation.yaml)
  → CI « test » : lint + tests
  → CI « evaluation » : base jetable, 1 passage de collecte (12 flux), nettoyage,
    regroupement avec la config de la PR, garde-fous → recalé = CI rouge = pas de merge
  → merge sur main → CI « image » (tag <date>-<sha>)
  → déploiement : GIT_SHA=$(git rev-parse --short HEAD) docker compose up -d --build app
  → au démarrage, `registre deployer` : config de l'image nouvelle ? → « candidat »,
    évaluée sur les vraies données des dernières 24 h → promue « production » (ou « recalee »,
    la production ne change pas)
  → le run de 7 h lit la version en production
```

Personne ne modifie la base à la main pour promouvoir : la promotion est la conséquence du
merge, tracée dans le journal avec le commit de l'image (`par_qui = deploiement image <sha>`).
Une version déjà connue n'est jamais re-promue au redémarrage : un retour arrière tient.

**Limite de l'évaluation en CI** : un passage de collecte donne les articles présents dans
les flux à ce moment-là (417 le 01/12 à 14 h 30), pas 24 h complètes ; d'où la seconde
évaluation, sur les vraies 24 h, au déploiement. Chaque push sur une PR refait 12 requêtes
aux sites (même collecteur, robots.txt respecté).

## 10. Retour arrière

```bash
docker compose exec app python -m gazette.registre retour-arriere --par leon   # version précédente
docker compose exec app python -m gazette.registre promouvoir <version> --par leon  # revenir à une version
```

Effet immédiat sur le run suivant (le pipeline lit le registre à chaque run), sans
reconstruire l'image. Tracé dans `registre_journal` (`retour_arriere`, `retiree`, `promue`).

**Testé le 01/12/2026** sur une copie de la base (`bin/essai-registre`, rejouable) :
v1 `cc257fe85668` (config actuelle) promue, v2 `48ec8a5e9e12` (`min_cluster_size` 4) promue,
v3 `eefbf3e1db98` (3 thèmes) **recalée** (« nb_themes 3 < 5 ») et production inchangée,
redémarrage avec v2 sans effet, retour arrière v2 → v1, puis retour à v2. Journal obtenu :

```
cc257fe85668  candidat        deploiement image essai  config de l'image déployée
cc257fe85668  promue          deploiement image essai  évaluée par le run … : ok
48ec8a5e9e12  candidat        deploiement image essai  config de l'image déployée
cc257fe85668  retiree         deploiement image essai  remplacée par 48ec8a5e9e12
48ec8a5e9e12  promue          deploiement image essai  évaluée par le run … : ok
48ec8a5e9e12  retiree         essai                    remplacée par cc257fe85668
cc257fe85668  retour_arriere  essai                    retour depuis 48ec8a5e9e12
cc257fe85668  retiree         essai                    remplacée par 48ec8a5e9e12
48ec8a5e9e12  promue          essai
```

À refaire sur la vraie base après le merge (démonstration en séance).

## 11. Limites connues

- Le premier run a mis **9 min 38 s** pour vectoriser 944 articles (mesuré), bien plus que
  prévu ; cause non identifiée (CPU alloué à Docker Desktop ? construction d'image en
  parallèle ?). Les runs suivants ne vectorisent que les nouveaux articles (43 : 4 s).

- La version du **code** n'est pas dans `runs` ; depuis le TD 6, le commit de l'image est
  dans `registre_journal.par_qui` (variable `GIT_SHA` passée au build ; « locale » sinon).
- Modifier `config/clustering.yaml` reconstruit la couche Docker du modèle (re-téléchargement).
- Le cache `embeddings` n'est pas purgé : à aligner sur la rétention de `articles_propres` (1 an).
