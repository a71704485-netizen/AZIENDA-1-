import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import server


def request(method, path):
    return SimpleNamespace(method=method, url=SimpleNamespace(path=path))


def test_google_sheets_write_exemption_remains_company_and_owner_scoped(monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "primary-owner@example.com")
    owner = {
        "id": "company-owner",
        "role": "user",
        "_active_role": "owner",
        "_active_company_id": "superiqfoam",
        "company_roles": {"superiqfoam": "owner"},
        "is_worker": False,
    }

    server.enforce_superiqfoam_read_only(
        request("PUT", "/api/settings/google-sheets/connection"), owner,
    )
    asyncio.run(server.require_supervisor_for_company_write(
        request("PUT", "/api/settings/google-sheets/connection"), owner,
    ))
    server._google_sheets_require_access(owner)

    with pytest.raises(HTTPException) as error:
        server.enforce_superiqfoam_read_only(request("POST", "/api/customers"), owner)
    assert error.value.status_code == 403

    with pytest.raises(HTTPException) as error:
        server._google_sheets_require_access({
            **owner, "_active_company_id": "iqfoam-manufactoring",
        })
    assert error.value.status_code == 404

    with pytest.raises(HTTPException) as error:
        server._google_sheets_require_access({
            **owner, "_active_role": "user",
        })
    assert error.value.status_code == 403
