"""Rapport quotidien : articles gardés et rejetés en base sur 24 h, par source et par règle.

python -m gazette.rapport (à lancer dans le conteneur app) ; produit aussi au passage de 7 h.
"""

from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

from gazette.comptage import GARDE, tableau

PARIS = ZoneInfo("Europe/Paris")


def compte_en_base(conn, heures: int = 24) -> Counter:
    """(source, « garde » ou règle) -> nombre de lignes écrites dans les `heures` dernières heures."""
    lignes = conn.execute(
        "SELECT source, %s::text, count(*) FROM articles_propres"
        " WHERE traite_le > now() - make_interval(hours => %s) GROUP BY source"
        " UNION ALL SELECT source, regle, count(*) FROM rejets"
        " WHERE traite_le > now() - make_interval(hours => %s) GROUP BY source, regle",
        (GARDE, heures, heures),
    )
    return Counter({(source, regle): n for source, regle, n in lignes})


def est_passage_de_7h(maintenant: datetime) -> bool:
    """Le passage planifié de 7 h 00 (heure de Paris), celui de l'édition."""
    local = maintenant.astimezone(PARIS)
    return local.hour == 7 and local.minute < 30


if __name__ == "__main__":
    from gazette.etat import connexion

    with connexion() as conn:
        print(tableau(compte_en_base(conn)))
