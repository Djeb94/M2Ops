import pytest

from gazette.normalise import (
    borner,
    nettoyer_texte,
    normaliser,
    normaliser_rubrique,
    separer_prefixe,
)


@pytest.mark.parametrize("titre, attendu", [
    ("Justice. Financement libyen : Sarkozy", ("Justice", "Financement libyen : Sarkozy")),
    ("Vidéo. $content.TitleNoTags", ("Vidéo", "$content.TitleNoTags")),
    ("Faits divers. Un accident", ("Faits divers", "Un accident")),
    ("États-Unis : un séisme", (None, "États-Unis : un séisme")),
    ("M. Macron en visite", (None, "M. Macron en visite")),
])
def test_separer_prefixe(titre, attendu):
    assert separer_prefixe(titre) == attendu


def test_nettoyer_texte():
    assert nettoyer_texte("<p>Un  &amp; deux</p>\n") == "Un & deux"


def test_borner_coupe_au_mot():
    r = borner("mot " * 100, 20)
    assert r == "mot mot mot mot mot…"


def test_borner_sans_espace_reste_dans_la_limite():
    assert len(borner("x" * 400)) == 300


def test_rubrique_sans_accents():
    assert normaliser_rubrique(" Société ") == "societe"


def test_normaliser_garde_le_prefixe():
    it = normaliser({"titre": "VIDÉO. Un essai refusé", "resume": None, "rubrique": "Sport"})
    assert (it["prefixe"], it["titre"], it["rubrique"]) == ("VIDÉO", "Un essai refusé", "sport")
