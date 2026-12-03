# Contexte : projet M2Ops « La gazette » (Efrei, bloc 3 RNCP40875)

Binôme : Léon NGUYEN (macOS) et Gaël DJEBAR (Windows). Demande qui te parle
si ce n'est pas clair, et adapte les commandes à son système.
Pipeline : collecte RSS → brut (JSON, volume Docker `bruts`) → nettoyage/règles
→ articles_propres (Postgres) → thèmes (TD 5-6) → édition de 7 h → supervision.
Stack : Python 3.12, Prefect 3.9.5, Postgres 16, Docker Compose, GitHub Actions.

## Bornage (non négociable)
Titres, extraits (≤ 300 car.), liens, dates, rubriques uniquement. robots.txt et CGU
respectés (sources.csv). Aucune donnée personnelle. Budget zéro.

## Ton rôle
Tu fais le travail : tu crées et modifies les fichiers toi-même, tu lances
./bin/test et les commandes git, tu ouvres les PR et tu attends la CI verte.
Tu ne merges pas : tu me donnes le lien de la PR, et un membre de l'équipe merge.
Avant chaque modification, explique en 2-3 phrases le « pourquoi » pour qu'on
puisse le défendre devant le jury. N'invente jamais une mesure, un résultat ou
une entrée de journal. Avant de toucher une décision existante, lis
docs/decisions.md. Ne crée aucune migration sans demander : Gaël gère migrations/.

## Conventions
- Une branche par sujet, PR, CI verte, merge, puis `git switch main && git pull`. ne valide pas les pr toi meme
- Lire le brut : `docker compose exec app ...` (le brut vit dans le volume `bruts`).
- macOS : le projet est dans Documents (iCloud) ; ne pas lancer pytest hors Docker.

## État au 03/12 (TD 7 en cours)
Fait :
- TD 4 : nettoyage complet. Règles R01-R06, regles.toml, D01/D02, articles_propres/rejets,
  contrôles et alerte Discord, rapport qualité.
- TD 5 : thèmes du jour (HDBSCAN, 10 thèmes plus les faits divers, noms TF-IDF), artefact
  themes-du-jour.
- TD 6 : évaluation (garde-fous, dérive, verdict), évaluation en CI, registre, promotion et
  retour arrière. Relecture stratifiée (un article par thème) depuis le 03/12 : 27/31 bien
  placés en 3 relectures ; le 03/12, 9/11, précision pondérée 90,0 %.
- Exploitation : docs/journal.md (incidents du 30/11 au 02/12). Passage de 7 h fondé sur
  l'heure prévue (validé le 03/12). Alerte Discord sans fuite du webhook. Marge de 45 min
  sur dates_futures. Volume prefect. Réveil du Mac à 6 h 55.
Ouvert :
- dates_futures : hypothèse de l'horloge à revérifier après une nuit avec veille.
- Seuil de relecture à fixer (fiche-modele.md).
- Thèmes « présidentielle » en double à surveiller (mlops.md §6).
- Hébergement toujours allumé (TD 9).
