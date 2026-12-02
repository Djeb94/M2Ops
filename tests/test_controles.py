from collections import Counter

from gazette import alerte
from gazette.controles import anomalies

OK = {"titres_vides": 0, "encodage_casse": 0, "dates_futures": 0}


def test_aucune_anomalie():
    assert anomalies(OK, Counter({("dna", "garde"): 69, ("dna", "R01_gabarit"): 3})) == []


def test_mesure_au_dessus_de_zero():
    assert anomalies({**OK, "dates_futures": 2}, Counter()) == ["dates_futures = 2 (seuil 0)"]


def test_dates_futures_avec_tolerance():
    """La requête compare publie_le à now() + la tolérance, pas à now() seul."""
    from gazette import controles

    class Conn:
        def execute(self, sql, params):
            self.sql, self.params = sql, params
            return self

        def fetchone(self):
            return (0, 0, 0)

    conn = Conn()
    controles.mesurer(conn, heures=24)
    assert "publie_le > now() + make_interval(mins => %s)" in conn.sql
    assert conn.params[2:] == (controles.TOLERANCE_DATES_FUTURES_MIN, 24)
    # Au-dessus de la dérive mesurée le 02/12 (29 min 35 s), en dessous d'une erreur de fuseau (+1 h).
    assert 30 <= controles.TOLERANCE_DATES_FUTURES_MIN < 60


def test_taux_de_rejet_strictement_au_dessus_de_80_pourcent():
    compte = Counter({("a", "garde"): 2, ("a", "D01_doublon_exact"): 8,   # 80 % : toléré
                      ("b", "garde"): 1, ("b", "R01_gabarit"): 9})        # 90 % : alerte
    assert anomalies(OK, compte) == ["taux de rejet b = 90% (seuil 80%)"]


def test_message_borne_a_la_limite_discord():
    assert len(alerte.message(["x" * 3000])) == alerte.LIMITE_DISCORD


def test_sans_url_pas_d_envoi(monkeypatch):
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    assert alerte.envoyer(["titres_vides = 1 (seuil 0)"]) == "DISCORD_WEBHOOK_URL absent"


def test_discord_injoignable_ni_exception_ni_url(monkeypatch):
    """02/12 : Discord injoignable (Mac en veille) a fait échouer le flow, URL et token dans
    le message d'erreur stocké par Prefect."""
    url = "https://discord.example/api/webhooks/123/token-secret"

    def echec(url, json, timeout):
        raise alerte.requests.ConnectionError(f"Max retries exceeded with url: {url}")

    monkeypatch.setattr(alerte.requests, "post", echec)
    raison = alerte.envoyer(["x"], url=url)
    assert raison == "Discord injoignable (ConnectionError)"
    assert "token-secret" not in raison


def test_discord_refuse_statut_http(monkeypatch):
    class Reponse:
        status_code = 404

        def raise_for_status(self):
            raise alerte.requests.HTTPError("404 for url: https://…/token", response=self)

    monkeypatch.setattr(alerte.requests, "post", lambda url, json, timeout: Reponse())
    assert alerte.envoyer(["x"], url="https://discord.example/hook") == \
        "Discord injoignable (HTTPError, HTTP 404)"


def test_envoi_au_webhook(monkeypatch):
    envois = []

    class Reponse:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(alerte.requests, "post",
                        lambda url, json, timeout: envois.append((url, json)) or Reponse())
    assert alerte.envoyer(["dates_futures = 2 (seuil 0)"], url="https://discord.example/hook") is None
    assert envois == [("https://discord.example/hook",
                       {"content": "La gazette : contrôles en échec\n- dates_futures = 2 (seuil 0)"})]
