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
