from collections import Counter
from datetime import UTC, datetime

from gazette.comptage import par_source, tableau, taux_rejet
from gazette.rapport import est_passage_de_7h

COMPTE = Counter({("dna", "garde"): 69, ("dna", "R01_gabarit"): 3, ("leprogres", "garde"): 2,
                  ("leprogres", "D01_doublon_exact"): 8})


def test_taux_de_rejet_par_source_et_total():
    lignes = par_source(COMPTE)
    assert round(taux_rejet(lignes["leprogres"]), 2) == 0.8
    assert sum(lignes["TOTAL"].values()) == 82


def test_tableau_une_ligne_par_source_plus_total():
    assert [ligne.split()[0] for ligne in tableau(COMPTE).splitlines()] == [
        "source", "dna", "leprogres", "TOTAL"]


def test_passage_de_7h_heure_de_paris():
    # 1er décembre : Paris = UTC+1.
    assert est_passage_de_7h(datetime(2026, 12, 1, 6, 0, tzinfo=UTC))
    assert not est_passage_de_7h(datetime(2026, 12, 1, 7, 0, tzinfo=UTC))
    assert not est_passage_de_7h(datetime(2026, 12, 1, 6, 30, tzinfo=UTC))


def test_passage_de_7h_juge_sur_l_heure_prevue_du_run():
    """Le flow passe l'heure PRÉVUE (scheduled_start_time) : cas réels du 02/12, Mac en veille."""
    prevu_7h00 = datetime(2026, 12, 2, 6, 0, tzinfo=UTC)    # legendary-lion, fini à 12 h 12
    prevu_6h30 = datetime(2026, 12, 2, 5, 30, tzinfo=UTC)   # free-cockatrice, démarré à 7 h 02
    assert est_passage_de_7h(prevu_7h00)
    assert not est_passage_de_7h(prevu_6h30)
    assert not est_passage_de_7h(datetime(2026, 12, 2, 11, 12, tzinfo=UTC))  # l'heure de fin


def test_tableau_markdown_pour_l_artefact():
    from gazette.comptage import tableau_markdown

    tableau, legende = tableau_markdown(COMPTE).split("\n\n")
    lignes = tableau.splitlines()
    assert lignes[0].startswith("| source | gardés | R01 | R02 |")
    assert lignes[-1].startswith("| TOTAL | 71 | 3 |") and lignes[-1].endswith(" | 13% |")
    assert "**R01** gabarit" in legende and "**D02** doublon approx" in legende
