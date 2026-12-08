"""Galaxy's Sentry client setup."""

import logging
import sys
import types
from types import SimpleNamespace

import pytest

sentry_sdk = pytest.importorskip("sentry_sdk")

from galaxy.app import SentryClientMixin  # noqa: E402


class _WebApp(SentryClientMixin):
    is_webapp = True

    def __init__(self):
        self.config = SimpleNamespace(
            sentry_dsn="https://key@sentry.example.org/1",
            sentry_event_level="ERROR",
            sentry_traces_sample_rate=0.0,
            sentry_ca_certs=None,
            version_major="26.2",
            version_minor="0",
        )


class _ModuleFailingToImport(types.ModuleType):
    def __getattr__(self, name):
        # What importlib_metadata 9 raises (MetadataNotFound is a FileNotFoundError) when Sentry's scan of the
        # installed packages meets one without metadata, such as pkg-resources-backport's vendored packages.
        raise FileNotFoundError("No package metadata was found.")


@pytest.fixture
def sentry_init_calls(monkeypatch):
    calls = []
    monkeypatch.setattr(sentry_sdk, "init", lambda *args, **kwargs: calls.append(kwargs))
    return calls


def test_web_app_configures_sentry_without_the_mcp_integration_when_it_fails_to_import(
    monkeypatch, sentry_init_calls, caplog
):
    name = "sentry_sdk.integrations.mcp"
    monkeypatch.setitem(sys.modules, name, _ModuleFailingToImport(name))

    with caplog.at_level(logging.WARNING, logger="galaxy.app"):
        _WebApp().configure_sentry_client()

    (init,) = sentry_init_calls
    enabled = [type(integration).__name__ for integration in init["integrations"]]
    assert "MCPIntegration" not in enabled
    assert "PydanticAIIntegration" in enabled
    assert "Sentry MCP integration not enabled: No package metadata was found." in caplog.text
