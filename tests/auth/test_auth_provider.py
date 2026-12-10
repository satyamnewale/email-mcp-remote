import importlib

import pytest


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
):
    monkeypatch.delenv(variable, raising=False)

    import auth.oauth_provider as oauth_provider

    with pytest.raises(RuntimeError):
        oauth_provider.get_required_env(variable)


def test_get_required_env_strips_whitespace(
    monkeypatch,
):
    import auth.oauth_provider as oauth_provider

    monkeypatch.setenv(
        "TEST_SETTING",
        "   value   ",
    )

    assert (
        oauth_provider.get_required_env("TEST_SETTING")
        == "value"
    )


def test_get_required_env_rejects_whitespace_only_value(
    monkeypatch,
):
    import auth.oauth_provider as oauth_provider

    monkeypatch.setenv(
        "TEST_SETTING",
        "   ",
    )

    with pytest.raises(RuntimeError):
        oauth_provider.get_required_env("TEST_SETTING")


def test_google_scopes_are_read_only():
    from auth.oauth_provider import GOOGLE_SCOPES

    assert GOOGLE_SCOPES == [
        "openid",
        "email",
        "https://www.googleapis.com/auth/gmail.readonly",
    ]


def test_google_oauth_provider_configuration():
    from auth.oauth_provider import google_auth_provider

    assert google_auth_provider is not None
    