"""Контракт запроса в Plane: URL, X-Api-Key, external_id, обработка 409/500."""

import httpx
import pytest

from app import adapters
from app.config import Settings


def _settings() -> Settings:
    return Settings(
        plane_base_url="https://plane.example",
        plane_workspace_slug="backspace-ks",
        plane_project_id="proj-1",
        plane_api_key="secret",
    )


class _Resp:
    def __init__(self, code):
        self.status_code = code

    def raise_for_status(self):
        raise httpx.HTTPStatusError("bad", request=None, response=None)


def test_plane_request_shape_and_409(monkeypatch):
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append({"url": url, "json": json, "headers": headers})
        return _Resp(409)

    monkeypatch.setattr(adapters.httpx, "post", fake_post)
    payload = {"application_id": "abc", "full_name": "Иван", "email": "i@example.com",
               "course": 1, "direction": "web", "motivation": "х" * 60}
    adapters.create_plane_issue(payload, "application-abc", _settings())

    call = calls[0]
    assert call["url"] == (
        "https://plane.example/api/v1/workspaces/backspace-ks/projects/proj-1/issues/"
    )
    assert call["headers"]["X-Api-Key"] == "secret"
    assert call["json"]["external_id"] == "application-abc"
    assert call["json"]["name"].startswith("Заявка")


def test_plane_500_raises(monkeypatch):
    monkeypatch.setattr(adapters.httpx, "post", lambda *a, **k: _Resp(500))
    with pytest.raises(adapters.AdapterError):
        adapters.create_plane_issue({"full_name": "x"}, "application-x", _settings())
