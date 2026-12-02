"""Alerte Discord par webhook. L'URL est un secret : variable DISCORD_WEBHOOK_URL (.env)."""

import os

import requests

LIMITE_DISCORD = 2000  # caractères maximum d'un message Discord


def message(anomalies: list[str]) -> str:
    texte = "La gazette : contrôles en échec\n" + "\n".join(f"- {a}" for a in anomalies)
    return texte[:LIMITE_DISCORD]


def envoyer(anomalies: list[str], url: str | None = None) -> str | None:
    """None si le message est parti, sinon la raison. Ne lève jamais d'exception.

    Une alerte qui échoue ne doit pas faire échouer le flow, et la raison ne contient jamais
    l'URL : elle porte le token du webhook (les erreurs de requests la citent en entier).
    """
    url = url or os.environ.get("DISCORD_WEBHOOK_URL")
    if not url:
        return "DISCORD_WEBHOOK_URL absent"
    try:
        requests.post(url, json={"content": message(anomalies)}, timeout=10).raise_for_status()
    except requests.RequestException as e:
        statut = getattr(e.response, "status_code", None)
        return f"Discord injoignable ({type(e).__name__}{f', HTTP {statut}' if statut else ''})"
    return None
