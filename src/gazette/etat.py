"""État des sources en base : synchro depuis sources.csv, réussites, échecs, mise en sommeil."""
import os

import psycopg

SEUIL_SOMMEIL = 3  # échecs consécutifs avant mise en sommeil (consigne TD 3)


def connexion() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)


def synchroniser(conn, sources: list[dict]) -> None:
    """sources.csv -> table. Met à jour la configuration, ne touche jamais à l'état mesuré."""
    for s in sources:
        conn.execute(
            "INSERT INTO sources (slug, nom, type, url_flux, actif) VALUES (%s, %s, %s, %s, %s)"
            " ON CONFLICT (slug) DO UPDATE SET nom = EXCLUDED.nom, type = EXCLUDED.type,"
            " url_flux = EXCLUDED.url_flux, actif = EXCLUDED.actif",
            (s["slug"], s["nom"], s["type"], s["url_flux"], s["actif"].strip().lower() == "oui"),
        )


def repartir(sources: list[dict], seuil: int = SEUIL_SOMMEIL) -> tuple[list[dict], list[dict]]:
    """(éveillées, endormies) : endormie dès `seuil` échecs consécutifs. Fonction pure."""
    eveillees = [s for s in sources if s["echecs_consecutifs"] < seuil]
    endormies = [s for s in sources if s["echecs_consecutifs"] >= seuil]
    return eveillees, endormies


def sources_actives(conn) -> list[dict]:
    lignes = conn.execute(
        "SELECT slug, url_flux, echecs_consecutifs FROM sources WHERE actif ORDER BY slug"
    ).fetchall()
    return [{"slug": a, "url_flux": b, "echecs_consecutifs": c} for a, b, c in lignes]


def noter_reussite(conn, slug: str) -> None:
    conn.execute(
        "UPDATE sources SET derniere_reussite = now(), echecs_consecutifs = 0 WHERE slug = %s",
        (slug,),
    )


def noter_echec(conn, slug: str) -> int:
    """Incrémente et renvoie le nouveau nombre d'échecs consécutifs."""
    return conn.execute(
        "UPDATE sources SET echecs_consecutifs = echecs_consecutifs + 1 WHERE slug = %s"
        " RETURNING echecs_consecutifs",
        (slug,),
    ).fetchone()[0]
