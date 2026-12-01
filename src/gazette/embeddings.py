"""Vectorisation titre + extrait, avec cache (table embeddings) pour ne jamais recalculer."""

from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path

import numpy as np


def texte(article: dict) -> str:
    """Ce qui est vectorisé : le titre, puis l'extrait (déjà borné à 300 caractères)."""
    return f"{article['titre']}. {article.get('resume') or ''}".strip()


class Encodeur:
    """Le modèle d'embeddings, chargé depuis le dossier où l'image Docker l'a téléchargé."""

    def __init__(self, modele: str, dossier: str | Path):
        from fastembed import TextEmbedding  # import tardif : le reste du pipeline s'en passe

        self.modele = modele
        self._modele = TextEmbedding(model_name=modele, cache_dir=str(dossier))
        self.version = f"{revision(dossier)} fastembed={version('fastembed')}"

    def encoder(self, textes: list[str]) -> np.ndarray:
        """Vecteurs normalisés (norme 1) : distance euclidienne et cosinus classent pareil."""
        v = np.array(list(self._modele.embed(textes)), dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def revision(dossier: str | Path) -> str:
    """Révision Hugging Face du modèle téléchargé (nom du dossier snapshots/<révision>)."""
    snapshots = sorted(p.name for p in Path(dossier).glob("*/snapshots/*"))
    return snapshots[0][:12] if snapshots else "inconnue"


def vectoriser(
    articles: list[dict], encoder: Callable[[list[str]], np.ndarray], cache: dict[str, np.ndarray]
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """(vecteurs dans l'ordre des articles, nouveaux vecteurs à mettre en cache).

    Seuls les articles absents du cache passent par le modèle.
    """
    manquants = [a for a in articles if a["id"] not in cache]
    nouveaux = {}
    if manquants:
        nouveaux = dict(zip((a["id"] for a in manquants),
                            encoder([texte(a) for a in manquants]), strict=True))
    tous = cache | nouveaux
    if not articles:
        return np.empty((0, 0), dtype=np.float32), nouveaux
    return np.stack([tous[a["id"]] for a in articles]), nouveaux


# --- Base de données ---

def charger_cache(conn, ids: list[str], modele: str) -> dict[str, np.ndarray]:
    lignes = conn.execute(
        "SELECT article_id, vecteur FROM embeddings WHERE modele = %s AND article_id = ANY(%s)",
        (modele, ids),
    )
    return {i: np.array(v, dtype=np.float32) for i, v in lignes}


def sauver_cache(conn, nouveaux: dict[str, np.ndarray], modele: str) -> None:
    if nouveaux:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO embeddings (article_id, modele, vecteur) VALUES (%s, %s, %s)"
                " ON CONFLICT DO NOTHING",
                [(i, modele, v.tolist()) for i, v in nouveaux.items()],
            )
