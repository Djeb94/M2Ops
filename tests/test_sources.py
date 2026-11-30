"""Cohérence du référentiel sources.csv."""
from pathlib import Path

from gazette.sources import charger_sources

FIXTURES = Path(__file__).parent / "fixtures"


def _toutes():
    return charger_sources(actives_seulement=False)


def test_quatre_nationales_et_quatre_locales():
    regions = [s["region"] for s in _toutes()]
    assert regions.count("National") == 4
    assert len(regions) - regions.count("National") == 4


def test_slugs_uniques_et_urls_https():
    sources = _toutes()
    assert len({s["slug"] for s in sources}) == len(sources)
    assert all(s["url_flux"].startswith("https://") for s in sources)
    assert all(s["actif"] in {"oui", "non"} for s in sources)


def test_chaque_source_a_sa_fixture():
    for s in _toutes():
        assert (FIXTURES / f"{s['slug']}.xml").exists(), s["slug"]


def test_par_defaut_seules_les_sources_actives():
    assert all(s["actif"] == "oui" for s in charger_sources())
