# Journal de bord

Incidents d'exploitation, du plus ancien au plus récent. Heures de Paris. Seuls des faits
vérifiés (commit, journal Prefect, base, fichier) ; une hypothèse est écrite comme telle.
Sources : historique git ; journaux Prefect, conservés depuis le 01/12 vers 15 h seulement
(voir « Perte de l'historique Prefect ») ; journaux du conteneur `app`, conservés depuis sa
dernière création ; copie des journaux Prefect et de `pmset` faite par Léon le 01/12 à 10 h 07.

## 30/11/2026

### Le Figaro : 403 Access Denied

- **Constat** : 403 « Access Denied » (Akamai) sur le flux du Figaro, observé entre ~12 h 30
  et ~14 h (note de `sources.csv`).
- **Action** : source désactivée à 14 h 15 (`f72efc6`) : on ne contourne pas un blocage
  explicite de l'éditeur. De nouveau 200 à 15 h 16 ; source réactivée à 15 h 19
  (`b61a13e`, PR #13 mergée à 15 h 24). Si le 403 revient, le collecteur met la source en
  sommeil après 3 échecs consécutifs.
- **Statut** : clos. Le Figaro collecté normalement depuis (dernière réussite le 02/12 à 19 h 00).

### Brut illisible : fichiers déchargés par iCloud

- **Constat** : `articles_bruts/` était un dossier du projet monté dans le conteneur. Le
  projet est dans Documents (iCloud) ; iCloud a déchargé des fichiers du brut, d'où des
  erreurs d'entrée/sortie (I/O error) à la lecture.
- **Action** : le brut passe dans un volume Docker nommé `bruts`, hors iCloud (`df4a9df`,
  15 h 41, PR #14 mergée à 15 h 44). On lit le brut avec `docker compose exec app …`.
- **Statut** : clos pour le brut. iCloud a encore gêné le dépôt lui-même les jours suivants
  (fichiers réécrits pendant un changement de branche le 01/12 au matin ; I/O error et
  « mmap failed » le 01/12 vers 14 h) : ne pas lancer pytest hors Docker.

## 01/12/2026

### 20minutes : échec DNS pendant la veille du matin

- **Constat** (copie des journaux Prefect, 01/12 10 h 07) : flow `collecte-source` pour
  20minutes, `NameResolutionError` sur `www.20minutes.fr` ; tentatives à 8 h 43 min 44 s,
  9 h 02 min 22 s et 9 h 18 min 41 s, puis « Retries are exhausted ».
- **Contexte** (copie de `pmset -g log`, même heure) : Sleep à 9 h 02 min 26 s (Maintenance
  Sleep, sur batterie à 94 %), Sleep à 9 h 18 min 41 s, Wake à 9 h 22 min 54 s « due to lid ».
- **Conclusion** : Mac en veille ; les tentatives ont eu lieu pendant de brefs réveils de
  maintenance, sans réseau fiable. Pas une panne de 20minutes.
- **Statut** : clos (même cause que la veille du soir et du 02/12).

### Perte de l'historique Prefect

- **Constat** : les runs du 30/11 et du 01/12 au matin, visibles dans Prefect le 01/12 vers
  10 h, ont disparu ensuite. Le plus ancien run aujourd'hui en base Prefect date du 01/12
  à 15 h 10.
- **Cause** (vérifiée) : jusqu'au 01/12 12 h 20 (`34f0caa`), le service `prefect` n'avait
  pas de volume ; sa base SQLite (`/root/.prefect/prefect.db`, chemin vérifié dans l'image
  `prefecthq/prefect:3.9.5`) vivait dans le conteneur et disparaissait à chaque recréation.
  `34f0caa` monte le volume nommé `prefect` sur `/root/.prefect` (volume créé à 12 h 18).
- **Non établi** : la base actuelle a été créée à 15 h 05, alors que le volume existait
  depuis 12 h 18 ; on ne sait pas ce qui l'a remise à zéro à 15 h 05.
- **Vérification** (02/12 19 h 11) : `docker compose up -d --force-recreate prefect` →
  844 runs avant, 844 après, plus ancien run inchangé ; l'app s'est reconnectée seule et
  le déploiement `collecte-30min` est resté `READY`. La recréation du 01/12 à 15 h 57 avait
  déjà conservé les runs.
- **Statut** : clos.

### Mac en veille : runs gelés de 17 h au lendemain

- **Constat** (journal Prefect) : jusqu'au run de 16 h 30, la collecte démarre à l'heure et
  dure moins d'une minute. À partir du run prévu à 17 h 00 (démarré à 17 h 13, fini le 02/12
  à 02 h 01), les runs démarrent avec jusqu'à 60 min de retard et durent de 40 min à près de
  9 h ; ils se chevauchent toute la nuit. Le pipeline tourne sur le Mac de Léon, qui était en veille.
- **Conséquence** : pendant la veille, Discord n'est pas joignable ; l'échec d'envoi
  de l'alerte fait échouer le flow (voir 02/12, fuite du token).
- **Statut** : voir 02/12 (correctifs et réveil programmé).

## 02/12/2026

### Édition de 7 h ratée : run gelé

- **Constat** (journal Prefect) : le run prévu à 7 h 00 a démarré à 7 h 02 et ne s'est
  terminé qu'à 12 h 12. Le test « passage de 7 h » se faisait à la fin de la collecte, sur
  l'heure courante : à 12 h 12, ce n'était plus 7 h, donc ni rapport quotidien ni thèmes du
  jour. Dans la même nuit, échec de résolution DNS de `www.dna.fr` (run démarré à 3 h 21,
  en échec à 7 h 02).
- **Rattrapage** : rapport quotidien et run de thèmes lancés à la main à 18 h 23 (run
  `08c6886d`, 993 articles des dernières 24 h, verdict ok), puis échantillon de relecture
  `docs/relectures/2026-12-02.csv`. Fenêtre du 01/12 18 h au 02/12 18 h au lieu de 7 h → 7 h.
- **Correctif** : le test porte sur l'heure **prévue** du run
  (`flow_run.scheduled_start_time`). Branche `fix/passage-7h-alerte` (`af8a89c`), PR #28
  mergée à 18 h 37, app recréée à 18 h 43 avec le correctif.
- **Prévention** : réveil programmé du Mac avant 7 h (`pmset repeat wakeorpoweron`), en
  attendant un hébergement toujours allumé (TD 9). Vérifié le 03/12 à 8 h 41 :
  `pmset -g sched` affiche `wakepoweron at 6:55AM every day`.
- **Vérification** (journal Prefect, 03/12) : collecte prévue à 7 h 00, démarrée à
  7 h 00 min 00 s, terminée à 7 h 00 min 59 s (59 s) ; `rapport-quotidien` et `themes`
  terminés dans la foulée ; run de thèmes `8766a5e1`, 10 thèmes, verdict ok.
- **Statut** : clos (03/12).

### Fuite du token du webhook Discord

- **Constat** (journal Prefect) : Discord injoignable pendant la veille ; `alerte.envoyer`
  levait l'exception de `requests`, dont le message contient l'URL complète du webhook,
  token compris. Prefect a stocké ce message dans l'état de 11 runs en échec, du premier
  (démarré le 01/12 à 21 h 50, en échec le 02/12 à 05 h 02) au dernier (02/12 17 h 15).
- **Détection** : 02/12 vers 18 h 20, en analysant l'édition de 7 h ratée.
- **Action** : webhook régénéré le 02/12 ; `.env` modifié à 18 h 28. Vérifié : le token de
  `.env` et celui du conteneur `app` (recréé à 18 h 43) diffèrent du token fuité.
- **Correctif** (même PR #28) : `envoyer()` ne lève plus, renvoie une raison qui ne contient
  jamais l'URL ; une alerte qui échoue ne fait plus échouer le flow.
- **Statut** : clos. L'ancien token reste lisible dans ces 11 runs Prefect, mais il ne
  sert plus.

### Contrôle `dates_futures` en échec

- **Constat** (journal Prefect) : 15 contrôles en échec `dates_futures` (articles dont
  `publie_le` est postérieur à l'heure du contrôle), de 04 h 08 à 17 h 15, de 1 à 30
  articles (1 à 04 h 08, 18 à 15 h 30, 30 à 17 h 15). En base : 94 articles traités le
  02/12 ont `publie_le` après `traite_le`, sur les 12 sources, avec une avance de 1 s à
  29 min 35 s. Uniquement le 02/12 : 0 sur 1 906 articles traités le 01/12 ; 0 au
  contrôle refait à la main le 02/12 à 19 h 10.
- **Hypothèse en cours de vérification** : l'horloge de la VM Docker en retard après la
  veille du Mac (toutes les sources touchées, avance de quelques minutes à 29 min), plutôt
  qu'une erreur des flux. Les horloges du Mac et des conteneurs étaient alignées le 02/12
  à 19 h 02, après le réveil.
- **Vérification prévue** (03/12, juste après le réveil du Mac) : comparer `date -u` sur
  le Mac, `docker compose exec app date -u` et `SELECT now()` dans Postgres.
- **Correctif proposé** : marge de 45 min dans le contrôle, au-dessus des 29 min mesurées
  mais sous 1 h, pour qu'une erreur de fuseau (+1 h) reste visible ; documentée dans
  `qualite.md` §4 ; PR #32. Sur les données du 02/12, le contrôle passe de 94 articles à 0.
  PR #32 mergée le 02/12 à 19 h 40, app redéployée à 19 h 48.
- **Vérification du 03/12** (8 h 41) : horloges alignées : `date -u` sur le Mac et dans le
  conteneur `app` donnent 07:41:29 UTC ; `now()` dans Postgres, lu 11 s plus tard,
  07:41:40 UTC. En base, 0 article traité depuis le 03/12 à 0 h avec `publie_le` après
  `traite_le`.
- **Pourquoi l'hypothèse reste ouverte** : le Mac ne s'est pas mis en veille cette nuit
  (dernière veille au journal `pmset` : 02/12 à 18 h 21, 46 s ; aucune depuis). On n'a
  donc pas reproduit les conditions du 02/12 ; à revérifier après la prochaine nuit avec veille.
- **Statut** : ouvert. Marge de 45 min en place, non traité le jour même (02/12).
