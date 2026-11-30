# Qualité des données

Ce document liste les règles qui écartent un item du brut avant la table
`articles_propres`, et les contrôles vérifiés après chaque passage.
Constats faits le 30/11/2026 sur 610 items bruts (12 sources).

## 1. Normalisation (on corrige, on ne rejette pas)

| Transformation | Pourquoi | Exemple observé |
|---|---|---|
| HTML et entités retirés du titre et de l'extrait | les flux en contiennent | — |
| Espaces multiples réduits | lisibilité, comparaison des titres | — |
| Préfixe de rubrique retiré du titre | `Justice. Financement libyen…` | groupe EBRA, Nice-Matin |
| Rubrique en minuscules, sans accents | `Société` / `societe`, `Monde` / `monde` | 12 sources, 2 à 4 graphies par rubrique |
| Date en UTC | comparaison entre sources | déjà fait à la collecte |
| Extrait borné à N caractères | bornage : extrait court | 300 caractères (≈ 2 phrases ; assez pour le TD 5) |

## 2. Règles d'exclusion

| Id | Ce qu'elle écarte | Pourquoi | Exemple observé | Nb au 30/11 |
|---|---|---|---|---|
| R01_gabarit | titre contenant `$content` | page de gabarit non rendue | `Vidéo. $content.TitleNoTags` | ≥ 2 |
| R02_video | titre commençant par `VIDÉO.` / `VIDEO.` / `Vidéo.` | le lien mène à une vidéo, pas à un article ; limite : perd quelques vraies infos, taux suivi dans le rapport | `VIDÉO. Plafonds effondrés…` | à mesurer |
| R03_programme_tv | titre contenant « programme télé » / « programme TV » | pas une information | « …notre programme télé et podcast de la semaine » | 1 |
| R04_horoscope | rubrique `horoscope` | pas une information | non observé au 30/11 | 0 |
| R05_publi | rubrique ou titre ancré : « publi-communiqué », « contenu sponsorisé », « en partenariat avec » | contenu payé | non observé au 30/11 | 0 |
| R06_jeux | rubrique `jeux` | pas une information | non observé au 30/11 | 0 |
| D01_doublon_exact | même lien, ou même titre normalisé, déjà gardé | même article publié par deux titres d'un groupe | Sarkozy, Trogneux, Mabille ×2 (EBRA) | à mesurer |
| D02_doublon_approx | Jaccard des mots des titres ≥ 0,7 (paire Rima Hassan ≈ 0,76) | même dépêche, titre retouché | « Rima Hassan condamnée… » / « Paris. Apologie… : Rima Hassan condamnée… » | à mesurer |

Les règles sont appliquées dans l'ordre ; un item rejeté garde l'id de la
première règle qui l'écarte (table `rejets`).

**Activer / désactiver** : table `regles` (migration 003), lue à chaque passage, sans rebuild.
Toute modification est notée au § 5 (la base ne garde pas l'historique, Git si) :
```sql
UPDATE regles SET actif = false, pourquoi = '<raison>', modifie_le = now() WHERE id = 'R02_video';
```

**Combien chaque règle écarte** (depuis le début, puis pour le dernier passage) :
```sql
SELECT regle, count(*) AS rejetes FROM rejets GROUP BY regle ORDER BY rejetes DESC;
SELECT regle, count(*) AS rejetes FROM rejets
WHERE run_id = (SELECT run_id FROM rejets ORDER BY traite_le DESC LIMIT 1)
GROUP BY regle ORDER BY rejetes DESC;
```

## 3. Règles écartées et faux positifs

Une recherche naïve sur les mots-clés (« concours », « jeu », « partenaire »)
aurait rejeté de vrais articles : « concours Miss France », « le jeu des
adversaires des Bleus », « les partenaires d'Antoine Dupont ». Les règles
sont donc ancrées (début du titre, rubrique), jamais « le mot apparaît ».

Le même sujet traité par plusieurs journaux (les élections en Espagne,
3 articles) n'est pas un doublon : c'est le regroupement par thèmes (TD 5).

## 4. Contrôles après chaque passage

| Contrôle | Seuil | Constat au 30/11 |
|---|---|---|
| Aucun titre vide | 0 | 0 |
| Aucun encodage cassé (`Ã©`, `â€`) | 0 | 0 |
| Aucune date dans le futur | 0 | 0 |
| Taux de rejet d'une source | ≤ 80 % | à mesurer |

## 5. Journal des ajustements

| Date | Règle | Changement | Pourquoi |
|---|---|---|---|