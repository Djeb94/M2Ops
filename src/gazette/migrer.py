"""Migrations versionnées : applique dans l'ordre les fichiers migrations/NNN_*.sql pas encore passés.

Relançable sans risque : la table schema_migrations retient ce qui a déjà été appliqué.
"""
import os
from pathlib import Path

import psycopg

# src/gazette/migrer.py -> racine du projet (aussi /app dans l'image Docker)
DOSSIER = Path(__file__).resolve().parents[2] / "migrations"


def a_appliquer(dossier: Path, deja_appliquees: set[str]) -> list[Path]:
    """Fichiers .sql triés par nom (001, 002...), moins ceux déjà appliqués. Testable sans base."""
    return [f for f in sorted(dossier.glob("*.sql")) if f.name not in deja_appliquees]


def migrer(url: str, dossier: Path = DOSSIER) -> list[str]:
    # autocommit : chaque migration a SA transaction ; si la 002 échoue, la 001 reste appliquée.
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " nom TEXT PRIMARY KEY, appliquee_le TIMESTAMPTZ NOT NULL DEFAULT now())"
        )
        deja = {ligne[0] for ligne in conn.execute("SELECT nom FROM schema_migrations")}
        appliquees = []
        for fichier in a_appliquer(dossier, deja):
            with conn.transaction():  # le SQL et son enregistrement passent ensemble, ou pas du tout
                conn.execute(fichier.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migrations (nom) VALUES (%s)", (fichier.name,))
            appliquees.append(fichier.name)
        return appliquees


if __name__ == "__main__":
    print("Migrations appliquées :", migrer(os.environ["DATABASE_URL"]) or "aucune")
