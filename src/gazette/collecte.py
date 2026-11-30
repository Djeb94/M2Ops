"""Collecte : transforme un flux RSS en items pour le bronze."""
import re
from datetime import UTC, datetime
from urllib.parse import urlparse

import feedparser

_BALISE_HTML = re.compile(r"<[^>]+>")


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
            "source": source,
            "guid": entry.get("id", lien),
            "titre": _texte(entry.get("title")),
            "extrait": _texte(entry.get("summary")),
            "lien": lien,
            "date_publication": _date_utc(entry),
            "rubrique": _rubrique(entry, lien),
        })
    return items
