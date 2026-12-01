"""Regroupement, nommage, métriques et empreinte : sans base ni modèle."""

import numpy as np
import pytest

from gazette.themes import (
    BRUIT,
    FAITS_DIVERS,
    charger_config,
    hash_entree,
    metriques,
    mots_vides,
    nommer,
    regrouper,
    selectionner,
)


def blocs(rng):
    """3 groupes serrés de 5 vecteurs + 2 points isolés, normalisés."""
    centres = np.eye(8)[:3] * 10
    points = [c + rng.normal(0, 0.05, 8) for c in centres for _ in range(5)]
    points += [rng.normal(0, 1, 8) * 5 for _ in range(2)]
    v = np.array(points)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_config_complete():
    cfg = charger_config()
    assert cfg["fenetre_heures"] == 24
    r = cfg["regroupement"]
    assert r["methode"] == "hdbscan" and cfg["selection"]["nb_themes"] == 10
    assert {"min_cluster_size", "min_samples", "metric"} <= set(r["hdbscan"])


def _cfg(methode: str, **params) -> dict:
    return {"methode": methode, methode: params}


def test_kmeans_nombre_de_themes_fixe_sans_bruit_et_reproductible():
    v = blocs(np.random.default_rng(0))
    cfg = _cfg("kmeans", n_clusters=3, n_init=10, random_state=0)
    etiquettes = regrouper(v, cfg)
    assert len(set(etiquettes.tolist())) == 3 and BRUIT not in etiquettes
    assert [len(set(etiquettes[i:i + 5].tolist())) for i in (0, 5, 10)] == [1, 1, 1]
    assert regrouper(v, cfg).tolist() == etiquettes.tolist()


def test_kmeans_moins_d_articles_que_de_themes():
    cfg = _cfg("kmeans", n_clusters=10, n_init=1, random_state=0)
    assert len(regrouper(np.eye(4), cfg)) == 4
    assert len(regrouper(np.empty((0, 4)), cfg)) == 0


def test_hdbscan_trois_groupes_trouves_sans_donner_leur_nombre():
    hd = charger_config()["regroupement"]["hdbscan"]
    etiquettes = regrouper(blocs(np.random.default_rng(0)), _cfg("hdbscan", **hd))
    assert len(set(etiquettes[:15].tolist()) - {BRUIT}) == 3


def test_hdbscan_trop_peu_d_articles_tout_en_bruit():
    cfg = _cfg("hdbscan", min_cluster_size=3)
    assert regrouper(np.ones((2, 4)), cfg).tolist() == [BRUIT, BRUIT]


def test_methode_inconnue():
    with pytest.raises(ValueError):
        regrouper(np.eye(3), {"methode": "dbscan", "dbscan": {}})


def test_metriques():
    v = blocs(np.random.default_rng(0))
    etiquettes = np.array([0] * 5 + [1] * 5 + [2] * 5 + [BRUIT] * 2)
    m = metriques(v, etiquettes)
    assert (m["nb_themes"], m["taille_mediane"], m["part_bruit"]) == (3, 5.0, round(2 / 17, 3))
    assert m["silhouette"] > 0.9


def test_silhouette_indefinie_avec_un_seul_groupe():
    assert metriques(np.eye(3), np.array([0, 0, BRUIT]))["silhouette"] is None


def test_nommer_mots_discriminants_sans_mots_vides():
    textes = ["Législatives en Espagne : la droite gagne", "Espagne : Vox et la droite",
              "Rima Hassan condamnée", "Rima Hassan : apologie du terrorisme", "Un fait divers"]
    noms = nommer(textes, np.array([0, 0, 1, 1, BRUIT]), mots_vides(), 3)
    assert set(noms) == {0, 1}
    # « droite » et « espagne » : 2 occurrences chacun, même poids, ordre indifférent.
    assert set(noms[0][:2]) == {"droite", "espagne"} and {"rima", "hassan"} <= set(noms[1])


def test_mots_vides_sans_les_commentaires():
    vides = mots_vides()
    assert "selon" in vides and "nommage" not in vides


def test_hash_independant_de_l_ordre_sensible_au_texte():
    a = {"id": "1", "titre": "A", "resume": ""}
    b = {"id": "2", "titre": "B", "resume": ""}
    assert hash_entree([a, b]) == hash_entree([b, a])
    assert hash_entree([a, b]) != hash_entree([a, {**b, "titre": "B modifié"}])


def test_resume_markdown_pour_l_artefact():
    from gazette.themes import resume_markdown

    m = {"nb_themes": 1, "taille_mediane": 3.0, "part_hors_themes": 0.25, "part_bruit": 0.1,
         "part_plus_gros_theme": 0.2, "silhouette": None, "version": "v1", "verdict": "recale",
         "raisons": ["nb_themes 1 < 5"], "nb_articles": 12, "groupes_trouves": 4,
         "part_faits_divers": 0.08}
    texte = resume_markdown("abc", m, [(3, "espagne · droite", ["espagne", "droite"])])
    assert "verdict **recale** (nb_themes 1 < 5)" in texte
    assert "12 articles, 4 groupes trouvés ; 1 thèmes" in texte
    assert "hors thèmes 25% (dont faits divers 8%)" in texte
    assert texte.endswith("| 3 | espagne · droite | espagne, droite |")


SEL = {"nb_themes": 2, "faits_divers": {"rubrique_article": "faits[- ]divers",
                                         "rubrique_groupe": "faits[- ]divers|justice",
                                         "part_groupe": 0.5}}


def test_selection_garde_les_plus_gros_groupes_numerotes_par_taille():
    groupes = np.array([7] * 2 + [3] * 4 + [5] * 3 + [BRUIT])
    sortie = selectionner(groupes, [""] * 10, SEL)
    # 3 (4 articles) -> 1, 5 (3 articles) -> 2, 7 (2 articles) -> autres sujets
    assert sortie.tolist() == [BRUIT] * 2 + [1] * 4 + [2] * 3 + [BRUIT]


def test_faits_divers_mis_a_part_par_article_et_par_groupe():
    groupes = np.array([0, 0, 0, 1, 1, 1, BRUIT])
    rubriques = ["justice", "faits-divers", "societe",  # groupe 0 : 2/3 -> faits divers
                 "justice", "politique", "politique",  # groupe 1 : 1/3 -> thème gardé
                 "faits divers - justice"]              # article seul -> faits divers
    sortie = selectionner(groupes, rubriques, SEL)
    assert sortie.tolist() == [FAITS_DIVERS] * 3 + [1] * 3 + [FAITS_DIVERS]


def test_nommer_ecarte_les_mots_rares():
    textes = ["Noël : le marché ouvre", "Marché de Noël à Lyon", "Noël et les pandas",
              "Grève des trains", "Grève à la SNCF"]
    noms = nommer(textes, np.array([0, 0, 0, 1, 1]), mots_vides(), 2)
    assert noms[0][0] == "noël" and "pandas" not in noms[0] and noms[1][0] == "grève"


def test_calculer_metriques_completes():
    from gazette.themes import calculer

    cfg = charger_config()
    cfg["regroupement"]["hdbscan"]["min_cluster_size"] = 3
    v = blocs(np.random.default_rng(0))  # 3 groupes de 5 + 2 isolés
    articles = [{"id": str(i), "titre": f"titre {i}", "resume": "", "rubrique": ""}
                for i in range(len(v))]
    etiquettes, mots, m = calculer(articles, v, cfg)
    n = len(v)
    assert m["nb_themes"] == 3 and m["groupes_trouves"] == 3
    plus_gros = max(int((etiquettes == g).sum()) for g in (1, 2, 3))
    assert m["part_plus_gros_theme"] == round(plus_gros / n, 3)
    # Pas de faits divers ici : hors thèmes = bruit HDBSCAN.
    assert m["part_bruit"] == m["part_hors_themes"] == round(int((etiquettes == -1).sum()) / n, 3)
    assert m["part_faits_divers"] == 0.0 and set(mots) == {1, 2, 3}
