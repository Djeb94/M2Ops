"""Partie pure du nettoyage (sans base) : sélection des fichiers et tri propres / rejets."""

import json

from gazette.dedoublonnage import dedoublonner
from gazette.nettoyage import chemins_a_traiter, lire, trier

LEFIGARO = {"id": "a1", "source": "lefigaro", "lien": "https://lefigaro.example/1",
            "titre": "Rima Hassan condamnée à six mois de prison avec sursis pour apologie "
                     "du terrorisme", "publie_le": "2026-11-30T09:59:53+00:00"}
DNA = {"id": "b2", "source": "dna", "lien": "https://dna.example/2",
       "titre": "Paris. Apologie du terrorisme : Rima Hassan condamnée à six mois de prison "
                "avec sursis, sans peine d'inéligibilité", "publie_le": "2026-11-30T10:03:00+00:00"}
GABARIT = {"id": "c3", "source": "dna", "lien": "https://dna.example/3",
           "titre": "Vidéo. $content.TitleNoTags", "publie_le": None}


def test_seuls_les_fichiers_non_traites(tmp_path):
    (tmp_path / "dna").mkdir()
    for it in (DNA, GABARIT):
        (tmp_path / "dna" / f"{it['id']}.json").write_text(json.dumps(it), encoding="utf-8")
    chemins = chemins_a_traiter(tmp_path, deja_traites={"b2"})
    assert [it["id"] for it in lire(chemins)] == ["c3"]


def test_chaque_item_va_dans_une_seule_liste():
    propres, rejets = trier([DNA, GABARIT, LEFIGARO], actives={"R01_gabarit"})
    assert [it["id"] for it in propres] == ["a1"]
    assert sorted((it["id"], r) for it, r in rejets) == [
        ("b2", "D02_doublon_approx"), ("c3", "R01_gabarit")]


def test_doublon_d_un_article_garde_au_passage_precedent():
    # LEFIGARO est déjà en base (passage de 10 h 00) ; DNA arrive au passage de 10 h 30.
    deja = [{"source": "lefigaro", "lien": LEFIGARO["lien"], "titre": LEFIGARO["titre"]}]
    propres, rejets = trier([DNA], actives=set(), deja_gardes=deja)
    assert propres == [] and [(it["id"], r) for it, r in rejets] == [("b2", "D02_doublon_approx")]


def test_deja_gardes_ne_sont_pas_renvoyes():
    deja = [{"source": "lefigaro", "lien": LEFIGARO["lien"], "titre": LEFIGARO["titre"]}]
    assert dedoublonner([LEFIGARO], deja) == ([], [(LEFIGARO, "D01_doublon_exact")])
