"""Flows Prefect : collecte des sources actives de sources.csv -> bronze."""
from prefect import flow, get_run_logger, task

from gazette.bronze import ecrire_bronze, fetch_feed
from gazette.collecte import parse_feed
from gazette.sources import charger_sources


@task(retries=2, retry_delay_seconds=60)
def telecharger(url: str) -> bytes:
    return fetch_feed(url)


@task
def parser(contenu: bytes, source: str) -> list[dict]:
    return parse_feed(contenu, source)


@task
def ecrire(items: list[dict], source: str, url: str) -> str:
    return str(ecrire_bronze(items, source, url))


@flow(name="collecte-bronze")
def collecte(source: str, url: str) -> str:
    """Une source -> un fichier bronze."""
    logger = get_run_logger()
    items = parser(telecharger(url), source)
    chemin = ecrire(items, source, url)
    logger.info("%s : %d items écrits dans %s", source, len(items), chemin)
    return chemin


@flow(name="collecte-toutes-sources")
def collecte_toutes() -> dict[str, str]:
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
