"""Comptage par règle et par source sur le brut : python -m gazette.comptage."""

import json
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

from gazette.brut import RACINE
from gazette.dedoublonnage import dedoublonner
from gazette.normalise import normaliser
from gazette.regles import REGLES, appliquer_regles, regles_actives

GARDE = "garde"
DOUBLONS = ["D01_doublon_exact", "D02_doublon_approx"]


def lire_bruts(racine: Path = RACINE) -> Iterator[dict]:
    """Tous les items de articles_bruts/<source>/<id>.json."""
    for chemin in sorted(racine.glob("*/*.json")):
        yield json.loads(chemin.read_text(encoding="utf-8"))


def compter(items: Iterable[dict], actives: set[str]) -> Counter:
    """(source, « garde » ou id de la règle / du doublon qui écarte l'item) -> nombre."""
    compte, restants = Counter(), []
    for it in map(normaliser, items):
        regle = appliquer_regles(it, actives)
        if regle:
            compte[(it["source"], regle)] += 1
        else:
            restants.append(it)
    gardes, doublons = dedoublonner(restants)
    compte.update((it["source"], GARDE) for it in gardes)
    compte.update((it["source"], regle) for it, regle in doublons)
    return compte


def afficher(compte: Counter) -> None:
    """Une ligne par source, puis TOTAL : gardés, rejets par règle, taux de rejet."""
    colonnes = [GARDE, *(nom for nom, _ in REGLES), *DOUBLONS]
    lignes = {source: Counter() for source, _ in sorted(compte)} | {"TOTAL": Counter()}
    for (source, regle), n in compte.items():
        lignes[source][regle] += n
        lignes["TOTAL"][regle] += n
    print(f"{'source':<14}" + "".join(f"{c:>19}" for c in colonnes) + f"{'rejet':>8}")
    for source, c in lignes.items():
        total = sum(c.values())
        taux = (total - c[GARDE]) / total if total else 0
        print(f"{source:<14}" + "".join(f"{c[col]:>19}" for col in colonnes) + f"{taux:>8.0%}")


if __name__ == "__main__":
    afficher(compter(lire_bruts(), regles_actives()))
