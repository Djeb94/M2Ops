"""Collecte : transforme un flux RSS en items pour le bronze."""
import hashlib
import json
import re
from datetime import UTC, datetime
from urllib.parse import urlparse

import feedparser

_BALISE_HTML = re.compile(r"<[^>]+>")

# Bornage : ni images (media_*, links), ni texte intégral (content).
CHAMPS_EXCLUS = ("media_", "content", "links", "image", "author")

def identifiant(source: str, lien: str) -> str:
    """Clé naturelle (source, lien) -> identifiant stable de 16 caractères."""
    return hashlib.sha256(f"{source}|{lien}".encode()).hexdigest()[:16]


def _payload(entry) -> dict:
    """L'item tel que reçu, moins ce que le bornage interdit."""
    brut = {k: v for k, v in entry.items() if not k.startswith(CHAMPS_EXCLUS)}
    return json.loads(json.dumps(brut, default=str))


def _date_utc(entry):
    """feedparser fournit published_parsed déjà ramené en UTC."""
    if not entry.get("published_parsed"):
        return None
    return datetime(*entry.published_parsed[:6], tzinfo=UTC).isoformat()


def _rubrique(entry, lien):
    """1re <category> du flux si elle existe, sinon 1er segment non numérique de l'URL.

    Le Monde, Libération, Franceinfo, Nice-Matin : pas de <category>, l'URL porte la rubrique.
    La Dépêche : <category> présent, mais l'URL commence par la date (/2026/11/30/...).
    """
    for tag in entry.get("tags", []):
        terme = (tag.get("term") or "").strip()
        if terme:
            return terme
    segments = [s for s in urlparse(lien).path.split("/") if s]
    if segments and not segments[0].isdigit():
        return segments[0]
    return None


def _texte(valeur):
    """Retire les éventuelles balises HTML (images, liens) : on ne garde que le texte."""
    return _BALISE_HTML.sub("", valeur or "").strip()


def parse_feed(contenu: bytes, source: str) -> list[dict]:
    """XML du flux -> liste d'items. Fonction pure : aucun accès réseau."""
    items = []
    for entry in feedparser.parse(contenu).entries:
        lien = entry.get("link", "")
        items.append({
            "id": identifiant(source, lien),
            "source": source,
            "lien": lien,
            "titre": _texte(entry.get("title")),
            "resume": _texte(entry.get("summary")),
            "publie_le": _date_utc(entry),
            "rubrique": _rubrique(entry, lien),
            "payload": _payload(entry),
        })
    return items
