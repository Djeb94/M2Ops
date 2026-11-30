"""Requêtes conditionnelles : ne pas retélécharger un flux inchangé (ETag / Last-Modified)."""
from conftest import FLUX

from gazette.bronze import fetch_feed

ETAG = '"v1"'
DATE = "Mon, 30 Nov 2026 10:00:00 GMT"


def test_premier_passage_recupere_les_validateurs(serveur):
    etat, url = serveur
    etat["entetes"] = {"ETag": ETAG, "Last-Modified": DATE}
    t = fetch_feed(url)
    assert (t.contenu, t.etag, t.last_modified) == (FLUX, ETAG, DATE)
    assert "If-None-Match" not in etat["requetes"][0]  # rien à envoyer la 1re fois


def test_second_passage_conditionnel_et_304(serveur):
    etat, url = serveur
    etat["codes"] = [304]
    t = fetch_feed(url, etag=ETAG, last_modified=DATE)
    assert t.contenu is None  # 304 : rien de neuf, rien à parser
    assert (t.etag, t.last_modified) == (ETAG, DATE)  # on garde les validateurs
    assert etat["requetes"][0]["If-None-Match"] == ETAG
    assert etat["requetes"][0]["If-Modified-Since"] == DATE


def test_flux_modifie_nouveaux_validateurs(serveur):
    etat, url = serveur
    etat["entetes"] = {"ETag": '"v2"'}
    t = fetch_feed(url, etag=ETAG)
    assert t.contenu == FLUX and t.etag == '"v2"'
