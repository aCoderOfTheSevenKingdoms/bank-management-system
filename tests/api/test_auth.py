from datetime import timedelta

import pytest

from app.core.config import settings
from app.core.security import create_access_token, decode_access_token

ACCOUNTS = "/api/v1/accounts"
AUTH = "/api/v1/auth"
LOGIN = f"{AUTH}/login"
PIN_RESET = AUTH


def account_payload(**overrides):
    base = {
        "name": "Omm",
        "email": "omm@example.com",
        "date_of_birth": "2000-01-01",
        "pin": "1234",
    }
    return {**base, **overrides}


async def create_account(client, **overrides) -> dict:
    resp = await client.post(ACCOUNTS, json=account_payload(**overrides))
    assert resp.status_code == 201, resp.text
    return resp.json()


async def login(client, account_number: str, pin: str = "1234"):
    return await client.post(
        LOGIN,
        json={"account_number": account_number, "pin": pin},
    )


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def login_token(client, account_number: str, pin: str = "1234") -> str:
    resp = await login(client, account_number, pin)
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


# ---------- POST /auth/login ----------


async def test_login_success_returns_bearer_token(client):
    account = await create_account(client)
    account_number = account["account_number"]

    resp = await login(client, account_number, "1234")
    assert resp.status_code == 200

    body = resp.json()
    assert set(body) == {"access_token", "token_type", "expires_in"}
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_expire_minutes * 60
    assert decode_access_token(body["access_token"]) == account_number

    # The issued token works on an owner-protected route.
    got = await client.get(
        f"{ACCOUNTS}/{account_number}",
        headers=bearer(body["access_token"]),
    )
    assert got.status_code == 200
    assert got.json()["account_number"] == account_number


async def test_login_wrong_pin_and_unknown_account_are_identical(client):
    account = await create_account(client)
    account_number = account["account_number"]

    wrong_pin = await login(client, account_number, "9999")
    unknown_account = await login(client, "0000000000", "1234")

    assert wrong_pin.status_code == 401
    assert unknown_account.status_code == 401

    for resp in (wrong_pin, unknown_account):
        assert resp.headers.get("www-authenticate") == "Bearer"
        error = resp.json()["error"]
        assert error["code"] == "auth_error"
        assert error["details"] is None

    assert (
        wrong_pin.json()["error"]["message"]
        == unknown_account.json()["error"]["message"]
    )


async def test_closed_account_cannot_login(client):
    account = await create_account(client)
    account_number = account["account_number"]
    token = await login_token(client, account_number)

    closed = await client.delete(
        f"{ACCOUNTS}/{account_number}",
        headers=bearer(token),
    )
    assert closed.status_code == 204

    resp = await login(client, account_number)
    assert resp.status_code == 401
    assert resp.headers.get("www-authenticate") == "Bearer"


@pytest.mark.parametrize(
    "body",
    [
        {"account_number": "abc", "pin": "1234"},
        {"account_number": "0123456789", "pin": "123"},
        {"account_number": "0123456789", "pin": "1234", "extra": "field"},
    ],
)
async def test_login_invalid_payload_returns_422(client, body):
    resp = await client.post(LOGIN, json=body)
    assert resp.status_code == 422
    assert "error" in resp.json()


# ---------- PUT /auth/{n}/pin ----------


async def test_pin_reset_then_old_pin_fails_and_new_pin_works(client):
    account = await create_account(client)
    account_number = account["account_number"]
    token = await login_token(client, account_number)

    resp = await client.put(
        f"{PIN_RESET}/{account_number}/pin",
        json={"old_pin": "1234", "new_pin": "5678"},
        headers=bearer(token),
    )
    assert resp.status_code == 204

    assert (await login(client, account_number, "1234")).status_code == 401
    assert (await login(client, account_number, "5678")).status_code == 200


async def test_pin_reset_without_token_returns_401(client):
    account = await create_account(client)
    account_number = account["account_number"]

    resp = await client.put(
        f"{PIN_RESET}/{account_number}/pin",
        json={"old_pin": "1234", "new_pin": "5678"},
    )
    assert resp.status_code == 401
    assert resp.headers.get("www-authenticate") == "Bearer"

    # Failed reset must not change the PIN.
    assert (await login(client, account_number)).status_code == 200


async def test_pin_reset_other_users_token_returns_403(client):
    owner = await create_account(client, email="owner@example.com")
    other = await create_account(client, email="other@example.com")
    owner_number = owner["account_number"]
    other_token = await login_token(client, other["account_number"])

    resp = await client.put(
        f"{PIN_RESET}/{owner_number}/pin",
        json={"old_pin": "1234", "new_pin": "5678"},
        headers=bearer(other_token),
    )
    assert resp.status_code == 403
    assert "error" in resp.json()

    # Failed reset must not change the owner's PIN.
    assert (await login(client, owner_number)).status_code == 200


async def test_pin_reset_wrong_old_pin_returns_401(client):
    account = await create_account(client)
    account_number = account["account_number"]
    token = await login_token(client, account_number)

    resp = await client.put(
        f"{PIN_RESET}/{account_number}/pin",
        json={"old_pin": "9999", "new_pin": "5678"},
        headers=bearer(token),
    )
    assert resp.status_code == 401
    assert resp.headers.get("www-authenticate") == "Bearer"

    assert (await login(client, account_number)).status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"old_pin": "1234", "new_pin": "1234"},  # same PIN
        {"old_pin": "1234", "new_pin": "123"},   # invalid new PIN
    ],
)
async def test_pin_reset_invalid_new_pin_returns_422(client, body):
    account = await create_account(client)
    account_number = account["account_number"]
    token = await login_token(client, account_number)

    resp = await client.put(
        f"{PIN_RESET}/{account_number}/pin",
        json=body,
        headers=bearer(token),
    )
    assert resp.status_code == 422
    assert "error" in resp.json()

    assert (await login(client, account_number)).status_code == 200


# ---------- Retrofit: account routes require owner token ----------


async def test_account_routes_without_token_return_401(client):
    account = await create_account(client)
    account_number = account["account_number"]

    requests = [
        ("GET", f"{ACCOUNTS}/{account_number}", {}),
        ("PATCH", f"{ACCOUNTS}/{account_number}", {"json": {"name": "X"}}),
        ("DELETE", f"{ACCOUNTS}/{account_number}", {}),
    ]

    for method, url, kwargs in requests:
        resp = await client.request(method, url, **kwargs)
        assert resp.status_code == 401, f"{method} {url}: {resp.text}"
        assert resp.headers.get("www-authenticate") == "Bearer"
        assert "error" in resp.json()

    assert (await login(client, account_number)).status_code == 200


@pytest.mark.parametrize(
    "method, kwargs",
    [
        ("GET", {}),
        ("PATCH", {"json": {"name": "Hacked"}}),
        ("DELETE", {}),
    ],
)
async def test_other_users_token_returns_403(client, method, kwargs):
    owner = await create_account(client, email="owner@example.com")
    other = await create_account(client, email="other@example.com")
    owner_number = owner["account_number"]
    other_token = await login_token(client, other["account_number"])

    resp = await client.request(
        method,
        f"{ACCOUNTS}/{owner_number}",
        headers=bearer(other_token),
        **kwargs,
    )
    assert resp.status_code == 403
    assert "error" in resp.json()

    # The owner's account must remain readable and unchanged.
    owner_token = await login_token(client, owner_number)
    got = await client.get(
        f"{ACCOUNTS}/{owner_number}",
        headers=bearer(owner_token),
    )
    assert got.status_code == 200
    assert got.json()["status"] == "active"
    assert got.json()["customer"]["name"] == "Omm"


async def test_owner_token_can_get_update_and_close_own_account(client):
    account = await create_account(client)
    account_number = account["account_number"]
    token = await login_token(client, account_number)
    headers = bearer(token)

    got = await client.get(f"{ACCOUNTS}/{account_number}", headers=headers)
    assert got.status_code == 200

    patched = await client.patch(
        f"{ACCOUNTS}/{account_number}",
        json={"name": "New Name"},
        headers=headers,
    )
    assert patched.status_code == 200
    assert patched.json()["customer"]["name"] == "New Name"

    deleted = await client.delete(
        f"{ACCOUNTS}/{account_number}",
        headers=headers,
    )
    assert deleted.status_code == 204


async def test_expired_or_malformed_token_returns_401(client):
    account = await create_account(client)
    account_number = account["account_number"]
    expired = create_access_token(
        account_number,
        expires_delta=timedelta(seconds=-1),
    )

    for token in (expired, "not-a-token"):
        resp = await client.get(
            f"{ACCOUNTS}/{account_number}",
            headers=bearer(token),
        )
        assert resp.status_code == 401
        assert resp.headers.get("www-authenticate") == "Bearer"
        assert "error" in resp.json()
