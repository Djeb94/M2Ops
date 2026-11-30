"""Téléchargement poli des flux : User-Agent identifié, timeout, backoff, requêtes conditionnelles."""
from dataclasses import dataclass

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USER_AGENT = "LaGazette-M2Ops/0.1 (projet etudiant EFREI)"

# Transitoires : le serveur est surchargé ou en maintenance, ça vaut le coup de réessayer.
# Les autres (404, 403, 410...) sont permanentes : réessayer ne changera rien.
STATUTS_TRANSITOIRES = (429, 500, 502, 503, 504)


def _session(essais: int, backoff: float) -> requests.Session:
    """Session qui réessaie les erreurs transitoires (et les timeouts) avec attente croissante.

    Attente avant chaque réessai (urllib3 2.x) : 0 s, puis backoff * 2^(n-1).
    Avec backoff=2 et 4 essais : 0 s, 4 s, 8 s (mesuré : 0 / 2 / 4 s avec backoff=1).
    Si le serveur envoie un en-tête Retry-After, on le respecte.
    """
    retry = Retry(
        total=essais - 1,
        backoff_factor=backoff,
        status_forcelist=STATUTS_TRANSITOIRES,
        allowed_methods=["GET"],
        raise_on_status=False,  # après le dernier essai, on rend la réponse : raise_for_status tranche
    )
    session = requests.Session()
    session.mount("http://", HTTPAdapter(max_retries=retry))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


@dataclass
class Telechargement:
    contenu: bytes | None  # None = 304 Not Modified : rien de neuf depuis le dernier passage
    etag: str | None
    last_modified: str | None


def fetch_feed(
    url: str,
    etag: str | None = None,
    last_modified: str | None = None,
    timeout: int = 20,
    essais: int = 4,
    backoff: float = 2.0,
) -> Telechargement:
    """Télécharge le flux, en conditionnel si on connaît ses validateurs (ETag, Last-Modified).

    Lève requests.HTTPError si l'erreur persiste ou est permanente.
    """
    entetes = {"User-Agent": USER_AGENT}
    if etag:
        entetes["If-None-Match"] = etag
    if last_modified:
        entetes["If-Modified-Since"] = last_modified
    with _session(essais, backoff) as session:
        reponse = session.get(url, headers=entetes, timeout=timeout)
    if reponse.status_code == 304:  # le serveur confirme : flux inchangé, on garde nos validateurs
        return Telechargement(
            None, reponse.headers.get("ETag", etag), reponse.headers.get("Last-Modified", last_modified)
        )
    reponse.raise_for_status()
    return Telechargement(
        reponse.content, reponse.headers.get("ETag"), reponse.headers.get("Last-Modified")
    )
