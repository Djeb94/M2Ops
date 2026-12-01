"""Contrôles après chaque passage (docs/qualite.md §4) : mesures en base, puis anomalies."""

from collections import Counter

from gazette.comptage import par_source, taux_rejet

SEUIL_TAUX_REJET = 0.8
_ENCODAGE_CASSE = "Ã|â€"  # UTF-8 relu comme Latin-1 : « Ã© » pour « é », « â€™ » pour « ’ »


def mesurer(conn, heures: int = 24) -> dict[str, int]:
    """Nombre d'articles gardés en défaut, par contrôle, sur les `heures` dernières heures."""
    ligne = conn.execute(
        "SELECT count(*) FILTER (WHERE titre = ''),"
        " count(*) FILTER (WHERE titre ~ %s OR resume ~ %s),"
        " count(*) FILTER (WHERE publie_le > now())"
        " FROM articles_propres WHERE traite_le > now() - make_interval(hours => %s)",
        (_ENCODAGE_CASSE, _ENCODAGE_CASSE, heures),
    ).fetchone()
    return dict(zip(("titres_vides", "encodage_casse", "dates_futures"), ligne, strict=True))


def anomalies(mesures: dict[str, int], compte: Counter,
              seuil: float = SEUIL_TAUX_REJET) -> list[str]:
    """Une phrase par contrôle en échec ; liste vide si tout va bien."""
    trouvees = [f"{nom} = {n} (seuil 0)" for nom, n in mesures.items() if n > 0]
    for source, c in par_source(compte).items():
        if source != "TOTAL" and taux_rejet(c) > seuil:
            trouvees.append(f"taux de rejet {source} = {taux_rejet(c):.0%} (seuil {seuil:.0%})")
    return trouvees
