"""Normalisation des items bruts : une fonction pure par transformation."""

import html
import re
import unicodedata

# « Justice. Financement libyen… » : 1 à 3 mots, initiale majuscule,
# au moins 3 lettres au premier mot (pour ne pas couper « M. Macron »).
_PREFIXE = re.compile(r"^([A-ZÀ-Ý][\w'’-]{2,}(?: [\w'’-]+){0,2})\. +(?=\S)")


def separer_prefixe(titre: str) -> tuple[str | None, str]:
    """Renvoie (préfixe, titre sans préfixe) ; préfixe None s'il n'y en a pas."""
    m = _PREFIXE.match(titre)
    if not m:
        return None, titre
    return m.group(1), titre[m.end():]


_BALISE = re.compile(r"<[^>]+>")
_ESPACES = re.compile(r"\s+")
LONGUEUR_EXTRAIT = 300


def nettoyer_texte(texte: str | None) -> str:
    """Retire balises HTML et entités, réduit les espaces."""
    texte = html.unescape(_BALISE.sub(" ", texte or ""))
    return _ESPACES.sub(" ", texte).strip()


def borner(texte: str, n: int = LONGUEUR_EXTRAIT) -> str:
    """Au plus n caractères, « … » compris ; coupe au dernier espace s'il y en a un."""
    if len(texte) <= n:
        return texte
    coupe = texte[:n].rsplit(" ", 1)[0]
    return coupe[: n - 1] + "…"


def normaliser_rubrique(rubrique: str | None) -> str:
    """« Société » -> « societe » : minuscules, sans accents."""
    ascii_ = unicodedata.normalize("NFKD", rubrique or "").encode("ascii", "ignore").decode()
    return ascii_.strip().lower()


def normaliser(item: dict) -> dict:
    """Copie normalisée de l'item ; le préfixe est gardé pour la règle R02."""
    prefixe, titre = separer_prefixe(nettoyer_texte(item["titre"]))
    return {**item, "titre": titre, "prefixe": prefixe,
            "resume": borner(nettoyer_texte(item.get("resume"))),
            "rubrique": normaliser_rubrique(item.get("rubrique"))}
