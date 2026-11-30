"""Source en panne : le serveur local (conftest.py) renvoie les codes qu'on lui dicte."""
import pytest
import requests
from conftest import FLUX

from gazette.bronze import fetch_feed


def test_503_passager_puis_reussite(serveur):
    etat, url = serveur
    etat["codes"] = [503, 503, 200]
    # backoff=0 : on ne veut pas attendre dans les tests
    assert fetch_feed(url, backoff=0).contenu == FLUX
    assert len(etat["requetes"]) == 3


def test_503_permanent_abandon_apres_4_essais(serveur):
    etat, url = serveur
    etat["codes"] = [503]
    with pytest.raises(requests.HTTPError):
        fetch_feed(url, backoff=0)
    assert len(etat["requetes"]) == 4


def test_404_jamais_reessaye(serveur):
    etat, url = serveur
    etat["codes"] = [404]
    with pytest.raises(requests.HTTPError):
        fetch_feed(url, backoff=0)
    assert len(etat["requetes"]) == 1
