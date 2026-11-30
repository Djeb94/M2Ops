"""Cohérence du référentiel sources.csv."""
from pathlib import Path

from gazette.sources import charger_sources

FIXTURES = Path(__file__).parent / "fixtures"


def _toutes():
    return charger_sources(actives_seulement=False)


def test_au_moins_quatre_pqn_et_quatre_pqr_actives():
    # On compte le type (PQN/PQR) et pas la région : Franceinfo est nationale mais pas de la PQN.
    types = [s["type"] for s in charger_sources()]
    assert types.count("PQN") >= 4
    assert types.count("PQR") >= 4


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
