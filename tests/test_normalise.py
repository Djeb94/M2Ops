import pytest

from gazette.normalise import separer_prefixe


@pytest.mark.parametrize("titre, attendu", [
    ("Justice. Financement libyen : Sarkozy", ("Justice", "Financement libyen : Sarkozy")),
    ("Vidéo. $content.TitleNoTags", ("Vidéo", "$content.TitleNoTags")),
    ("Faits divers. Un accident", ("Faits divers", "Un accident")),
    ("États-Unis : un séisme", (None, "États-Unis : un séisme")),
    ("M. Macron en visite", (None, "M. Macron en visite")),
])
def test_separer_prefixe(titre, attendu):
    assert separer_prefixe(titre) == attendu