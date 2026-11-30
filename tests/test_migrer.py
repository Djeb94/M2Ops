"""Choix des migrations à appliquer : sans base de données."""
from gazette.migrer import DOSSIER, a_appliquer


def test_ordre_numerique_et_deja_appliquees_ignorees(tmp_path):
    for nom in ("002_b.sql", "001_a.sql", "010_c.sql", "notes.txt"):
        (tmp_path / nom).write_text("SELECT 1;")
    restantes = a_appliquer(tmp_path, deja_appliquees={"001_a.sql"})
    assert [f.name for f in restantes] == ["002_b.sql", "010_c.sql"]


def test_les_migrations_du_projet_sont_numerotees():
    noms = [f.name for f in a_appliquer(DOSSIER, set())]
    assert noms and noms[0] == "001_sources.sql"
    assert all(n[:3].isdigit() and n[3] == "_" for n in noms)
