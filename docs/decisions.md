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
