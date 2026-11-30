"""Mise en sommeil : décision prise sans base de données."""
from gazette.etat import SEUIL_SOMMEIL, repartir


def _source(slug, echecs):
    return {"slug": slug, "url_flux": f"https://{slug}.fr/rss", "echecs_consecutifs": echecs}


def test_endormie_a_partir_de_trois_echecs():
    assert SEUIL_SOMMEIL == 3
    eveillees, endormies = repartir([_source("a", 0), _source("b", 2), _source("c", 3)])
    assert [s["slug"] for s in eveillees] == ["a", "b"]
    assert [s["slug"] for s in endormies] == ["c"]


def test_toutes_eveillees_si_aucun_echec():
    eveillees, endormies = repartir([_source("a", 0), _source("b", 0)])
    assert len(eveillees) == 2 and endormies == []
