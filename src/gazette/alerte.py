"""Alerte Discord par webhook. L'URL est un secret : variable DISCORD_WEBHOOK_URL (.env)."""

import os

import requests

LIMITE_DISCORD = 2000  # caractères maximum d'un message Discord


def message(anomalies: list[str]) -> str:
    texte = "La gazette : contrôles en échec\n" + "\n".join(f"- {a}" for a in anomalies)
    return texte[:LIMITE_DISCORD]


def envoyer(anomalies: list[str], url: str | None = None) -> bool:
    """True si le message est parti ; False si aucune URL n'est configurée."""
    url = url or os.environ.get("DISCORD_WEBHOOK_URL")
    if not url:
        return False
    requests.post(url, json={"content": message(anomalies)}, timeout=10).raise_for_status()
    return True
