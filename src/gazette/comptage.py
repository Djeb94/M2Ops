"""Comptage par règle et par source sur le brut : python -m gazette.comptage."""

import json
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

from gazette.brut import RACINE
from gazette.normalise import normaliser
from gazette.regles import REGLES, appliquer_regles, regles_actives

GARDE = "garde"


def lire_bruts(racine: Path = RACINE) -> Iterator[dict]:
    """Tous les items de articles_bruts/<source>/<id>.json."""
    for chemin in sorted(racine.glob("*/*.json")):
        yield json.loads(chemin.read_text(encoding="utf-8"))


def compter(items: Iterable[dict], actives: set[str]) -> Counter:
    """(source, id de la règle qui écarte l'item, ou « garde ») -> nombre d'items."""
    return Counter((it["source"], appliquer_regles(normaliser(it), actives) or GARDE)
                   for it in items)


def afficher(compte: Counter) -> None:
    """Une ligne par source, puis TOTAL : gardés, rejets par règle, taux de rejet."""
    colonnes = [GARDE, *(nom for nom, _ in REGLES)]
    lignes = {source: Counter() for source, _ in sorted(compte)} | {"TOTAL": Counter()}
    for (source, regle), n in compte.items():
        lignes[source][regle] += n
        lignes["TOTAL"][regle] += n
    print(f"{'source':<14}" + "".join(f"{c:>18}" for c in colonnes) + f"{'rejet':>8}")
    for source, c in lignes.items():
        total = sum(c.values())
        taux = (total - c[GARDE]) / total if total else 0
        print(f"{source:<14}" + "".join(f"{c[col]:>18}" for col in colonnes) + f"{taux:>8.0%}")


if __name__ == "__main__":
    afficher(compter(lire_bruts(), regles_actives()))
