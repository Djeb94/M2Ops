"""Flows Prefect : collecte des sources actives de sources.csv -> articles_bruts/."""
import time

from prefect import flow, get_run_logger, task

from gazette import etat
from gazette.bronze import fetch_feed
from gazette.brut import ecrire_items
from gazette.collecte import parse_feed
from gazette.sources import charger_sources


@task(retries=2, retry_delay_seconds=60)
def telecharger(url: str) -> bytes:
    return fetch_feed(url)


@task
def parser(contenu: bytes, source: str) -> list[dict]:
    items = parse_feed(contenu, source)
    if not items:  # 200 mais rien d'exploitable (page HTML, XML cassé) : c'est un échec
        raise ValueError(f"source={source} : flux vide ou illisible")
    return items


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
    """Sources actives et éveillées. Une source en échec n'empêche pas les autres."""
    logger = get_run_logger()
    resultats, echecs = {}, []
    with etat.connexion() as conn:
        etat.synchroniser(conn, charger_sources(actives_seulement=False))
        eveillees, endormies = etat.repartir(etat.sources_actives(conn))
        for s in endormies:  # WARNING : visible dans Prefect, quelqu'un doit la réveiller
            logger.warning(
                "source=%s EN SOMMEIL (%d échecs consécutifs), non collectée",
                s["slug"], s["echecs_consecutifs"],
            )
        for s in eveillees:
            try:
                resultats[s["slug"]] = collecte(s["slug"], s["url_flux"])
                etat.noter_reussite(conn, s["slug"])
            except Exception:
                n = etat.noter_echec(conn, s["slug"])
                logger.exception("source=%s échec %d/%d", s["slug"], n, etat.SEUIL_SOMMEIL)
                echecs.append(s["slug"])
    if echecs:
        # Le flow passe en Failed (visible dans Prefect) mais les autres sources sont écrites.
        raise RuntimeError(f"Sources en échec : {', '.join(echecs)}")
    return resultats


if __name__ == "__main__":
    collecte_toutes()
