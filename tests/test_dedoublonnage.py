"""Titres réels du brut (30/11/2026), après normaliser (préfixe retiré)."""

from gazette.dedoublonnage import SEUIL_D02, dedoublonner, jaccard, mots


def it(source, titre, publie_le, lien=None):
    return {"source": source, "titre": titre, "publie_le": publie_le,
            "lien": lien or f"https://{source}.example/{publie_le}"}


FIGARO = it("lefigaro", "Rima Hassan condamnée à six mois de prison avec sursis pour apologie "
            "du terrorisme", "2026-11-30T09:59:53+00:00")
# « Paris. Apologie… » : le préfixe « Paris » est déjà retiré par normaliser.
DNA = it("dna", "Apologie du terrorisme : Rima Hassan condamnée à six mois de prison avec "
         "sursis, sans peine d'inéligibilité", "2026-11-30T10:03:00+00:00")
LEPROGRES = {**DNA, "source": "leprogres", "lien": "https://leprogres.example/x"}

ESPAGNE = [
    it("lacroix", "Espagne : vers une mobilisation record aux élections législatives",
       "2026-11-29T16:27:12+00:00"),
    it("franceinfo", "Après huit ans de socialisme, le triomphe de la droite rebat les cartes "
       "en Espagne", "2026-11-30T09:21:36+00:00"),
    it("lemonde", "L’ombre de l’extrême droite en Espagne", "2026-11-30T08:45:06+00:00"),
]


def test_mots_apostrophes_droite_et_typographique():
    assert mots("d'inéligibilité") == mots("d’inéligibilité") == ["d", "inéligibilité"]


def test_rima_hassan_au_dessus_du_seuil():
    score = jaccard(set(mots(FIGARO["titre"])), set(mots(DNA["titre"])))
    assert round(score, 3) == 0.722
    assert score >= SEUIL_D02


def test_d01_meme_titre_d02_titre_retouche_original_le_plus_ancien():
    gardes, doublons = dedoublonner([LEPROGRES, DNA, FIGARO])
    assert gardes == [FIGARO]
    assert [(d["source"], r) for d, r in doublons] == [
        ("leprogres", "D02_doublon_approx"), ("dna", "D01_doublon_exact")]


def test_d01_meme_lien():
    copie = {**FIGARO, "titre": "Autre titre", "publie_le": "2026-11-30T11:00:00+00:00"}
    assert dedoublonner([FIGARO, copie])[1] == [(copie, "D01_doublon_exact")]


def test_meme_sujet_n_est_pas_un_doublon():
    gardes, doublons = dedoublonner(ESPAGNE)
    assert len(gardes) == 3 and doublons == []


def test_items_sans_lien_ne_sont_pas_des_doublons():
    a = {"titre": "Un premier titre", "publie_le": None}
    b = {"titre": "Tout autre chose", "publie_le": None}
    assert dedoublonner([a, b]) == ([a, b], [])


def test_d02_pas_dans_une_meme_source():
    # Faux positif mesuré le 01/12 (Jaccard 0,75) : deux articles météo distincts de nicematin.
    alpes = it("nicematin", "Jusqu’à -5 degrés le matin dans les Alpes-Maritimes, on fait le "
               "point sur les prévisions météo pour cette première semaine de décembre",
               "2026-11-30T06:00:00+00:00")
    var = it("nicematin", "Jusqu’à -2 degrés dans le Var, on fait le point sur les prévisions "
             "météo pour cette première semaine de décembre", "2026-11-30T07:00:00+00:00")
    assert dedoublonner([alpes, var]) == ([alpes, var], [])
