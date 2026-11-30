"""Tests du parseur sur des fixtures figées (3 items par source) : aucun accès réseau."""
from pathlib import Path

import pytest

from gazette.collecte import parse_feed

FIXTURES = Path(__file__).parent / "fixtures"
CHAMPS_ATTENDUS = {"id", "source", "lien", "titre", "resume", "publie_le", "rubrique", "payload"}

# slug -> (date UTC du 1er item, rubrique du 1er item)
ATTENDUS = {
    "lemonde": ("2026-11-13T10:42:43+00:00", "pixels"),          # URL, +0100 -> UTC
    "franceinfo": ("2026-11-30T05:56:47+00:00", "monde"),        # URL
    "liberation": ("2026-11-30T08:16:51+00:00", "environnement"),  # URL
    "lefigaro": ("2026-11-30T08:30:13+00:00", "International"),  # <category>
    "ladepeche": ("2026-11-30T08:17:53+00:00", "Guerre en Ukraine"),  # <category>, URL datée
    "leprogres": ("2026-11-30T06:00:00+00:00", "Économie"),      # <category>, GMT
    "nicematin": ("2026-11-30T08:15:05+00:00", "societe"),       # URL
    "dna": ("2026-11-30T05:30:00+00:00", "Économie"),            # <category>, GMT
    "lacroix": ("2026-11-30T12:43:53+00:00", "international"),   # URL
    "humanite": ("2026-11-30T13:01:00+00:00", "Société"),        # <category>
    "20minutes": ("2026-11-30T10:58:35+00:00", "Justice"),       # <category>
    "laprovence": ("2026-11-30T12:03:20+00:00", "Vidéos"),       # <category> (vidéo : TD 4)
}


def _items(slug):
    return parse_feed((FIXTURES / f"{slug}.xml").read_bytes(), slug)


@pytest.mark.parametrize("slug", ATTENDUS)
def test_lit_tous_les_items(slug):
    assert len(_items(slug)) == 3


@pytest.mark.parametrize("slug", ATTENDUS)
def test_ne_garde_que_les_champs_du_bornage(slug):
    # Pas d'image, pas de légende, pas de crédit photo : uniquement nos 7 champs.
    for item in _items(slug):
        assert set(item) == CHAMPS_ATTENDUS
        assert item["source"] == slug
        assert item["titre"] and item["lien"].startswith("https://")
        assert "<" not in item["resume"]


@pytest.mark.parametrize("slug", ATTENDUS)
def test_date_convertie_en_utc(slug):
    assert _items(slug)[0]["publie_le"] == ATTENDUS[slug][0]


@pytest.mark.parametrize("slug", ATTENDUS)
def test_rubrique(slug):
    assert _items(slug)[0]["rubrique"] == ATTENDUS[slug][1]


def _flux(item_xml):
    return f'<?xml version="1.0"?><rss version="2.0"><channel>{item_xml}</channel></rss>'.encode()


def test_url_datee_sans_category_donne_rubrique_vide():
    xml = _flux("<item><title>T</title><link>https://ex.fr/2026/11/30/a</link></item>")
    assert parse_feed(xml, "x")[0]["rubrique"] is None


def test_html_retire_de_l_extrait():
    xml = _flux(
        "<item><title>T</title><link>https://ex.fr/a</link>"
        "<description>&lt;img src='p.jpg'/&gt;&lt;p&gt;Texte&lt;/p&gt;</description></item>"
    )
    assert parse_feed(xml, "x")[0]["resume"] == "Texte"

@pytest.mark.parametrize("slug", ATTENDUS)
def test_payload_respecte_le_bornage(slug):
    for item in _items(slug):
        assert not any(k.startswith(("media_", "content", "author")) for k in item["payload"])


@pytest.mark.parametrize("slug", ATTENDUS)
def test_id_stable_pour_meme_source_et_lien(slug):
    assert _items(slug)[0]["id"] == _items(slug)[0]["id"]