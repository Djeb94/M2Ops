"""Flows Prefect : collecte des sources actives -> articles_bruts/, puis nettoyage -> base."""
import json
import time
from collections import Counter
from datetime import UTC, datetime

from prefect import flow, get_run_logger, task
from prefect.artifacts import create_markdown_artifact
from prefect.runtime import flow_run

from gazette import (
    alerte,
    controles,
    embeddings,
    etat,
    evaluation,
    nettoyage,
    rapport,
    registre,
    themes,
)
from gazette.bronze import Telechargement, fetch_feed
from gazette.brut import RACINE, ecrire_items
from gazette.collecte import parse_feed
from gazette.comptage import tableau, tableau_markdown
from gazette.regles import regles_actives
from gazette.sources import charger_sources


@task(retries=2, retry_delay_seconds=60)
def telecharger(url: str, etag: str | None, last_modified: str | None) -> Telechargement:
    return fetch_feed(url, etag, last_modified)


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
def collecte(
    source: str, url: str, etag: str | None = None, last_modified: str | None = None
) -> dict:
    """Une source -> articles_bruts/<source>/, une ligne de journal structurée."""
    logger = get_run_logger()
    debut = time.monotonic()
    t = telecharger(url, etag, last_modified)
    if t.contenu is None:  # 304 : flux inchangé, rien à parser ni à écrire
        compteurs = {"http": 304, "recus": 0, "ecrits": 0, "ignores": 0}
    else:
        compteurs = {"http": 200, **ecrire(parser(t.contenu, source))}
    compteurs.update(etag=t.etag, last_modified=t.last_modified)
    compteurs["duree_s"] = round(time.monotonic() - debut, 2)
    logger.info(
        "source=%s http=%d recus=%d ecrits=%d ignores=%d duree_s=%.2f",
        source, compteurs["http"], compteurs["recus"], compteurs["ecrits"],
        compteurs["ignores"], compteurs["duree_s"],
    )
    return compteurs


@flow(name="nettoyage")
def nettoyer_brut() -> dict:
    """Items bruts pas encore traités -> articles_propres ou rejets (une ligne de journal)."""
    logger = get_run_logger()
    actives = regles_actives()  # regles.toml lu une fois par passage
    with etat.connexion() as conn:
        items = nettoyage.lire(nettoyage.chemins_a_traiter(RACINE, nettoyage.ids_traites(conn)))
        propres, rejets = nettoyage.trier(items, actives, nettoyage.gardes_recents(conn))
        nettoyage.enregistrer(conn, propres, rejets, str(flow_run.id))
        compte = rapport.compte_en_base(conn)  # 24 h glissantes, ce passage compris
    par_regle = Counter(regle for _, regle in rejets)
    resume = f"lus={len(items)} propres={len(propres)} rejets={len(rejets)} " + " ".join(
        f"{r}={n}" for r, n in sorted(par_regle.items()))
    logger.info("nettoyage %s", resume.strip())
    # Même clé à chaque passage : Prefect garde l'historique des versions (onglet Artifacts).
    create_markdown_artifact(
        key="rapport-qualite",
        markdown=f"**Ce passage** : {resume.strip()}\n\n**Dernières 24 h**\n\n"
                 + tableau_markdown(compte),
        description="Rapport qualité : gardés / rejetés par règle, 24 h glissantes",
    )
    return {"lus": len(items), "propres": len(propres), **par_regle}


@flow(name="rapport-quotidien")
def rapport_quotidien() -> str:
    """Gardés et rejetés en base sur 24 h, par source et par règle, dans le journal Prefect."""
    with etat.connexion() as conn:
        compte = rapport.compte_en_base(conn)
    texte = tableau(compte)
    # L'artefact rapport-qualite est mis à jour à chaque nettoyage ; ici, la photo de 7 h.
    get_run_logger().info("rapport des dernières 24 h\n%s", texte)
    return texte


@flow(name="controles")
def controler() -> list[str]:
    """Contrôles de qualite.md §4 ; une anomalie = ERROR + alerte Discord, pas un échec du flow."""
    logger = get_run_logger()
    with etat.connexion() as conn:
        trouvees = controles.anomalies(controles.mesurer(conn), rapport.compte_en_base(conn))
    for a in trouvees:
        logger.error("contrôle en échec : %s", a)
    if trouvees and (raison := alerte.envoyer(trouvees)):
        logger.warning("alerte Discord non envoyée : %s", raison)
    if not trouvees:
        logger.info("contrôles OK")
    return trouvees


@flow(name="themes")
def regrouper_themes() -> dict:
    """Thèmes des dernières 24 h avec la version en service (registre), puis évaluation.

    Verdict sur le run : recale (thèmes en base inchangés), revue (dérive) ou ok.
    """
    logger = get_run_logger()
    seuils = evaluation.charger_seuils()
    with etat.connexion() as conn:
        version, cfg = registre.en_service(conn)  # plus de paramètres lus dans le fichier
        encodeur = embeddings.Encodeur(cfg["embeddings"]["modele"],
                                       cfg["embeddings"]["dossier_modeles"])
        m = themes.produire_themes(conn, str(flow_run.id), datetime.now(UTC), cfg, encodeur,
                                   seuils, version=version)
        lignes = themes.themes_du_run(conn, str(flow_run.id))
    m["version"] = version
    create_markdown_artifact(key="themes-du-jour",
                             markdown=themes.resume_markdown(str(flow_run.id), m, lignes),
                             description="Thèmes des dernières 24 h, verdict et métriques du run")
    logger.info("themes run_id=%s %s", flow_run.id, json.dumps(m, ensure_ascii=False))
    if m["verdict"] != evaluation.OK:
        texte = f"thèmes {m['verdict']} (run {flow_run.id}) : {' ; '.join(m['raisons'])}"
        (logger.error if m["verdict"] == evaluation.RECALE else logger.warning)(texte)
        if raison := alerte.envoyer([texte]):
            logger.warning("alerte Discord non envoyée : %s", raison)
    return m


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
                r = collecte(s["slug"], s["url_flux"], s["etag"], s["last_modified"])
                etat.noter_reussite(conn, s["slug"], r["etag"], r["last_modified"])
                resultats[s["slug"]] = r
            except Exception:
                n = etat.noter_echec(conn, s["slug"])
                logger.exception("source=%s échec %d/%d", s["slug"], n, etat.SEUIL_SOMMEIL)
                echecs.append(s["slug"])
    nettoyer_brut()  # même si une source a échoué : les autres ont écrit du brut
    controler()
    # Heure PRÉVUE du run, pas l'heure courante : le 02/12, Mac en veille, le run de 7 h a
    # démarré à 7 h 02 et atteint cette ligne à 12 h 12 ; ni rapport ni thèmes ce jour-là.
    if rapport.est_passage_de_7h(flow_run.scheduled_start_time):
        rapport_quotidien()
        regrouper_themes()  # après le nettoyage, une fois par jour
    if echecs:
        # Le flow passe en Failed (visible dans Prefect) mais les autres sources sont écrites.
        raise RuntimeError(f"Sources en échec : {', '.join(echecs)}")
    return resultats


if __name__ == "__main__":
    collecte_toutes()
