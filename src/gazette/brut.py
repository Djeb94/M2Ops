"""Stockage brut : un fichier JSON par item, écrit une seule fois (idempotent)."""
import json
from datetime import UTC, datetime
from pathlib import Path

RACINE = Path("articles_bruts")


def chemin_item(item: dict, racine: Path = RACINE) -> Path:
    """articles_bruts/<source>/<id>.json : le nom du fichier EST la clé (source, lien)."""
    return racine / item["source"] / f"{item['id']}.json"


def ecrire_items(items: list[dict], racine: Path = RACINE) -> dict:
    """Écrit les nouveaux items, ignore ceux déjà présents. Renvoie les compteurs."""
    recupere_le = datetime.now(UTC).isoformat()
    compteurs = {"recus": len(items), "ecrits": 0, "ignores": 0}
    for item in items:
        chemin = chemin_item(item, racine)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        try:
            with chemin.open("x", encoding="utf-8") as f:  # "x" : échoue si le fichier existe
                json.dump({**item, "recupere_le": recupere_le}, f, ensure_ascii=False, indent=2)
            compteurs["ecrits"] += 1
        except FileExistsError:
            compteurs["ignores"] += 1
    return compteurs