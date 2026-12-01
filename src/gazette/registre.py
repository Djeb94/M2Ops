"""Registre des versions du modèle (TD 6) : laquelle est en service, promotion, retour arrière.

Une version = le contenu de config/clustering.yaml (modèle d'embeddings + paramètres) ; son
identifiant est le sha256 court de ce contenu. Le pipeline lit les paramètres de la version
« production » dans la table versions_modele, plus dans le fichier.

Commandes (dans le conteneur app) :
    python -m gazette.registre en-service
    python -m gazette.registre historique
    python -m gazette.registre deployer [--config FICHIER]   # au démarrage de l'app
    python -m gazette.registre retour-arriere --par NOM
    python -m gazette.registre promouvoir VERSION --par NOM
"""

import argparse
import hashlib
import json
import os
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

PRODUCTION, CANDIDAT, RETIREE, RECALEE = "production", "candidat", "retiree", "recalee"


def version_de(params: dict) -> str:
    """Identifiant stable : même contenu (quel que soit l'ordre des clés) = même version."""
    texte = json.dumps(params, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(texte.encode()).hexdigest()[:12]


def precedente(journal: list[tuple[str, str]], actuelle: str) -> str | None:
    """Dernière version promue avant `actuelle`, d'après le journal [(version, action)] trié
    du plus ancien au plus récent. Fonction pure."""
    promues = [v for v, action in journal if action in ("promue", "retour_arriere")]
    for v in reversed(promues):
        if v != actuelle:
            return v
    return None


# --- Base de données ---

def en_service(conn) -> tuple[str, dict]:
    """(version, params) de la version en production. Erreur claire s'il n'y en a pas."""
    ligne = conn.execute(
        "SELECT version, params FROM versions_modele WHERE statut = 'production'").fetchone()
    if ligne is None:
        raise RuntimeError("aucune version en production : lancer `python -m gazette.registre "
                           "deployer`")
    return ligne[0], ligne[1]


def _noter(conn, version: str, action: str, par_qui: str, detail: str | None = None) -> None:
    conn.execute("INSERT INTO registre_journal (version, action, par_qui, detail)"
                 " VALUES (%s, %s, %s, %s)", (version, action, par_qui, detail))


def mettre_en_production(conn, version: str, par_qui: str, action: str = "promue",
                         detail: str | None = None) -> None:
    """La version passe en production, l'ancienne est retirée ; tracé dans le journal."""
    with conn.transaction():
        ancienne = conn.execute(
            "UPDATE versions_modele SET statut = 'retiree' WHERE statut = 'production'"
            " AND version <> %s RETURNING version", (version,)).fetchone()
        conn.execute("UPDATE versions_modele SET statut = 'production', promue_le = now(),"
                     " par_qui = %s WHERE version = %s", (par_qui, version))
        if ancienne:
            _noter(conn, ancienne[0], "retiree", par_qui, f"remplacée par {version}")
        _noter(conn, version, action, par_qui, detail)


def retour_arriere(conn, par_qui: str) -> tuple[str, str]:
    """Remet en production la version précédente. Renvoie (ancienne, remise)."""
    actuelle, _ = en_service(conn)
    journal = conn.execute(
        "SELECT version, action FROM registre_journal ORDER BY id").fetchall()
    cible = precedente(journal, actuelle)
    if cible is None:
        raise RuntimeError("pas de version précédente dans le registre")
    mettre_en_production(conn, cible, par_qui, "retour_arriere", f"retour depuis {actuelle}")
    return actuelle, cible


def promouvoir(conn, version: str, par_qui: str) -> None:
    statut = conn.execute("SELECT statut FROM versions_modele WHERE version = %s",
                          (version,)).fetchone()
    if statut is None:
        raise RuntimeError(f"version inconnue : {version}")
    if statut[0] == RECALEE:
        raise RuntimeError(f"version {version} recalée à l'évaluation : pas de promotion")
    mettre_en_production(conn, version, par_qui)


def deployer(conn, params: dict, par_qui: str, evaluer) -> str:
    """Au démarrage de l'app : la config de l'image est enregistrée si elle est nouvelle,
    évaluée sur les données réelles des dernières 24 h, et promue si elle passe.

    Une version déjà connue n'est pas touchée : un retour arrière survit au redémarrage.
    `evaluer(params, version) -> (run_id, verdict, raisons)`. Renvoie un message.
    """
    version = version_de(params)
    if conn.execute("SELECT 1 FROM versions_modele WHERE version = %s", (version,)).fetchone():
        return f"version {version} déjà dans le registre : rien à faire"
    conn.execute("INSERT INTO versions_modele (version, params) VALUES (%s, %s)",
                 (version, json.dumps(params)))
    _noter(conn, version, CANDIDAT, par_qui, "config de l'image déployée")
    run_id, verdict, raisons = evaluer(params, version)
    conn.execute("UPDATE versions_modele SET run_id = %s WHERE version = %s", (run_id, version))
    if verdict == "recale":
        conn.execute("UPDATE versions_modele SET statut = 'recalee' WHERE version = %s",
                     (version,))
        _noter(conn, version, RECALEE, par_qui, "; ".join(raisons))
        return f"version {version} RECALÉE ({'; '.join(raisons)}) : la production ne change pas"
    mettre_en_production(conn, version, par_qui, detail=f"évaluée par le run {run_id} : {verdict}")
    return f"version {version} promue en production (run {run_id} : {verdict})"


def _evaluer_au_deploiement(conn):
    from gazette import evaluation, themes
    from gazette.embeddings import Encodeur

    seuils = evaluation.charger_seuils()

    def evaluer(params, version):
        run_id = str(uuid.uuid4())
        e = params["embeddings"]
        m = themes.produire_themes(conn, run_id, datetime.now(UTC), params,
                                   Encodeur(e["modele"], e["dossier_modeles"]), seuils,
                                   version=version, declencheur="deploiement", ecrire=False)
        return run_id, m["verdict"], m["raisons"]
    return evaluer


if __name__ == "__main__":
    p = argparse.ArgumentParser(prog="python -m gazette.registre")
    sous = p.add_subparsers(dest="commande", required=True)
    sous.add_parser("en-service")
    sous.add_parser("historique")
    d = sous.add_parser("deployer")
    d.add_argument("--config", type=Path)
    r = sous.add_parser("retour-arriere")
    r.add_argument("--par", required=True)
    pr = sous.add_parser("promouvoir")
    pr.add_argument("version")
    pr.add_argument("--par", required=True)
    args = p.parse_args()

    from gazette import etat, themes

    with etat.connexion() as conn:
        if args.commande == "en-service":
            v, params = en_service(conn)
            promue_le, par_qui = conn.execute(
                "SELECT promue_le, par_qui FROM versions_modele WHERE version = %s",
                (v,)).fetchone()
            print(f"version {v}, en production depuis {promue_le:%d/%m/%Y %H:%M} UTC ({par_qui})")
            print(json.dumps(params, ensure_ascii=False, indent=2))
        elif args.commande == "historique":
            for le, version, action, par_qui, detail in conn.execute(
                    "SELECT le, version, action, par_qui, detail FROM registre_journal"
                    " ORDER BY id").fetchall():
                print(f"{le:%d/%m %H:%M}  {version}  {action:<15} {par_qui:<28} {detail or ''}")
        elif args.commande == "deployer":
            params = themes.charger_config(args.config) if args.config else themes.charger_config()
            qui = f"deploiement image {os.environ.get('GIT_SHA', 'locale')}"
            print(deployer(conn, params, qui, _evaluer_au_deploiement(conn)))
        elif args.commande == "retour-arriere":
            ancienne, remise = retour_arriere(conn, args.par)
            print(f"retour arrière : {ancienne} -> {remise} (en production)")
        else:
            promouvoir(conn, args.version, args.par)
            print(f"version {args.version} en production")
    sys.exit(0)
