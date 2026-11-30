"""Idempotence : deux passages sur les mêmes items ne créent aucun doublon."""
from pathlib import Path

from gazette.brut import ecrire_items
from gazette.collecte import parse_feed

FIXTURE = Path(__file__).parent / "fixtures" / "lemonde.xml"


def test_deux_passages_zero_doublon(tmp_path):
    items = parse_feed(FIXTURE.read_bytes(), "lemonde")
    premier = ecrire_items(items, tmp_path)
    second = ecrire_items(items, tmp_path)
    assert premier == {"recus": 3, "ecrits": 3, "ignores": 0}
    assert second == {"recus": 3, "ecrits": 0, "ignores": 3}
    assert len(list(tmp_path.rglob("*.json"))) == 3