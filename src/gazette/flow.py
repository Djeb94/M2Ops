"""Flows Prefect : collecte des sources actives de sources.csv -> articles_bruts/."""
import time

from prefect import flow, get_run_logger, task

from gazette.bronze import fetch_feed
from gazette.brut import ecrire_items
from gazette.collecte import parse_feed
from gazette.sources import charger_sources


@task(retries=2, retry_delay_seconds=60)
def telecharger(url: str) -> bytes:
    return fetch_feed(url)


@task
def parser(contenu: bytes, source: str) -> list[dict]:
    return parse_feed(contenu, source)


@task
def ecrire(items: list[dict]) -> dict:
    return ecrire_items(items)


@flow(name="collecte-source")
def collecte(source: str, url: str) -> dict:
    """Une source -> articles_bruts/<source>/, une ligne de journal structurée."""
    logger = get_run_logger()
    debut = time.monotonic()
    compteurs = ecrire(parser(telecharger(url), source))
    compteurs["duree_s"] = round(time.monotonic() - debut, 2)
    logger.info(
        "source=%s recus=%d ecrits=%d ignores=%d duree_s=%.2f",
        source, compteurs["recus"], compteurs["ecrits"], compteurs["ignores"], compteurs["duree_s"],
    )
    return compteurs


@flow(name="collecte-toutes-sources")
def collecte_toutes() -> dict[str, dict]:
    """Toutes les sources actives. Une source en échec n'empêche pas les autres."""
    logger = get_run_logger()
    resultats, echecs = {}, []
    for s in charger_sources():
        try:
            resultats[s["slug"]] = collecte(s["slug"], s["url_flux"])
        except Exception:
            logger.exception("Échec de la collecte pour %s", s["slug"])
            echecs.append(s["slug"])
    if echecs:
        # Le flow passe en Failed (visible dans Prefect) mais les autres sources sont écrites.
        raise RuntimeError(f"Sources en échec : {', '.join(echecs)}")
    return resultats


if __name__ == "__main__":
    collecte_toutes()
