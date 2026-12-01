"""Comptage par règle et par source sur le brut : python -m gazette.comptage."""

import json
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

from gazette.brut import RACINE
from gazette.nettoyage import trier
from gazette.regles import REGLES, regles_actives

GARDE = "garde"
DOUBLONS = ["D01_doublon_exact", "D02_doublon_approx"]


def lire_bruts(racine: Path = RACINE) -> Iterator[dict]:
    """Tous les items de articles_bruts/<source>/<id>.json."""
    for chemin in sorted(racine.glob("*/*.json")):
        yield json.loads(chemin.read_text(encoding="utf-8"))


def compter(items: Iterable[dict], actives: set[str]) -> Counter:
    """(source, « garde » ou id de la règle / du doublon qui écarte l'item) -> nombre.

    Même tri que la tâche Prefect (nettoyage.trier) : les chiffres sont ceux écrits en base.
    """
    propres, rejets = trier(items, actives)
    compte = Counter((it["source"], GARDE) for it in propres)
    compte.update((it["source"], regle) for it, regle in rejets)
    return compte


def par_source(compte: Counter) -> dict[str, Counter]:
    """{source: Counter(garde / règle -> n)}, plus une ligne TOTAL."""
    lignes = {source: Counter() for source, _ in sorted(compte)} | {"TOTAL": Counter()}
    for (source, regle), n in compte.items():
        lignes[source][regle] += n
        lignes["TOTAL"][regle] += n
    return lignes


def taux_rejet(c: Counter) -> float:
    total = sum(c.values())
    return (total - c[GARDE]) / total if total else 0.0


def tableau(compte: Counter) -> str:
    """Une ligne par source, puis TOTAL : gardés, rejets par règle, taux de rejet."""
    colonnes = [GARDE, *(nom for nom, _ in REGLES), *DOUBLONS]
    lignes = [f"{'source':<14}" + "".join(f"{c:>19}" for c in colonnes) + f"{'rejet':>8}"]
    for source, c in par_source(compte).items():
        lignes.append(f"{source:<14}" + "".join(f"{c[col]:>19}" for col in colonnes)
                      + f"{taux_rejet(c):>8.0%}")
    return "\n".join(lignes)


def tableau_markdown(compte: Counter) -> str:
    """Le même tableau en markdown, pour l'artefact Prefect « rapport-qualite »."""
    regles = [*(nom for nom, _ in REGLES), *DOUBLONS]
    # En-têtes courts (R01…) : le tableau tient dans la zone centrale de l'interface Prefect.
    lignes = ["| source | gardés | " + " | ".join(r.split("_")[0] for r in regles) + " | rejet |",
              "|---|" + "---:|" * (len(regles) + 2)]
    for source, c in par_source(compte).items():
        lignes.append(f"| {source} | {c[GARDE]} | " + " | ".join(str(c[r]) for r in regles)
                      + f" | {taux_rejet(c):.0%} |")
    legende = " · ".join(f"**{r.split('_')[0]}** {r.split('_', 1)[1].replace('_', ' ')}"
                         for r in regles)
    return "\n".join(lignes) + "\n\n" + legende


if __name__ == "__main__":
    print(tableau(compter(lire_bruts(), regles_actives())))
