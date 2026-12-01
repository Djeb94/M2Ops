"""Règles d'exclusion : une fonction par règle, True = l'item est écarté."""

import re
import tomllib
from pathlib import Path

FICHIER_CONFIG = Path(__file__).with_name("regles.toml")

_GABARIT = re.compile(r"\$content|\{\{")
_PROG_TV = re.compile(r"programme (télé|tv)", re.IGNORECASE)
# Ancré au début (titre, préfixe ou rubrique) : « en partenariat avec » au milieu d'un titre
# est une vraie information (« … en partenariat avec l'Unesco »).
_PUBLI = re.compile(r"^(publi-?communiqu[ée]|contenu sponsoris[ée]|en partenariat avec)",
                    re.IGNORECASE)


def r01_gabarit(item: dict) -> bool:
    return bool(_GABARIT.search(item["titre"]))


def r02_video(item: dict) -> bool:
    return (item.get("prefixe") or "").lower() in {"vidéo", "video"}


def r03_programme_tv(item: dict) -> bool:
    return bool(_PROG_TV.search(item["titre"]))


def r04_horoscope(item: dict) -> bool:
    return item.get("rubrique") == "horoscope"  # rubrique déjà normalisée (minuscules)


def r05_publi(item: dict) -> bool:
    champs = (item["titre"], item.get("prefixe") or "", item.get("rubrique") or "")
    return any(_PUBLI.match(c) for c in champs)


def r06_jeux(item: dict) -> bool:
    return item.get("rubrique") == "jeux"


REGLES = [("R01_gabarit", r01_gabarit), ("R02_video", r02_video),
          ("R03_programme_tv", r03_programme_tv), ("R04_horoscope", r04_horoscope),
          ("R05_publi", r05_publi), ("R06_jeux", r06_jeux)]


def regles_actives(chemin: Path = FICHIER_CONFIG) -> set[str]:
    """Ids des règles à true ; erreur si le fichier nomme une règle inconnue."""
    with chemin.open("rb") as f:
        config = tomllib.load(f)["regles"]
    inconnues = set(config) - {nom for nom, _ in REGLES}
    if inconnues:
        raise ValueError(f"Règles inconnues dans {chemin.name} : {sorted(inconnues)}")
    return {nom for nom, actif in config.items() if actif}


def appliquer_regles(item: dict, actives: set[str] | None = None) -> str | None:
    """Id de la première règle active qui écarte l'item, sinon None."""
    actives = regles_actives() if actives is None else actives
    for nom, regle in REGLES:
        if nom in actives and regle(item):
            return nom
    return None