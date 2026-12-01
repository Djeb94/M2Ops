"""Thèmes du jour : HDBSCAN, 10 plus gros groupes, faits divers à part, nommage, run tracé en base.

Paramètres : config/clustering.yaml. Lancé par le pipeline (flow « themes », passage de 7 h).
"""

import hashlib
import json
import re
import statistics
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import yaml
from sklearn.cluster import HDBSCAN, KMeans
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import silhouette_score

from gazette import embeddings, evaluation

RACINE = Path(__file__).resolve().parents[2]  # /app dans l'image Docker
CONFIG = RACINE / "config" / "clustering.yaml"
MOTS_VIDES = RACINE / "config" / "mots_vides_fr.txt"
BRUIT = -1  # avant sélection : bruit HDBSCAN ; après : « autres sujets » (numero NULL en base)
FAITS_DIVERS = 0  # numéro du thème mis à part ; les thèmes du jour sont numérotés 1, 2, …


def charger_config(chemin: Path = CONFIG) -> dict:
    return yaml.safe_load(chemin.read_text(encoding="utf-8"))


def mots_vides(chemin: Path = MOTS_VIDES) -> list[str]:
    """Mots du fichier, commentaires (# jusqu'à la fin de la ligne) retirés."""
    lignes = chemin.read_text(encoding="utf-8").splitlines()
    return sorted({m.lower() for ligne in lignes for m in ligne.split("#")[0].split()})


def hash_entree(articles: list[dict]) -> str:
    """Empreinte des données d'entrée : même hash = mêmes articles, mêmes textes."""
    h = hashlib.sha256()
    for a in sorted(articles, key=lambda a: a["id"]):
        h.update(f"{a['id']}|{a['titre']}|{a.get('resume') or ''}|{a.get('rubrique') or ''}\n"
                 .encode())
    return h.hexdigest()


def regrouper(vecteurs: np.ndarray, cfg: dict) -> np.ndarray:
    """Étiquette de groupe par article, selon cfg["methode"] (kmeans ou hdbscan)."""
    methode = cfg["methode"]
    params = cfg[methode]
    if methode == "kmeans":
        # Nombre de thèmes fixé (10) ; random_state fixe : même entrée -> mêmes thèmes.
        k = min(params["n_clusters"], len(vecteurs))
        if k == 0:
            return np.full(0, BRUIT)
        return KMeans(**(params | {"n_clusters": k})).fit_predict(vecteurs)
    if methode == "hdbscan":
        if len(vecteurs) < params["min_cluster_size"]:
            return np.full(len(vecteurs), BRUIT)
        return HDBSCAN(copy=True, **params).fit_predict(vecteurs)  # copy : vecteurs non modifiés
    raise ValueError(f"méthode de regroupement inconnue : {methode}")


def selectionner(etiquettes: np.ndarray, rubriques: list[str], cfg: dict) -> np.ndarray:
    """Étiquettes finales : FAITS_DIVERS (0), thèmes du jour 1..N du plus gros au plus petit,
    BRUIT pour les autres sujets.

    Faits divers : un article dont la rubrique le dit, et tout groupe dont la majorité des
    articles a une rubrique faits divers ou justice (la rubrique justice seule ne suffit pas
    pour un article : le procès Sarkozy en relève).
    """
    fd = cfg["faits_divers"]
    par_article = np.array([bool(re.search(fd["rubrique_article"], r)) for r in rubriques], bool)
    par_groupe = np.array([bool(re.search(fd["rubrique_groupe"], r)) for r in rubriques], bool)
    sortie = np.full(len(etiquettes), BRUIT)
    groupes = sorted(set(etiquettes.tolist()) - {BRUIT}, key=lambda g: (-(etiquettes == g).sum(), g))
    gardes = []
    for g in groupes:
        dans = etiquettes == g
        if par_groupe[dans].mean() >= fd["part_groupe"]:
            sortie[dans] = FAITS_DIVERS
        else:
            gardes.append(g)
    for rang, g in enumerate(gardes[: cfg["nb_themes"]], start=1):
        sortie[etiquettes == g] = rang
    sortie[par_article] = FAITS_DIVERS
    return sortie


def metriques(vecteurs: np.ndarray, etiquettes: np.ndarray) -> dict:
    groupes = sorted(set(etiquettes.tolist()) - {BRUIT})
    tailles = [int((etiquettes == g).sum()) for g in groupes]
    dans = etiquettes != BRUIT
    silhouette = None  # indéfinie avec moins de 2 groupes
    if len(groupes) >= 2 and dans.sum() > len(groupes):
        silhouette = round(float(silhouette_score(vecteurs[dans], etiquettes[dans],
                                                  metric="cosine")), 3)
    return {"nb_themes": len(groupes),
            "taille_mediane": float(statistics.median(tailles)) if tailles else 0.0,
            "part_bruit": round(float((~dans).mean()), 3) if len(etiquettes) else 0.0,
            "silhouette": silhouette}


def nommer(textes: list[str], etiquettes: np.ndarray, vides: list[str],
           nb_mots: int) -> dict[int, list[str]]:
    """Mots présents dans le plus d'articles du groupe et le moins ailleurs.

    Score d'un mot = part des articles du groupe qui le contiennent - part des autres articles.
    Un mot rare (« pandas » dans 2 articles sur 100) ne nomme plus un groupe.
    """
    groupes = sorted(set(etiquettes.tolist()) - {BRUIT})
    if not groupes:
        return {}
    compteur = CountVectorizer(stop_words=vides, token_pattern=r"(?u)\b[^\W\d_]{3,}\b", binary=True)
    presence = compteur.fit_transform(textes).toarray().astype(bool)
    vocab = compteur.get_feature_names_out()
    noms = {}
    for g in groupes:
        dans = etiquettes == g
        hors = presence[~dans].mean(axis=0) if (~dans).any() else np.zeros(len(vocab))
        score = presence[dans].mean(axis=0) - hors
        ordre = sorted(range(len(vocab)), key=lambda i: (-score[i], vocab[i]))
        noms[g] = [str(vocab[i]) for i in ordre[:nb_mots] if score[i] > 0]
    return noms


def resume_markdown(run_id: str, m: dict, lignes: list[tuple[int, str, list[str]]]) -> str:
    """Artefact Prefect « themes-du-jour » : verdict, métriques du run, puis thèmes."""
    tete = (f"Run `{run_id}` (version `{m.get('version')}`) : verdict **{m.get('verdict')}**"
            + (f" ({' ; '.join(m['raisons'])})" if m.get("raisons") else "") + "\n\n"
            f"{m.get('nb_articles')} articles, {m.get('groupes_trouves')} groupes trouvés ;"
            f" {m['nb_themes']} thèmes, taille médiane {m['taille_mediane']},"
            f" hors thèmes {m['part_hors_themes']:.0%} (dont faits divers"
            f" {m.get('part_faits_divers', 0):.0%}), bruit {m['part_bruit']:.0%},"
            f" plus gros thème {m['part_plus_gros_theme']:.0%}, silhouette {m['silhouette']}\n\n"
            "| taille | nom | mots-clés |\n|---|---|---|")
    return "\n".join([tete, *(f"| {t} | {n} | {', '.join(mc)} |" for t, n, mc in lignes)])


# --- Base de données et orchestration d'un run ---

def themes_du_run(conn, run_id: str) -> list[tuple[int, str, list[str]]]:
    return conn.execute(
        "SELECT taille, nom, mots_cles FROM themes WHERE run_id = %s"
        " ORDER BY numero = 0, taille DESC, numero",  # faits divers (0) en dernier
        (run_id,),
    ).fetchall()


def articles_fenetre(conn, debut: datetime, fin: datetime) -> list[dict]:
    curseur = conn.execute(
        "SELECT id, titre, resume, rubrique FROM articles_propres"
        " WHERE coalesce(publie_le, recupere_le) > %s AND coalesce(publie_le, recupere_le) <= %s"
        " ORDER BY id",
        (debut, fin),
    )
    return [{"id": i, "titre": t, "resume": r, "rubrique": rub} for i, t, r, rub in curseur]


def calculer(articles: list[dict], vecteurs: np.ndarray, cfg: dict) -> tuple[np.ndarray, dict, dict]:
    """(étiquettes finales, mots-clés par thème, métriques). Sans base : partagé par le
    pipeline, le déploiement et la CI."""
    groupes = regrouper(vecteurs, cfg["regroupement"])
    etiquettes = selectionner(groupes, [a.get("rubrique") or "" for a in articles],
                              cfg["selection"])
    mots = nommer([embeddings.texte(a) for a in articles], etiquettes, mots_vides(),
                  cfg["nommage"]["nb_mots_cles"])
    # Silhouette et tailles sur les thèmes du jour seulement (faits divers et autres = hors thèmes).
    m = metriques(vecteurs, np.where(etiquettes == FAITS_DIVERS, BRUIT, etiquettes))
    n = len(etiquettes)
    tailles = [int((etiquettes == g).sum()) for g in set(etiquettes.tolist()) - {BRUIT, FAITS_DIVERS}]
    m["part_hors_themes"] = m.pop("part_bruit")
    m |= {"part_bruit": round(float((groupes == BRUIT).mean()), 3) if n else 0.0,  # bruit HDBSCAN
          "part_plus_gros_theme": round(max(tailles) / n, 3) if tailles else 0.0,
          "part_faits_divers": round(float((etiquettes == FAITS_DIVERS).mean()), 3) if n else 0.0,
          "groupes_trouves": len(set(groupes.tolist()) - {BRUIT})}
    return etiquettes, mots, m


def produire_themes(conn, run_id: str, maintenant: datetime, cfg: dict,
                    encodeur: embeddings.Encodeur, seuils: dict, version: str | None = None,
                    declencheur: str = "pipeline", ecrire: bool = True) -> dict:
    """Un run : fenêtre -> vecteurs (cache) -> groupes -> noms -> évaluation -> tables.

    Le verdict est enregistré sur le run. Les thèmes ne sont écrits que si `ecrire` et si le
    run n'est pas recalé. Renvoie les métriques, le verdict et ses raisons.
    """
    fin = maintenant
    debut = fin - timedelta(hours=cfg["fenetre_heures"])
    articles = articles_fenetre(conn, debut, fin)
    conn.execute(
        "INSERT INTO runs (run_id, fenetre_debut, fenetre_fin, nb_articles, hash_entree,"
        " modele, modele_version, params, version, declencheur, seuils)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (run_id, debut, fin, len(articles), hash_entree(articles), encodeur.modele,
         encodeur.version, json.dumps(cfg), version, declencheur, json.dumps(seuils)),
    )
    try:
        ids = [a["id"] for a in articles]
        vecteurs, nouveaux = embeddings.vectoriser(
            articles, encodeur.encoder, embeddings.charger_cache(conn, ids, encodeur.modele))
        embeddings.sauver_cache(conn, nouveaux, encodeur.modele)
        etiquettes, mots, m = calculer(articles, vecteurs, cfg)
        m["vecteurs_calcules"] = len(nouveaux)
        # La dérive se juge sur l'historique du pipeline seulement (pas en CI ni au déploiement).
        avant = (evaluation.precedents(conn, fin, seuils["derive"]["runs_consecutifs"] - 1)
                 if declencheur == "pipeline" else [])
        verdict, raisons = evaluation.juger(m, seuils, avant)
        with conn.transaction(), conn.cursor() as cur:
            if ecrire and verdict != evaluation.RECALE:
                cur.executemany(
                    "INSERT INTO themes (run_id, numero, nom, mots_cles, taille)"
                    " VALUES (%s, %s, %s, %s, %s)",
                    [(run_id, g, "faits divers" if g == FAITS_DIVERS
                      else " · ".join(mc[: cfg["nommage"]["nb_mots_nom"]]), mc,
                      int((etiquettes == g).sum())) for g, mc in mots.items()],
                )
                cur.executemany(
                    "INSERT INTO articles_themes (run_id, article_id, numero) VALUES (%s, %s, %s)",
                    [(run_id, i, None if e == BRUIT else int(e))
                     for i, e in zip(ids, etiquettes, strict=True)],
                )
            cur.execute(
                "UPDATE runs SET statut = 'ok', termine_le = now(), metriques = %s,"
                " verdict = %s, raisons = %s WHERE run_id = %s",
                (json.dumps(m), verdict, raisons, run_id),
            )
        return m | {"nb_articles": len(articles), "verdict": verdict, "raisons": raisons}
    except Exception:
        conn.execute("UPDATE runs SET statut = 'echec', termine_le = now() WHERE run_id = %s",
                     (run_id,))
        raise
