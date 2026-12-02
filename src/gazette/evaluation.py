"""Évaluation d'un run de regroupement : garde-fous, dérive, relecture humaine (TD 6).

Seuils : config/evaluation.yaml. Verdict enregistré sur le run (runs.verdict, runs.raisons) :
- « recale » : un garde-fou franchi ; les thèmes en base ne bougent pas ;
- « revue » : la règle de dérive franchie N runs quotidiens de suite ; thèmes écrits, à revoir ;
- « ok ».

Commandes (dans le conteneur app) :
    python -m gazette.evaluation ci                       # CI : collecte, nettoyage, évaluation
    python -m gazette.evaluation echantillon [run_id]     # CSV : 1 article par thème à relire
    python -m gazette.evaluation relecture --par NOM < fichier.csv
"""

import argparse
import csv
import io
import logging
import random
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[2]
SEUILS = RACINE / "config" / "evaluation.yaml"
RECALE, REVUE, OK = "recale", "revue", "ok"


def charger_seuils(chemin: Path = SEUILS) -> dict:
    return yaml.safe_load(chemin.read_text(encoding="utf-8"))


def garde_fous(m: dict, s: dict) -> list[str]:
    """Garde-fous franchis (vide = aucun)."""
    raisons = []
    if m["nb_themes"] < s["nb_themes_min"]:
        raisons.append(f"nb_themes {m['nb_themes']} < {s['nb_themes_min']}")
    if m.get("part_plus_gros_theme", 0) > s["part_plus_gros_theme_max"]:
        raisons.append(f"part_plus_gros_theme {m['part_plus_gros_theme']} > "
                       f"{s['part_plus_gros_theme_max']}")
    if m.get("part_bruit", 0) > s["part_bruit_max"]:
        raisons.append(f"part_bruit {m['part_bruit']} > {s['part_bruit_max']}")
    if m["silhouette"] is None or m["silhouette"] < s["silhouette_min"]:
        raisons.append(f"silhouette {m['silhouette']} < {s['silhouette_min']}")
    return raisons


def alertes_derive(m: dict, d: dict) -> list[str]:
    """Seuils de dérive franchis par un run. Une métrique absente (vieux run) ne déclenche rien."""
    alertes = []
    sil = m.get("silhouette")
    if sil is not None and sil < d["silhouette_min"]:
        alertes.append(f"silhouette {sil} < {d['silhouette_min']}")
    hors = m.get("part_hors_themes")
    if hors is not None and hors > d["part_hors_themes_max"]:
        alertes.append(f"part_hors_themes {hors} > {d['part_hors_themes_max']}")
    return alertes


def juger(m: dict, seuils: dict, precedents: list[dict]) -> tuple[str, list[str]]:
    """(verdict, raisons). `precedents` : métriques des runs quotidiens précédents, du plus récent."""
    raisons = garde_fous(m, seuils["garde_fous"])
    if raisons:
        return RECALE, raisons
    d = seuils["derive"]
    alertes = alertes_derive(m, d)
    avant = precedents[: d["runs_consecutifs"] - 1]
    if alertes and len(avant) == d["runs_consecutifs"] - 1 and all(
            alertes_derive(p, d) for p in avant):
        return REVUE, [f"dérive {d['runs_consecutifs']} jours de suite : {a}" for a in alertes]
    return OK, alertes  # une alerte isolée est notée, sans changer le verdict


# --- Base de données ---

def precedents(conn, fin: datetime, n: int) -> list[dict]:
    """Métriques du dernier run du pipeline de chacun des n jours précédant `fin`."""
    lignes = conn.execute(
        "SELECT metriques FROM ("
        "  SELECT DISTINCT ON (fenetre_fin::date) fenetre_fin, metriques FROM runs"
        "  WHERE declencheur = 'pipeline' AND verdict IS NOT NULL"
        "    AND fenetre_fin::date < %s::date"
        "  ORDER BY fenetre_fin::date DESC, fenetre_fin DESC) d"
        " ORDER BY fenetre_fin DESC LIMIT %s",
        (fin, n),
    ).fetchall()
    return [m for (m,) in lignes]


def echantillon(lignes: list[tuple], par_groupe: int, graine: str) -> list[tuple]:
    """Tirage stratifié : `par_groupe` article(s) au hasard dans chaque groupe (ligne[1] =
    numéro du thème, 0 = faits divers), trié par thème.

    Reproductible : la graine d'un groupe est `graine:numéro`, donc même run = même
    échantillon, et le tirage d'un groupe ne dépend pas des autres groupes. Décision du
    02/12 (decisions.md) : le tirage uniforme donnait 11 faits divers sur 20 articles relus.
    """
    groupes: dict = {}
    for ligne in sorted(lignes, key=lambda ligne: ligne[0]):
        groupes.setdefault(ligne[1], []).append(ligne)
    tirage = [ligne for numero, membres in groupes.items()
              for ligne in random.Random(f"{graine}:{numero}").sample(
                  membres, min(par_groupe, len(membres)))]
    return sorted(tirage, key=lambda ligne: (ligne[1] is None, ligne[1] or 0, ligne[0]))


def precision_ponderee(jugements: list[tuple[int, bool]], tailles: dict[int, int]) -> float | None:
    """Précision globale estimée : part de bien placés dans chaque groupe relu, pondérée par la
    taille du groupe (articles du run). Les groupes sans relecture sont ignorés ; None si aucun.

    Avec un article par groupe, un petit thème compte autant qu'un gros dans le tirage, mais
    pas dans cette estimation : un faits divers mal placé pèse 83 articles, pas 1.
    """
    par_groupe: dict[int, list[bool]] = {}
    for numero, bien in jugements:
        if numero in tailles:
            par_groupe.setdefault(numero, []).append(bien)
    total = sum(tailles[n] for n in par_groupe)
    if not total:
        return None
    return sum(tailles[n] * sum(b) / len(b) for n, b in par_groupe.items()) / total


def lire_relecture(texte: str) -> list[dict]:
    """Lignes remplies du CSV (bien_place = oui/non) ; les lignes laissées vides sont ignorées."""
    lignes = []
    for ligne in csv.DictReader(io.StringIO(texte), delimiter=";"):
        reponse = (ligne.get("bien_place") or "").strip().lower()
        if reponse in ("oui", "non"):
            lignes.append({**ligne, "bien_place": reponse == "oui"})
        elif reponse:
            raise ValueError(f"bien_place doit valoir oui ou non : {reponse!r}")
    return lignes


def _echantillon_cli(conn, run_id: str | None, par_groupe: int) -> str:
    if run_id is None:
        run_id = conn.execute(
            "SELECT run_id FROM runs WHERE declencheur = 'pipeline' AND verdict IN ('ok', 'revue')"
            " ORDER BY demarre_le DESC LIMIT 1").fetchone()[0]
    lignes = conn.execute(
        "SELECT at.article_id, at.numero, coalesce(t.nom, 'autres sujets'), a.titre"
        " FROM articles_themes at JOIN articles_propres a ON a.id = at.article_id"
        " LEFT JOIN themes t ON t.run_id = at.run_id AND t.numero = at.numero"
        " WHERE at.run_id = %s AND at.numero IS NOT NULL ORDER BY at.article_id",
        (run_id,)).fetchall()
    sortie = io.StringIO()
    w = csv.writer(sortie, delimiter=";")
    w.writerow(["run_id", "article_id", "numero", "theme", "titre", "bien_place", "commentaire"])
    for article_id, numero, theme, titre in echantillon(lignes, par_groupe, run_id):
        w.writerow([run_id, article_id, numero, theme, titre, "", ""])
    return sortie.getvalue()


def _relecture_cli(conn, texte: str, par_qui: str) -> str:
    lignes = lire_relecture(texte)
    with conn.transaction():
        for ligne in lignes:
            conn.execute(
                "INSERT INTO relectures (run_id, article_id, numero, bien_place, commentaire, par_qui)"
                " VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (run_id, article_id) DO UPDATE SET"
                " bien_place = EXCLUDED.bien_place, commentaire = EXCLUDED.commentaire,"
                " par_qui = EXCLUDED.par_qui, relu_le = now()",
                (ligne["run_id"], ligne["article_id"], int(ligne["numero"]) if ligne["numero"]
                 else None, ligne["bien_place"], ligne.get("commentaire") or None, par_qui))
    bien = sum(ligne["bien_place"] for ligne in lignes)
    texte = f"{len(lignes)} articles relus, {bien} bien placés"
    for run_id in sorted({ligne["run_id"] for ligne in lignes}):
        tailles = dict(conn.execute(
            "SELECT numero, taille FROM themes WHERE run_id = %s", (run_id,)).fetchall())
        p = precision_ponderee([(int(ligne["numero"]), ligne["bien_place"]) for ligne in lignes
                                if ligne["run_id"] == run_id and ligne["numero"]], tailles)
        if p is not None:
            texte += f" ; run {run_id[:8]} : précision pondérée par la taille des thèmes {p:.0%}"
    return texte


def _ci() -> int:
    """CI : base jetable, un passage de collecte, nettoyage, puis évaluation de la config de la PR.

    Pas de registre ni d'historique en CI : seuls les garde-fous comptent (pas la dérive).
    """
    import os
    import uuid

    from gazette import etat, migrer, nettoyage, themes
    from gazette.bronze import fetch_feed
    from gazette.brut import RACINE as BRUTS
    from gazette.brut import ecrire_items
    from gazette.collecte import parse_feed
    from gazette.embeddings import Encodeur
    from gazette.regles import regles_actives
    from gazette.sources import charger_sources

    migrer.migrer(os.environ["DATABASE_URL"])
    cfg = themes.charger_config()
    seuils = charger_seuils()
    with etat.connexion() as conn:
        etat.synchroniser(conn, charger_sources(actives_seulement=False))
        for s in etat.sources_actives(conn):
            try:
                t = fetch_feed(s["url_flux"], None, None)
                ecrire_items(parse_feed(t.contenu, s["slug"]))
            except Exception:  # une source en panne n'empêche pas d'évaluer
                logging.getLogger(__name__).exception("source %s en échec", s["slug"])
        items = nettoyage.lire(nettoyage.chemins_a_traiter(BRUTS, set()))
        propres, rejets = nettoyage.trier(items, regles_actives())
        nettoyage.enregistrer(conn, propres, rejets, "ci")
        encodeur = Encodeur(cfg["embeddings"]["modele"], cfg["embeddings"]["dossier_modeles"])
        m = themes.produire_themes(conn, str(uuid.uuid4()), datetime.now(UTC), cfg, encodeur,
                                   seuils=seuils, declencheur="ci", ecrire=False)
    print(f"## Évaluation de la config de la PR : **{m['verdict']}**\n")
    print(f"{len(propres)} articles propres collectés ; {m['nb_articles']} dans la fenêtre.\n")
    print("| métrique | valeur |\n|---|---|")
    for cle, valeur in m.items():
        if cle not in ("verdict", "raisons"):
            print(f"| {cle} | {valeur} |")
    if m["raisons"]:
        print("\nRaisons : " + " ; ".join(m["raisons"]))
    return 1 if m["verdict"] == RECALE else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(prog="python -m gazette.evaluation")
    sous = p.add_subparsers(dest="commande", required=True)
    sous.add_parser("ci")
    e = sous.add_parser("echantillon")
    e.add_argument("run_id", nargs="?")
    r = sous.add_parser("relecture")
    r.add_argument("--par", required=True)
    args = p.parse_args()
    if args.commande == "ci":
        sys.exit(_ci())
    from gazette import etat

    with etat.connexion() as conn:
        if args.commande == "echantillon":
            par_groupe = charger_seuils()["relecture"]["par_groupe"]
            sys.stdout.write(_echantillon_cli(conn, args.run_id, par_groupe))
        else:
            print(_relecture_cli(conn, sys.stdin.read(), args.par))
