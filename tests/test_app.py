"""Fluxos de l'inventari: objectes, monedes, repartiment i historial."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.db import SEED_COINS, SEED_ITEMS, get_coins, get_item, init_db, list_items, session
from app.logic import coins_token, split_coins
from app.main import create_app
from app.settings import Settings


def make_client(tmp_path, **kwargs) -> TestClient:
    settings = Settings(
        data_dir=tmp_path,
        password=kwargs.get("password", ""),
        seed=kwargs.get("seed", True),
        campaign=kwargs.get("campaign", "La party"),
        journal="DELETE",
    )
    return TestClient(create_app(settings))


@pytest.fixture
def client(tmp_path):
    with make_client(tmp_path) as test_client:
        yield test_client


def items_of(client: TestClient):
    with session(client.app.state.settings) as conn:
        return list_items(conn)


def coins_of(client: TestClient):
    with session(client.app.state.settings) as conn:
        return get_coins(conn)


def test_home_shows_seed_stash(client: TestClient):
    page = client.get("/")
    assert page.status_code == 200
    assert 'lang="ca"' in page.text
    assert page.headers["cache-control"] == "no-store"
    assert "50,35" in page.text
    assert "156,26" in page.text
    assert "34,6" in page.text
    assert "1,56" in page.text
    assert "36,16" in page.text
    assert "Poció de curació" in page.text
    assert "Amulet sense identificar" in page.text
    assert "Màgic" in page.text
    assert "Sintonia" in page.text
    assert "Wei Ji" not in page.text
    names = [item.name for item in items_of(client)]
    assert set(names) == {item["name"] for item in SEED_ITEMS}
    positions = [page.text.index(name) for name in names]
    assert positions == sorted(positions)


def test_seed_runs_once(client: TestClient):
    init_db(client.app.state.settings)
    with session(client.app.state.settings) as conn:
        assert len(list_items(conn)) == len(SEED_ITEMS)
        count = conn.execute("SELECT COUNT(*) AS c FROM history").fetchone()["c"]
    assert count == 1
    assert coins_of(client) == SEED_COINS


def test_empty_campaign_without_seed(tmp_path):
    with make_client(tmp_path, seed=False) as client:
        page = client.get("/")
        assert "L'inventari és buit" in page.text
        assert 'class="total"' in page.text
        assert coins_of(client).copper == 0
        history = client.get("/historial")
        assert "Encara no hi ha cap moviment" in history.text


def test_item_lifecycle_and_escaping(client: TestClient):
    created = client.post(
        "/objectes",
        data={
            "name": "  <script>alert(1)</script>  ",
            "quantity": "2",
            "weight": "0,25",
            "value": "1,5",
            "notes": "</textarea><script>",
            "actor": "Laia",
        },
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert "Objecte afegit." in created.text
    assert "<script>alert" not in created.text
    assert "&lt;script&gt;" in created.text
    gem = next(item for item in items_of(client) if "script" in item.name)
    assert gem.quantity == 2
    assert gem.weight_lb == Decimal("0.25")
    assert gem.value_gp == Decimal("1.50")

    edited = client.post(
        f"/objectes/{gem.id}",
        data={
            "name": gem.name,
            "quantity": "3",
            "weight": "0,25",
            "value": "1,5",
            "notes": gem.notes,
            "actor": "Laia",
        },
        follow_redirects=True,
    )
    assert "Objecte actualitzat." in edited.text
    history = client.get("/historial")
    assert "Laia" in history.text
    assert "Ha afegit 2 ×" in history.text
    assert "quantitat 2 → 3" in history.text
    assert "&lt;script&gt;" in history.text

    edit_page = client.get(f"/objectes/{gem.id}/editar")
    assert "&lt;/textarea&gt;" in edit_page.text

    taken = client.post(
        f"/objectes/{gem.id}/agafar",
        data={"amount": "1", "actor": "Joan"},
        follow_redirects=True,
    )
    assert "Has agafat 1 ×" in taken.text
    assert get_item_quantity(client, gem.id) == 2
    assert "En queden 2." in client.get("/historial").text

    client.post(
        f"/objectes/{gem.id}/eliminar",
        data={"actor": "Joan"},
        follow_redirects=True,
    )
    assert all(item.id != gem.id for item in items_of(client))
    assert "Ha eliminat 2 ×" in client.get("/historial").text


def get_item_quantity(client: TestClient, item_id: int) -> int:
    with session(client.app.state.settings) as conn:
        item = get_item(conn, item_id)
    assert item is not None
    return item.quantity


def test_take_all_removes_the_stack(client: TestClient):
    torxa = next(item for item in items_of(client) if item.name == "Torxa")
    client.post(
        f"/objectes/{torxa.id}/agafar",
        data={"amount": "6", "actor": "Marta"},
        follow_redirects=True,
    )
    assert all(item.name != "Torxa" for item in items_of(client))
    page = client.get("/historial")
    assert "Marta" in page.text
    assert "Ja no en queda." in page.text


def test_rejects_bad_item_and_too_many_taken(client: TestClient):
    missing = client.post(
        "/objectes",
        data={"name": " ", "quantity": "1", "weight": "0", "value": "0"},
    )
    assert missing.status_code == 400
    assert "Cal un nom." in missing.text
    torxa = next(item for item in items_of(client) if item.name == "Torxa")
    too_many = client.post(f"/objectes/{torxa.id}/agafar", data={"amount": "9"})
    assert too_many.status_code == 400
    assert "6 × Torxa" in too_many.text
    assert get_item_quantity(client, torxa.id) == 6
    missing_page = client.get("/objectes/99999/editar")
    assert missing_page.status_code == 404
    assert "No hem trobat" in missing_page.text


def test_attunement_marks_the_item_magic(client: TestClient):
    client.post(
        "/objectes",
        data={
            "name": "Anell",
            "quantity": "1",
            "weight": "0",
            "value": "0",
            "attune": "si",
            "actor": "Júlia",
        },
        follow_redirects=True,
    )
    ring = next(item for item in items_of(client) if item.name == "Anell")
    assert ring.is_magic is True
    assert ring.requires_attunement is True
    page = client.get("/")
    assert 'value="Júlia"' in page.text


def test_unchanged_edit_does_not_grow_the_log(client: TestClient):
    rope = next(item for item in items_of(client) if item.name == "Corda (50 peus)")
    before = history_count(client)
    response = client.post(
        f"/objectes/{rope.id}",
        data={
            "name": rope.name,
            "quantity": str(rope.quantity),
            "weight": "5",
            "value": "1",
            "notes": rope.notes,
            "actor": "",
        },
        follow_redirects=True,
    )
    assert "Cap canvi." in response.text
    assert history_count(client) == before


def history_count(client: TestClient) -> int:
    with session(client.app.state.settings) as conn:
        return int(conn.execute("SELECT COUNT(*) AS c FROM history").fetchone()["c"])


def test_coin_update_split_and_conflict(client: TestClient):
    before = coins_of(client)
    saved = client.post(
        "/monedes",
        data={"cp": "0", "sp": "0", "ep": "0", "gp": "40", "pp": "0", "actor": "Joan"},
        follow_redirects=True,
    )
    assert "Monedes actualitzades." in saved.text
    assert coins_of(client).gp == 40
    assert "Ha canviat les monedes" in client.get("/historial").text

    rejected = client.post(
        "/monedes",
        data={"cp": "-1", "sp": "0", "ep": "0", "gp": "1", "pp": "0"},
    )
    assert rejected.status_code == 400
    assert coins_of(client).gp == 40

    stale = client.post(
        "/monedes",
        data={
            "cp": "1",
            "sp": "0",
            "ep": "0",
            "gp": "1",
            "pp": "0",
            "seen": coins_token(before),
            "actor": "Joan",
        },
    )
    assert stale.status_code == 400
    assert "han canviat mentrestant" in stale.text
    assert coins_of(client).gp == 40

    client.post(
        "/monedes",
        data={"cp": "15", "sp": "22", "ep": "4", "gp": "36", "pp": "1", "actor": "Joan"},
        follow_redirects=True,
    )
    purse = coins_of(client)
    preview = client.post(
        "/repartir",
        data={"players": "4", "electrum": "si", "action": "calcula", "actor": "Joan"},
    )
    assert preview.status_code == 200
    assert "1 PP, 2 GP, 1 EP, 8 CP (12,58 GP)." in preview.text
    assert coins_of(client) == purse

    plain = client.post("/repartir", data={"players": "4", "action": "calcula"})
    assert "1 PP, 2 GP, 5 SP, 8 CP" in plain.text

    applied = client.post(
        "/repartir",
        data={"players": "4", "electrum": "si", "action": "aplica", "actor": "Joan"},
        follow_redirects=True,
    )
    assert "Repartiment aplicat." in applied.text
    assert coins_of(client) == split_coins(purse, 4, use_electrum=True).remainder
    assert "Ha repartit les monedes entre 4 jugadors." in client.get("/historial").text

    refused = client.post("/repartir", data={"players": "0", "action": "calcula"})
    assert refused.status_code == 400


def test_who_cookie_and_safe_redirect(client: TestClient):
    response = client.post(
        "/qui",
        data={"actor": "Júlia", "next": "/historial"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/historial"
    page = client.get("/historial")
    assert 'value="Júlia"' in page.text

    poisoned = client.post(
        "/qui",
        data={"actor": "Joan", "next": "https://evil.example"},
        follow_redirects=False,
    )
    assert poisoned.headers["location"] == "/"
    slashed = client.post(
        "/qui",
        data={"actor": "Joan", "next": "//evil.example"},
        follow_redirects=False,
    )
    assert slashed.headers["location"] == "/"


def test_shared_password(tmp_path):
    with make_client(tmp_path, password="taula", seed=False) as client:
        health = client.get("/health")
        assert health.json() == {"ok": True}
        css = client.get("/static/style.css")
        assert css.status_code == 200
        assert "--gold" in css.text
        home = client.get("/", follow_redirects=False)
        assert home.status_code == 303
        assert home.headers["location"] == "/login"
        login = client.get("/login")
        assert "Contrasenya" in login.text
        bad = client.post("/login", data={"password": "no"}, follow_redirects=False)
        assert bad.status_code == 401
        ok = client.post("/login", data={"password": "taula"}, follow_redirects=False)
        assert ok.status_code == 303
        assert client.get("/").status_code == 200
        client.post("/sortir", follow_redirects=False)
        again = client.get("/", follow_redirects=False)
        assert again.status_code == 303
        client.cookies.set("session", "curt")
        assert client.get("/", follow_redirects=False).status_code == 303


def test_settings_from_env(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APP_PASSWORD", " secret ")
    monkeypatch.setenv("SEED", "0")
    monkeypatch.setenv("CAMPAIGN_NAME", "  Els Corbs  ")
    monkeypatch.setenv("SQLITE_JOURNAL", "delete")
    settings = Settings.from_env()
    assert settings.data_dir == tmp_path
    assert settings.password == "secret"
    assert settings.seed is False
    assert settings.campaign == "Els Corbs"
    assert settings.journal == "DELETE"
    monkeypatch.setenv("SQLITE_JOURNAL", "OFF")
    assert Settings.from_env().journal == "WAL"
