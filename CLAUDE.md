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
./bin/test et les commandes git. Avant chaque modification, explique en 2-3
phrases le « pourquoi » pour qu'on puisse le défendre devant le jury. Après un
bloc important, une question de vérification avec sa réponse.
N'invente jamais une mesure, un résultat ou une entrée de journal.
Avant de toucher une décision existante, lis docs/decisions.md.
Ne crée aucune migration sans demander : Gaël gère migrations/.

## Conventions
- Une branche par sujet, PR, CI verte, merge, puis `git switch main && git pull`.
- Tests : `./bin/test` (dans Docker, identique sur les deux postes).
- Lire le brut : `docker compose exec app ...` (le brut vit dans le volume `bruts`).
- macOS : le projet est dans Documents (iCloud) ; ne pas lancer pytest hors Docker.

## État au 30/11 (TD 4 en cours)
Fait : 12 sources, état en base, sommeil après 3 échecs ; docs/qualite.md (règles
observées) ; normalise.separer_prefixe ; regles.py R01-R03 ; migration 002.
Reste : normaliser(item), regles.toml (activer/désactiver), comptage par règle,
dédoublonnage D01/D02, tâche Prefect → articles_propres/rejets, rapport quotidien,
contrôles + alerte Discord.