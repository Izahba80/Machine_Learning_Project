import pytest


@pytest.fixture(autouse=True)
def authentifier_les_clients_de_test(monkeypatch):
    """Isole les tests fonctionnels du stockage des utilisateurs réels."""
    from api import app as api_module
    from starlette.testclient import TestClient

    utilisateur_test = {
        "id": 1,
        "identifiant": "testeur",
        "role": "admin",
    }
    monkeypatch.setattr(
        api_module,
        "obtenir_utilisateur_connecte",
        lambda credentials=None: utilisateur_test,
    )

    requete_originale = TestClient.request

    def requete_avec_auth(client, *args, **kwargs):
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.setdefault("Authorization", "Bearer jeton-de-test")
        return requete_originale(client, *args, headers=headers, **kwargs)

    monkeypatch.setattr(TestClient, "request", requete_avec_auth)
