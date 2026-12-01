"""Dédoublonnage D01 (exact) et D02 (approché), après normaliser et les règles.

D02 ne compare que des sources différentes (décision du 01/12).
Limite : chaque item est comparé à tous les articles déjà gardés, O(n²).
Sur un jour de collecte (quelques centaines d'items) c'est négligeable ;
sur des mois de brut, il faudrait restreindre la fenêtre de comparaison.
"""

import re

SEUIL_D02 = 0.7
_MOT = re.compile(r"\w+")


def mots(titre: str) -> list[str]:
    """Mots du titre en minuscules, ponctuation retirée (apostrophes comprises)."""
    return _MOT.findall(titre.lower())


def jaccard(a: set[str], b: set[str]) -> float:
    """|a ∩ b| / |a ∪ b| ; 0 si les deux sont vides."""
    return len(a & b) / len(a | b) if a | b else 0.0


def dedoublonner(
    items: list[dict], deja_gardes: list[dict] = ()
) -> tuple[list[dict], list[tuple[dict, str]]]:
    """(gardés, doublons) ; le plus ancien publie_le est gardé comme original.

    deja_gardes : articles gardés lors des passages précédents (source, lien, titre) ;
    ils servent de référence mais ne sont pas renvoyés.
    """
    gardes, doublons = [], []
    liens = {g.get("lien") for g in deja_gardes}
    titres = {" ".join(mots(g["titre"])) for g in deja_gardes}
    ensembles = [(g.get("source"), set(mots(g["titre"]))) for g in deja_gardes]
    for it in sorted(items, key=lambda it: (it.get("publie_le") is None, it.get("publie_le") or "")):
        m, lien = mots(it["titre"]), it.get("lien")
        if (lien and lien in liens) or " ".join(m) in titres:
            doublons.append((it, "D01_doublon_exact"))
        elif any(src != it.get("source") and jaccard(set(m), e) >= SEUIL_D02
                 for src, e in ensembles):
            doublons.append((it, "D02_doublon_approx"))  # entre sources différentes
        else:
            gardes.append(it)
            ensembles.append((it.get("source"), set(m)))
        liens.add(lien)  # D01 : « déjà vu », doublons compris
        titres.add(" ".join(m))
    return gardes, doublons
