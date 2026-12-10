
import pytest

import auth.oauth_provider as oauth_provider


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "   ",
    ],
)
@pytest.mark.parametrize(
    "variable",
    [
        "GOOGLE_CLIENT_ID",
        "GOOGLE_CLIENT_SECRET",
        "MCP_BASE_URL",
        "FASTMCP_JWT_SIGNING_KEY",
    ],
)
def test_get_required_env_rejects_missing_or_empty_values(
    monkeypatch,
    variable,
    value,
):
    original_getenv = oauth_provider.os.getenv

    def fake_getenv(name, default=None):
        if name == variable:
            return value

        return original_getenv(name, default)

    monkeypatch.setattr(
        oauth_provider.os,
        "getenv",
        fake_getenv,
    )

    with pytest.raises(RuntimeError):
        oauth_provider.get_required_env(variable)


def test_get_required_env_strips_whitespace(monkeypatch):
    monkeypatch.setenv("TEST_SETTING", "   value   ")

    assert oauth_provider.get_required_env("TEST_SETTING") == "value"


def test_get_required_env_rejects_whitespace_only_value(monkeypatch):
    monkeypatch.setenv("TEST_SETTING", "   ")

    with pytest.raises(RuntimeError):
        oauth_provider.get_required_env("TEST_SETTING")


def test_google_scopes_are_read_only():
    assert oauth_provider.GOOGLE_SCOPES == [
        "openid",
        "email",
        "https://www.googleapis.com/auth/gmail.readonly",
    ]


def test_google_oauth_provider_configuration():
    assert oauth_provider.google_auth_provider is not None
