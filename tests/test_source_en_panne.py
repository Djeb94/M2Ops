"""Source en panne : un serveur HTTP local renvoie les codes qu'on lui dicte (aucun accès Internet)."""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import requests

from gazette.bronze import fetch_feed

FLUX = b'<?xml version="1.0"?><rss version="2.0"><channel></channel></rss>'


@pytest.fixture
def serveur():
    """Serveur local sur un port libre. etat["codes"] : réponses dans l'ordre (la dernière se répète)."""
    etat = {"codes": [200], "appels": 0}

    class Repondeur(BaseHTTPRequestHandler):
        def do_GET(self):
            code = etat["codes"][min(etat["appels"], len(etat["codes"]) - 1)]
            etat["appels"] += 1
            self.send_response(code)
            self.end_headers()
            if code == 200:
                self.wfile.write(FLUX)

        def log_message(self, *args):  # pas de bruit dans la sortie de pytest
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Repondeur)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield etat, f"http://127.0.0.1:{httpd.server_port}/rss"
    httpd.shutdown()


def test_503_passager_puis_reussite(serveur):
    etat, url = serveur
    etat["codes"] = [503, 503, 200]
    assert fetch_feed(url, backoff=0) == FLUX  # backoff=0 : on ne veut pas attendre dans les tests
    assert etat["appels"] == 3


def test_503_permanent_abandon_apres_4_essais(serveur):
    etat, url = serveur
    etat["codes"] = [503]
    with pytest.raises(requests.HTTPError):
        fetch_feed(url, backoff=0)
    assert etat["appels"] == 4


def test_404_jamais_reessaye(serveur):
    etat, url = serveur
    etat["codes"] = [404]
    with pytest.raises(requests.HTTPError):
        fetch_feed(url, backoff=0)
    assert etat["appels"] == 1
