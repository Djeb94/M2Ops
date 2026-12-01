"""Vectorisation sur dix vrais titres (30/11/2026), avec le modèle embarqué dans l'image."""

import numpy as np
import pytest

from gazette.embeddings import Encodeur, texte, vectoriser
from gazette.themes import charger_config

TITRES = [
    "Rima Hassan condamnée à six mois de prison avec sursis pour apologie du terrorisme",
    "Apologie du terrorisme : Rima Hassan condamnée à six mois de prison avec sursis",
    "Espagne : vers une mobilisation record aux élections législatives",
    "Législatives en Espagne : la droite et l’extrême droite ont la majorité absolue",
    "Jean-Michel Trogneux, le frère de Brigitte Macron est mort à l’âge de 81 ans",
    "Nvidia va renforcer le contrôle de l'utilisation de ses puces à l'étranger",
    "Violences avant OM-Levski Sofia : le parquet bulgare ouvre une enquête",
    "Hausse du Smic, prix du gaz, heures creuses : ce qui change au 1er décembre",
    "Guerre en Ukraine : Zelensky discute de garanties de sécurité avec les États-Unis",
    "Procès d’Émilie König : l’ancienne djihadiste condamnée à 16 ans de réclusion",
]
ARTICLES = [{"id": f"a{i}", "titre": t, "resume": ""} for i, t in enumerate(TITRES)]


@pytest.fixture(scope="module")
def encodeur():
    cfg = charger_config()["embeddings"]
    return Encodeur(cfg["modele"], cfg["dossier_modeles"])


def test_dix_articles_un_vecteur_norme_chacun(encodeur):
    vecteurs, nouveaux = vectoriser(ARTICLES, encodeur.encoder, cache={})
    assert vecteurs.shape == (10, 384) and len(nouveaux) == 10
    assert np.allclose(np.linalg.norm(vecteurs, axis=1), 1, atol=1e-5)
    assert encodeur.version != "inconnue"


def test_le_cache_evite_tout_recalcul(encodeur):
    _, cache = vectoriser(ARTICLES, encodeur.encoder, cache={})
    appels = []

    def compte(textes):
        appels.append(len(textes))
        return encodeur.encoder(textes)

    vecteurs, nouveaux = vectoriser(ARTICLES, compte, cache=cache)
    assert appels == [] and nouveaux == {} and vecteurs.shape == (10, 384)


def test_deux_titres_du_meme_evenement_sont_proches(encodeur):
    v, _ = vectoriser(ARTICLES, encodeur.encoder, cache={})
    assert v[0] @ v[1] > v[0] @ v[5]  # Rima Hassan ×2 plus proches que Rima Hassan / Nvidia


def test_texte_titre_puis_extrait():
    assert texte({"titre": "Un titre", "resume": "Un extrait"}) == "Un titre. Un extrait"
    assert texte({"titre": "Un titre", "resume": None}) == "Un titre."
