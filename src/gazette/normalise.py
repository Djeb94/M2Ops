"""Normalisation des items bruts : une fonction pure par transformation."""

import re

# « Justice. Financement libyen… » : 1 à 3 mots, initiale majuscule,
# au moins 3 lettres au premier mot (pour ne pas couper « M. Macron »).
_PREFIXE = re.compile(r"^([A-ZÀ-Ý][\w'’-]{2,}(?: [\w'’-]+){0,2})\. +(?=\S)")


def separer_prefixe(titre: str) -> tuple[str | None, str]:
    """Renvoie (préfixe, titre sans préfixe) ; préfixe None s'il n'y en a pas."""
    m = _PREFIXE.match(titre)
    if not m:
        return None, titre
    return m.group(1), titre[m.end():]