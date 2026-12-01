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


def it(titre, prefixe=None, rubrique=""):
    return {"titre": titre, "prefixe": prefixe, "rubrique": rubrique}


@pytest.mark.parametrize("item_, attendu", [
    (it("Bélier : une journée faste", rubrique="horoscope"), "R04_horoscope"),
    (it("Découvrez nos offres", prefixe="Publi-communiqué"), "R05_publi"),
    (it("Contenu sponsorisé : la cuisine du Sud"), "R05_publi"),
    (it("Les vins de la vallée", rubrique="publi-communique"), "R05_publi"),
    (it("Mots fléchés du jour", rubrique="jeux"), "R06_jeux"),
    # Faux positifs écartés (docs/qualite.md §3) : règles ancrées, jamais « le mot apparaît ».
    (it("Le jeu des adversaires des Bleus", rubrique="sport"), None),
    (it("Un festival organisé en partenariat avec l'Unesco"), None),
    (it("Les partenaires d'Antoine Dupont", rubrique="sport"), None),
])
def test_regles_r04_r06(item_, attendu):
    assert appliquer_regles(item_, actives=TOUTES) == attendu
