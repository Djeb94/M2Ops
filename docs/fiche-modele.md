# Fiche modèle : thèmes du jour

| | |
|---|---|
| **Nom** | Regroupement des articles du jour en thèmes (« La gazette ») |
| **Version en service** | celle que le registre marque `production` : `python -m gazette.registre en-service` |
| **Code** | `src/gazette/themes.py` (regroupement, nommage), `evaluation.py`, `registre.py` |
| **Paramètres** | `config/clustering.yaml` (proposition) ; copie en service dans `versions_modele.params` |
| **Responsables** | Léon NGUYEN, Gaël DJEBAR |

## Ce que fait le modèle

Chaque matin à 7 h (heure de Paris), il prend les articles propres des dernières 24 h et :

1. **vectorise** titre + extrait avec `paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions,
   ONNX sur CPU via fastembed, modèle figé dans l'image, aucun accès réseau) ;
2. **regroupe** avec HDBSCAN (`min_cluster_size` 5, `min_samples` 2) ;
3. **sélectionne** les 10 plus gros groupes comme « thèmes du jour » ; met à part les faits
   divers (thème 0) d'après la rubrique ; le reste devient « autres sujets » ;
4. **nomme** chaque thème avec les mots présents dans le plus d'articles du groupe et le
   moins ailleurs (pas de LLM) ;
5. **s'évalue** (garde-fous, dérive) et n'écrit les thèmes que s'il n'est pas recalé.

Ce qu'il ne fait pas : pas d'apprentissage (aucun fine-tuning, aucun paramètre appris
d'un jour sur l'autre), pas de résumé, pas de classement par importance éditoriale.

## Données

- **Entrée** : `articles_propres` (titre, extrait ≤ 300 caractères, rubrique) publiés dans
  les 24 h, issus de 12 flux RSS (sources.csv, robots.txt et CGU respectés). Environ
  1 000 articles par jour (984 le 01/12/2026).
- **Aucune donnée personnelle** traitée en tant que telle ; les titres peuvent citer des
  personnalités publiques.
- **Traçabilité** : chaque run garde la fenêtre, le nombre d'articles et le hash de
  l'entrée (`runs`).

## Métriques (sans vérité terrain)

| Métrique | Sens | Seuil (`config/evaluation.yaml`) | Run du 01/12 (`d336d080`) |
|---|---|---|---|
| `nb_themes` | thèmes du jour | ≥ 5 (garde-fou) | 10 |
| `part_plus_gros_theme` | pas un thème géant | ≤ 25 % (garde-fou) | non mesurée (TD 5)¹ |
| `part_bruit` | bruit HDBSCAN | ≤ 80 % (garde-fou) | non mesurée (TD 5)¹ |
| `silhouette` | séparation des thèmes (cosinus) | ≥ 0,15 garde-fou ; < 0,25 = alerte de dérive | 0,362 |
| `part_hors_themes` | autres sujets + faits divers | > 85 % = alerte de dérive | 74,8 % |
| relecture humaine | un article par thème (11) depuis le 03/12 ; bien placés, et précision pondérée par la taille des thèmes | pas de seuil (à fixer après quelques relectures) | 9/10 (01/12), 9/10 (02/12, run `08c6886d`) ; pondérée 93,2 % et 91,0 % (4 groupes relus sur 11) ; **9/11 (03/12, run `8766a5e1`, 11 groupes relus), pondérée 90,0 %** |

¹ Métriques ajoutées au TD 6. Mesurées le 01/12 à 14 h 30 par l'évaluation CI en local
(un passage de collecte, 405 articles dans la fenêtre) : plus gros thème 4,9 %, bruit 56,5 %,
silhouette 0,342, hors thèmes 68,9 %, verdict ok.

## Limites connues

- Les 10 thèmes couvrent environ **un quart** des articles ; le reste (sujets isolés,
  surtout locaux) n'a pas de thème.
- Un thème peut être cohérent pour les métriques et peu parlant pour un lecteur
  (« france · licences · canadien » le 01/12 : sécurité / cyber, nom mal choisi).
- Les faits divers sans rubrique « faits divers » (fréquent dans la presse nationale :
  rubrique « société ») restent dans les autres sujets ou dans un thème.
- La silhouette baisse mécaniquement quand on élargit les thèmes : elle compare des
  réglages sur une même journée, pas deux journées entre elles.
- L'évaluation en CI porte sur un seul passage de collecte (≈ 400 articles), pas 24 h.
- Pas de stabilité mesurée d'un jour à l'autre (les thèmes n'ont pas d'identité suivie).

## Qui décide d'une promotion

- **Proposer** : n'importe qui de l'équipe, par une PR qui modifie `config/clustering.yaml`
  (ou les seuils de `config/evaluation.yaml`), avec la raison dans la description.
- **Valider** : l'autre membre du binôme relit et merge la PR ; la CI doit être verte
  (tests + évaluation sur une collecte fraîche). Personne ne merge sa propre PR.
- **Promouvoir** : automatique au déploiement suivant le merge, si l'évaluation sur les
  vraies 24 h passe (`registre deployer`).
- **Revenir en arrière** : quiconque constate un problème (verdict `revue`, alerte Discord,
  relecture) lance `python -m gazette.registre retour-arriere --par <nom>` et le signale à
  l'autre ; la correction passe ensuite par une PR.
