import json
from collections import Counter

from gazette.comptage import compter, lire_bruts

ITEMS = [
    {"source": "a", "titre": "VIDÉO. Un essai refusé"},
    {"source": "a", "titre": "Un vrai titre"},
    {"source": "b", "titre": "Vidéo. $content.TitleNoTags"},
]


def test_compter_premiere_regle_gagne():
    # « Vidéo. $content… » répond à R01 et R02 : R01, première de la liste, l'emporte.
    assert compter(ITEMS, {"R01_gabarit", "R02_video"}) == Counter({
        ("a", "R02_video"): 1, ("a", "garde"): 1, ("b", "R01_gabarit"): 1})


def test_compter_regle_desactivee():
    assert compter(ITEMS, {"R01_gabarit"})[("a", "garde")] == 2


def test_lire_bruts(tmp_path):
    (tmp_path / "a").mkdir()
    for i, it in enumerate(ITEMS[:2]):
        (tmp_path / "a" / f"{i}.json").write_text(json.dumps(it), encoding="utf-8")
    assert [it["titre"] for it in lire_bruts(tmp_path)] == ["VIDÉO. Un essai refusé", "Un vrai titre"]
