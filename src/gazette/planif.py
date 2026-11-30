"""Planification : collecte de toutes les sources toutes les 30 min (heure de Paris).

*/30 tombe à :00 et :30, donc aussi à 7 h 00 pile, l'heure de parution de l'édition.
"""
from prefect.schedules import Cron

from gazette.flow import collecte_toutes

if __name__ == "__main__":
    # serve() déclare le deployment au serveur Prefect et reste actif pour exécuter les runs.
    collecte_toutes.serve(
        name="collecte-30min",
        schedules=[Cron("*/30 * * * *", timezone="Europe/Paris")],
    )
