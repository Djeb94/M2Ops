"""Outils partagés des tests : un serveur HTTP local qui joue l'éditeur (aucun accès Internet)."""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

FLUX = b'<?xml version="1.0"?><rss version="2.0"><channel></channel></rss>'


@pytest.fixture
def serveur():
    """Serveur local sur un port libre.

    etat["codes"]   : réponses dans l'ordre (la dernière se répète)
    etat["entetes"] : en-têtes ajoutés à chaque réponse (ex. ETag)
    etat["requetes"]: en-têtes reçus, une entrée par appel (pour vérifier ce qu'on envoie)
    """
    etat = {"codes": [200], "entetes": {}, "requetes": []}

    class Repondeur(BaseHTTPRequestHandler):
        def do_GET(self):
            n = len(etat["requetes"])
            etat["requetes"].append(dict(self.headers))
            code = etat["codes"][min(n, len(etat["codes"]) - 1)]
            self.send_response(code)
            for nom, valeur in etat["entetes"].items():
                self.send_header(nom, valeur)
            self.end_headers()
            if code == 200:
                self.wfile.write(FLUX)

        def log_message(self, *args):  # pas de bruit dans la sortie de pytest
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Repondeur)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield etat, f"http://127.0.0.1:{httpd.server_port}/rss"
    httpd.shutdown()
