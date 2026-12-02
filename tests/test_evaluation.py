"""Verdict, dérive, échantillon et relecture : sans base."""

import pytest

from gazette.evaluation import (
    OK,
    RECALE,
    REVUE,
    alertes_derive,
    charger_seuils,
    echantillon,
    juger,
    lire_relecture,
    precision_ponderee,
)

SEUILS = charger_seuils()
BON = {"nb_themes": 10, "part_plus_gros_theme": 0.05, "part_bruit": 0.6, "silhouette": 0.36,
       "part_hors_themes": 0.75}


def test_seuils_valides_par_l_equipe():
    assert SEUILS["garde_fous"] == {"nb_themes_min": 5, "part_plus_gros_theme_max": 0.25,
                                    "part_bruit_max": 0.8, "silhouette_min": 0.15}
    assert SEUILS["derive"]["runs_consecutifs"] == 2


def test_run_du_01_12_passe():
    assert juger(BON, SEUILS, []) == (OK, [])


@pytest.mark.parametrize("modif, raison", [
    ({"nb_themes": 2}, "nb_themes"),
    ({"part_plus_gros_theme": 0.4}, "part_plus_gros_theme"),
    ({"part_bruit": 0.9}, "part_bruit"),
    ({"silhouette": 0.1}, "silhouette"),
    ({"silhouette": None}, "silhouette"),
])
def test_un_garde_fou_franchi_recale(modif, raison):
    verdict, raisons = juger(BON | modif, SEUILS, [])
    assert verdict == RECALE and raisons[0].startswith(raison)


def test_derive_un_jour_ne_suffit_pas():
    derive = BON | {"silhouette": 0.2}
    verdict, raisons = juger(derive, SEUILS, [BON])
    assert verdict == OK and raisons == ["silhouette 0.2 < 0.25"]


def test_derive_deux_jours_de_suite_revue():
    derive = BON | {"part_hors_themes": 0.9}
    verdict, raisons = juger(derive, SEUILS, [derive])
    assert verdict == REVUE and "2 jours de suite" in raisons[0]


def test_derive_sans_historique_pas_de_revue():
    assert juger(BON | {"silhouette": 0.2}, SEUILS, [])[0] == OK


def test_vieux_run_sans_metrique_ne_declenche_rien():
    assert alertes_derive({"nb_themes": 80, "silhouette": None}, SEUILS["derive"]) == []


def test_echantillon_un_article_par_groupe():
    # Comme le 02/12 : un gros groupe faits divers (0) et des petits thèmes.
    lignes = ([(f"fd{i}", 0, "faits divers", "t") for i in range(83)]
              + [(f"t{g}-{i}", g, "t", "t") for g in range(1, 11) for i in range(11 + g)])
    e = echantillon(lignes, 1, "run-1")
    assert [ligne[1] for ligne in e] == list(range(11))  # chaque groupe une fois, trié par thème


def test_echantillon_reproductible():
    lignes = [(f"a{i:02}", i % 3 + 1, "t", "titre") for i in range(60)]
    e = echantillon(lignes, 2, "run-1")
    assert len(e) == 6 and e == echantillon(lignes, 2, "run-1")
    assert e == echantillon(list(reversed(lignes)), 2, "run-1")  # ordre d'entrée sans effet
    assert e != echantillon(lignes, 2, "run-2")
    assert len(echantillon(lignes[:3], 5, "x")) == 3  # groupe plus petit que demandé


def test_tirage_d_un_groupe_independant_des_autres():
    base = [(f"a{i}", 1, "t", "t") for i in range(20)] + [(f"b{i}", 2, "t", "t") for i in range(20)]
    plus = base + [(f"c{i}", 3, "t", "t") for i in range(5)]
    choix = {ligne[1]: ligne[0] for ligne in echantillon(base, 1, "r")}
    assert {ligne[1]: ligne[0] for ligne in echantillon(plus, 1, "r") if ligne[1] < 3} == choix


def test_precision_ponderee_par_la_taille():
    tailles = {0: 83, 1: 36, 2: 19}
    # Faits divers mal placé : pèse 83 articles sur 138, pas 1 sur 3.
    assert precision_ponderee([(0, False), (1, True), (2, True)], tailles) == 55 / 138
    # Plusieurs articles dans un groupe : part de bien placés dans le groupe.
    assert precision_ponderee([(0, True), (0, False), (1, True)], tailles) == (83 * 0.5 + 36) / 119
    assert precision_ponderee([(5, True)], tailles) is None  # groupe inconnu ignoré
    assert precision_ponderee([], tailles) is None


def test_relecture_lignes_remplies_seulement():
    texte = ("run_id;article_id;numero;theme;titre;bien_place;commentaire\n"
             "r;a1;1;t;T1;oui;\nr;a2;1;t;T2;Non;intrus\nr;a3;2;t;T3;;\n")
    lignes = lire_relecture(texte)
    assert [(ligne["article_id"], ligne["bien_place"]) for ligne in lignes] == [
        ("a1", True), ("a2", False)]
    with pytest.raises(ValueError):
        lire_relecture("run_id;article_id;numero;theme;titre;bien_place;commentaire\n"
                       "r;a1;1;t;T;peut-être;\n")
