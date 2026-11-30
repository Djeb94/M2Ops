"""Référentiel des sources : sources.csv à la racine du projet."""
import csv
from pathlib import Path

# src/gazette/sources.py -> racine du projet (aussi /app dans l'image Docker)
SOURCES_CSV = Path(__file__).resolve().parents[2] / "sources.csv"


def charger_sources(chemin: Path = SOURCES_CSV, actives_seulement: bool = True) -> list[dict]:
    """Lit le CSV. Par défaut, ne garde que les sources validées (actif = oui)."""
    with open(chemin, encoding="utf-8", newline="") as f:
        sources = list(csv.DictReader(f))
    if actives_seulement:
        sources = [s for s in sources if s["actif"].strip().lower() == "oui"]
    return sources
