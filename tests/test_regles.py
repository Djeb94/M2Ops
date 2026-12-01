import pytest

from gazette.regles import REGLES, appliquer_regles, regles_actives

TOUTES = {nom for nom, _ in REGLES}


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
    assert appliquer_regles(it, actives=TOUTES) == attendu


def test_regle_desactivee_ne_rejette_pas():
    video = item("Plafonds effondrés", "VIDÉO")
    assert appliquer_regles(video, actives={"R01_gabarit", "R03_programme_tv"}) is None


def test_regle_inconnue_refusee(tmp_path):
    config = tmp_path / "regles.toml"
    config.write_text("[regles]\nR02_vidoe = true\n", encoding="utf-8")
    with pytest.raises(ValueError):
        regles_actives(config)


def test_fichier_du_projet_valide():
    assert regles_actives() <= TOUTES
