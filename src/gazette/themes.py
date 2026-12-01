"""Thèmes du jour : regroupement k-means (ou HDBSCAN), nommage par mots discriminants, run tracé en base.

Paramètres : config/clustering.yaml. Lancé par le pipeline (flow « themes », passage de 7 h).
"""

import hashlib
import json
import statistics
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import yaml
from sklearn.cluster import HDBSCAN, KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score

from gazette import embeddings

RACINE = Path(__file__).resolve().parents[2]  # /app dans l'image Docker
CONFIG = RACINE / "config" / "clustering.yaml"
MOTS_VIDES = RACINE / "config" / "mots_vides_fr.txt"
BRUIT = -1  # article rattaché à aucun groupe (HDBSCAN seulement ; k-means n'en a pas)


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
        h.update(f"{a['id']}|{a['titre']}|{a.get('resume') or ''}\n".encode())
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
    """Mots les plus discriminants de chaque groupe (TF-IDF : un document = un groupe)."""
    groupes = sorted(set(etiquettes.tolist()) - {BRUIT})
    if not groupes:
        return {}
    docs = [" ".join(t for t, e in zip(textes, etiquettes, strict=True) if e == g)
            for g in groupes]
    tfidf = TfidfVectorizer(stop_words=vides, token_pattern=r"(?u)\b[^\W\d_]{3,}\b")
    poids = tfidf.fit_transform(docs).toarray()
    vocab = tfidf.get_feature_names_out()
    return {g: [str(vocab[i]) for i in poids[k].argsort()[::-1][:nb_mots] if poids[k, i] > 0]
            for k, g in enumerate(groupes)}


def resume_markdown(run_id: str, m: dict, lignes: list[tuple[int, str, list[str]]]) -> str:
    """Artefact Prefect « themes-du-jour » : métriques du run puis thèmes (taille, nom, mots)."""
    tete = (f"Run `{run_id}` : {m['nb_themes']} thèmes, taille médiane {m['taille_mediane']},"
            f" bruit {m['part_bruit']:.0%}, silhouette {m['silhouette']}\n\n"
            "| taille | nom | mots-clés |\n|---|---|---|")
    return "\n".join([tete, *(f"| {t} | {n} | {', '.join(mc)} |" for t, n, mc in lignes)])


# --- Base de données et orchestration d'un run ---

def themes_du_run(conn, run_id: str) -> list[tuple[int, str, list[str]]]:
    return conn.execute(
        "SELECT taille, nom, mots_cles FROM themes WHERE run_id = %s ORDER BY taille DESC, numero",
        (run_id,),
    ).fetchall()


def articles_fenetre(conn, debut: datetime, fin: datetime) -> list[dict]:
    curseur = conn.execute(
        "SELECT id, titre, resume FROM articles_propres"
        " WHERE coalesce(publie_le, recupere_le) > %s AND coalesce(publie_le, recupere_le) <= %s"
        " ORDER BY id",
        (debut, fin),
    )
    return [{"id": i, "titre": t, "resume": r} for i, t, r in curseur]


def produire_themes(conn, run_id: str, maintenant: datetime, cfg: dict,
                    encodeur: embeddings.Encodeur) -> dict:
    """Un run complet : fenêtre -> vecteurs (cache) -> groupes -> noms -> tables. Renvoie les métriques."""
    fin = maintenant
    debut = fin - timedelta(hours=cfg["fenetre_heures"])
    articles = articles_fenetre(conn, debut, fin)
    conn.execute(
        "INSERT INTO runs (run_id, fenetre_debut, fenetre_fin, nb_articles, hash_entree,"
        " modele, modele_version, params) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        (run_id, debut, fin, len(articles), hash_entree(articles), encodeur.modele,
         encodeur.version, json.dumps(cfg)),
    )
    try:
        ids = [a["id"] for a in articles]
        vecteurs, nouveaux = embeddings.vectoriser(
            articles, encodeur.encoder, embeddings.charger_cache(conn, ids, encodeur.modele))
        embeddings.sauver_cache(conn, nouveaux, encodeur.modele)
        etiquettes = regrouper(vecteurs, cfg["regroupement"])
        mots = nommer([embeddings.texte(a) for a in articles], etiquettes, mots_vides(),
                      cfg["nommage"]["nb_mots_cles"])
        m = metriques(vecteurs, etiquettes) | {"vecteurs_calcules": len(nouveaux)}
        with conn.transaction(), conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO themes (run_id, numero, nom, mots_cles, taille)"
                " VALUES (%s, %s, %s, %s, %s)",
                [(run_id, g, " · ".join(mc[: cfg["nommage"]["nb_mots_nom"]]), mc,
                  int((etiquettes == g).sum())) for g, mc in mots.items()],
            )
            cur.executemany(
                "INSERT INTO articles_themes (run_id, article_id, numero) VALUES (%s, %s, %s)",
                [(run_id, i, None if e == BRUIT else int(e))
                 for i, e in zip(ids, etiquettes, strict=True)],
            )
            cur.execute(
                "UPDATE runs SET statut = 'ok', termine_le = now(), metriques = %s"
                " WHERE run_id = %s", (json.dumps(m), run_id),
            )
        return m
    except Exception:
        conn.execute("UPDATE runs SET statut = 'echec', termine_le = now() WHERE run_id = %s",
                     (run_id,))
        raise
