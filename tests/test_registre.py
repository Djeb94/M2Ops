"""Registre : identifiant de version et version précédente (sans base)."""

from gazette.registre import precedente, version_de
from gazette.themes import charger_config


def test_version_stable_et_sensible_au_contenu():
    cfg = charger_config()
    inverse = dict(reversed(list(cfg.items())))
    assert version_de(cfg) == version_de(inverse) and len(version_de(cfg)) == 12
    autre = {**cfg, "fenetre_heures": 48}
    assert version_de(autre) != version_de(cfg)


def test_precedente_d_apres_le_journal():
    journal = [("v1", "candidat"), ("v1", "promue"), ("v2", "candidat"), ("v1", "retiree"),
               ("v2", "promue"), ("v3", "candidat"), ("v3", "recalee")]
    assert precedente(journal, "v2") == "v1"  # v3 recalée n'a jamais été en production


def test_retour_arriere_puis_retour_a_l_actuelle():
    journal = [("v1", "promue"), ("v2", "promue"), ("v1", "retour_arriere")]
    assert precedente(journal, "v1") == "v2"


def test_pas_de_precedente():
    assert precedente([("v1", "promue")], "v1") is None
