from collections import Counter

from gazette import alerte
from gazette.controles import anomalies

OK = {"titres_vides": 0, "encodage_casse": 0, "dates_futures": 0}


def test_aucune_anomalie():
    assert anomalies(OK, Counter({("dna", "garde"): 69, ("dna", "R01_gabarit"): 3})) == []


def test_mesure_au_dessus_de_zero():
    assert anomalies({**OK, "dates_futures": 2}, Counter()) == ["dates_futures = 2 (seuil 0)"]


def test_taux_de_rejet_strictement_au_dessus_de_80_pourcent():
    compte = Counter({("a", "garde"): 2, ("a", "D01_doublon_exact"): 8,   # 80 % : toléré
                      ("b", "garde"): 1, ("b", "R01_gabarit"): 9})        # 90 % : alerte
    assert anomalies(OK, compte) == ["taux de rejet b = 90% (seuil 80%)"]


def test_message_borne_a_la_limite_discord():
    assert len(alerte.message(["x" * 3000])) == alerte.LIMITE_DISCORD


def test_sans_url_pas_d_envoi(monkeypatch):
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    assert alerte.envoyer(["titres_vides = 1 (seuil 0)"]) is False


def test_envoi_au_webhook(monkeypatch):
    envois = []

    class Reponse:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(alerte.requests, "post",
                        lambda url, json, timeout: envois.append((url, json)) or Reponse())
    assert alerte.envoyer(["dates_futures = 2 (seuil 0)"], url="https://discord.example/hook")
    assert envois == [("https://discord.example/hook",
                       {"content": "La gazette : contrôles en échec\n- dates_futures = 2 (seuil 0)"})]
