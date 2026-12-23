from decimal import Decimal

import pytest
from sqlalchemy import update

from app.db.models import Account

BASE = "/api/v1/accounts"

def payload(**overrides):
    base = {
        "name": "Omm",
        "email": "omm@example.com",
        "date_of_birth": "2000-01-01",
        "pin": "1234"
    }
    return {**base, **overrides}

async def create(client, **overrides) -> dict:
    resp = await client.post(BASE, json=payload(**overrides))
    assert resp.status_code == 201, resp.text
    return resp.json()

# ---------- POST /accounts ----------

async def test_create_account_returns_201_and_hides_secrets(client):
    resp = await client.post(BASE, json=payload())
    assert resp.status_code == 201
    body = resp.json()

    assert len(body["account_number"]) == 10 and body["account_number"].isdigit()
    assert Decimal(body["balance"]) == 0
    assert body["status"] == "active"
    assert body["customer"]["email"] == "omm@example.com"

    # the secret-leak checks
    assert "pin_hash" not in resp.text
    assert "pin" not in body
    assert "argon2" not in resp.text


async def test_duplicate_email_returns_409(client):
    await create(client)
    resp = await client.post(BASE, json=payload())
    assert resp.status_code == 409
    assert "error" in resp.json()  # Module 2 ErrorResponse shape


@pytest.mark.parametrize(
    "overrides",
    [
        {"date_of_birth": "2015-01-01"},   # under 18
        {"pin": "123"},                    # too short
        {"pin": "12a4"},                   # non-digit
        {"name": "   "},                   # whitespace-only
        {"email": "not-an-email"},
        {"balance": 1000000},              # unknown field -> extra="forbid"
    ],
)
async def test_create_invalid_payload_returns_422(client, overrides):
    resp = await client.post(BASE, json=payload(**overrides))
    assert resp.status_code == 422
    assert "error" in resp.json()


# ---------- GET /accounts/{n} ----------

async def test_get_account(client):
    created = await create(client)
    resp = await client.get(f"{BASE}/{created['account_number']}")
    assert resp.status_code == 200
    assert resp.json()["account_number"] == created["account_number"]


async def test_get_missing_account_returns_404(client):
    resp = await client.get(f"{BASE}/0000000000")
    assert resp.status_code == 404
    assert "error" in resp.json()


async def test_get_malformed_account_number_returns_422(client):
    resp = await client.get(f"{BASE}/abc")
    assert resp.status_code == 422


# ---------- GET /accounts (list) ----------

async def test_list_without_admin_key_returns_403(client):
    resp = await client.get(BASE)
    assert resp.status_code == 403
    assert "error" in resp.json()


async def test_list_with_wrong_admin_key_returns_403(client):
    resp = await client.get(BASE, headers={"X-Admin-Key": "wrong-admin-key"})
    assert resp.status_code == 403
    assert "error" in resp.json()


async def test_list_with_admin_key_returns_200(client, admin_headers):
    resp = await client.get(BASE, headers=admin_headers)
    assert resp.status_code == 200


async def test_list_pagination_envelope(client, admin_headers):
    for i in range(3):
        await create(client, email=f"user{i}@example.com")

    resp = await client.get(BASE, params={"limit": 2, "offset": 0}, headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"items", "total", "limit", "offset"}
    assert len(body["items"]) == 2
    assert body["total"] == 3  # DB is rolled back per test, so exactly 3


async def test_list_filters_by_status(client, admin_headers):
    a = await create(client, email="a@example.com")
    await create(client, email="b@example.com")
    await client.delete(f"{BASE}/{a['account_number']}")  # balance 0 -> closes

    closed = (await client.get(BASE, params={"status": "closed"}, headers=admin_headers)).json()
    assert closed["total"] == 1
    assert closed["items"][0]["account_number"] == a["account_number"]


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"status": "nope"}])
async def test_list_bad_query_params_return_422(client, params, admin_headers):
    resp = await client.get(BASE, params=params, headers=admin_headers)
    assert resp.status_code == 422


# ---------- PATCH /accounts/{n} ----------

async def test_patch_updates_name(client):
    acc = await create(client)
    resp = await client.patch(f"{BASE}/{acc['account_number']}", json={"name": "New Name"})
    assert resp.status_code == 200
    assert resp.json()["customer"]["name"] == "New Name"


async def test_patch_to_existing_email_returns_409(client):
    await create(client, email="taken@example.com")
    other = await create(client, email="other@example.com")
    resp = await client.patch(f"{BASE}/{other['account_number']}", json={"email": "taken@example.com"})
    assert resp.status_code == 409


@pytest.mark.parametrize("body", [{}, {"balance": 5}, {"name": "X", "pin": "1111"}])
async def test_patch_empty_or_unknown_fields_return_422(client, body):
    acc = await create(client)
    resp = await client.patch(f"{BASE}/{acc['account_number']}", json=body)
    assert resp.status_code == 422


async def test_patch_missing_account_returns_404(client):
    resp = await client.patch(f"{BASE}/0000000000", json={"name": "X"})
    assert resp.status_code == 404


# ---------- DELETE /accounts/{n} ----------

async def test_delete_soft_closes_account(client):
    acc = await create(client)
    resp = await client.delete(f"{BASE}/{acc['account_number']}")
    assert resp.status_code == 204

    # still readable: soft delete keeps the row
    got = await client.get(f"{BASE}/{acc['account_number']}")
    assert got.status_code == 200
    assert got.json()["status"] == "closed"


async def test_delete_twice_returns_409(client):
    acc = await create(client)
    await client.delete(f"{BASE}/{acc['account_number']}")
    assert (await client.delete(f"{BASE}/{acc['account_number']}")).status_code == 409


async def test_delete_with_nonzero_balance_returns_409(client, db_session):
    acc = await create(client)
    # no deposit endpoint yet (Module 5), so set the balance directly
    await db_session.execute(
        update(Account)
        .where(Account.account_number == acc["account_number"])
        .values(balance=Decimal("50.00"))
    )
    resp = await client.delete(f"{BASE}/{acc['account_number']}")
    assert resp.status_code == 409

