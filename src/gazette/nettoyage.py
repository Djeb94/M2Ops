"""Nettoyage : brut -> articles_propres / rejets (normaliser, règles, dédoublonnage)."""

import json
from collections.abc import Iterable
from pathlib import Path

from gazette.dedoublonnage import dedoublonner
from gazette.normalise import normaliser
from gazette.regles import appliquer_regles

FENETRE_HEURES = 48  # articles déjà gardés auxquels on compare les nouveaux (D01/D02)


def chemins_a_traiter(racine: Path, deja_traites: set[str]) -> list[Path]:
    """Fichiers bruts dont l'id (nom du fichier) n'est encore ni gardé ni rejeté."""
    return sorted(p for p in racine.glob("*/*.json") if p.stem not in deja_traites)


def lire(chemins: Iterable[Path]) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in chemins]


def trier(
    items: Iterable[dict], actives: set[str], deja_gardes: list[dict] = ()
) -> tuple[list[dict], list[tuple[dict, str]]]:
    """(propres, rejets) : chaque item, normalisé, va dans une seule des deux listes."""
    rejets, restants = [], []
    for it in map(normaliser, items):
        regle = appliquer_regles(it, actives)
        if regle:
            rejets.append((it, regle))
        else:
            restants.append(it)
    propres, doublons = dedoublonner(restants, deja_gardes)
    return propres, rejets + doublons


# --- Base de données (testé sur la pile Docker, pas dans ./bin/test) ---

def ids_traites(conn) -> set[str]:
    return {r[0] for r in conn.execute("SELECT id FROM articles_propres UNION SELECT id FROM rejets")}


def gardes_recents(conn, heures: int = FENETRE_HEURES) -> list[dict]:
    curseur = conn.execute(
        "SELECT source, lien, titre FROM articles_propres"
        " WHERE coalesce(publie_le, recupere_le) > now() - make_interval(hours => %s)",
        (heures,),
    )
    return [{"source": s, "lien": lien, "titre": t} for s, lien, t in curseur]


def enregistrer(conn, propres: list[dict], rejets: list[tuple[dict, str]], run_id: str) -> None:
    """Une seule transaction : un passage interrompu n'écrit rien. Relançable (ON CONFLICT)."""
    with conn.transaction(), conn.cursor() as cur:
        if propres:
            cur.executemany(
                "INSERT INTO articles_propres (id, source, lien, titre, resume, rubrique,"
                " publie_le, recupere_le, run_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                [(it["id"], it["source"], it["lien"], it["titre"], it["resume"], it["rubrique"],
                  it.get("publie_le"), it["recupere_le"], run_id) for it in propres],
            )
        if rejets:
            cur.executemany(
                "INSERT INTO rejets (id, source, titre, regle, run_id) VALUES (%s, %s, %s, %s, %s)"
                " ON CONFLICT (id) DO NOTHING",
                [(it["id"], it["source"], it["titre"], regle, run_id) for it, regle in rejets],
            )
