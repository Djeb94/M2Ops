"""Règles d'exclusion : une fonction par règle, True = l'item est écarté."""

import re

_GABARIT = re.compile(r"\$content|\{\{")
_PROG_TV = re.compile(r"programme (télé|tv)", re.IGNORECASE)


def r01_gabarit(item: dict) -> bool:
    return bool(_GABARIT.search(item["titre"]))


def r02_video(item: dict) -> bool:
    return (item.get("prefixe") or "").lower() in {"vidéo", "video"}


def r03_programme_tv(item: dict) -> bool:
    return bool(_PROG_TV.search(item["titre"]))


REGLES = [("R01_gabarit", r01_gabarit), ("R02_video", r02_video),
          ("R03_programme_tv", r03_programme_tv)]


def appliquer_regles(item: dict) -> str | None:
    """Identifiant de la première règle qui écarte l'item, sinon None."""
    for nom, regle in REGLES:
        if regle(item):
            return nom
    return None