import pytest

from gazette.regles import appliquer_regles


def item(titre, prefixe=None):
    return {"titre": titre, "prefixe": prefixe}


@pytest.mark.parametrize("it, attendu", [
    (item("$content.TitleNoTags", "Vidéo"), "R01_gabarit"),
    (item("Plafonds effondrés, moisissures", "VIDÉO"), "R02_video"),
    (item("Notre programme télé et podcast de la semaine"), "R03_programme_tv"),
    (item("Une Roquebrunoise remporte le concours Maestro Chef"), None),
    (item("Financement libyen : Sarkozy", "Justice"), None),
])
def test_appliquer_regles(it, attendu):
    assert appliquer_regles(it) == attendu