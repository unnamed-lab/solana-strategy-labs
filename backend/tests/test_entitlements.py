import time
from contextlib import closing

from fastapi.testclient import TestClient

from helpers import keypair
from strategy_lab.config import Settings
from strategy_lab.store import connect
from test_auth import sign_in


def test_entitlement_follows_verified_identity_and_revocation(
    api_client: TestClient, settings: Settings
) -> None:
    # given a registered wallet with no privileged grant
    private, address = keypair()
    assert sign_in(api_client, private, address).status_code == 200
    path = "/api/auth/access"
    assert api_client.get(path).json()["tier"] == "free"
    # when an operator grants access, then revokes it
    with closing(connect(settings.db_file)) as db:
        db.execute("INSERT INTO judge_grants VALUES (?, ?)", (address, int(time.time()) + 120))
        assert api_client.get(path).json()["daily"] == 12
        db.execute("DELETE FROM judge_grants WHERE address=?", (address,))
    # then the next request reflects current policy
    assert api_client.get(path).json()["daily"] == 3
    api_client.delete("/api/auth/session")
    assert api_client.get(path).json()["tier"] == "guest"
