
import pytest

from cryptography.fernet import Fernet

from storage.oauth_storage import (
    PgBouncerCompatiblePostgreSQLStore,
    create_oauth_storage,
)


def test_create_oauth_storage_returns_store_and_encrypted_wrapper(
    monkeypatch,
    mocker,
    valid_fernet_key,
):
    mock_store_class = mocker.patch(
        "storage.oauth_storage.PgBouncerCompatiblePostgreSQLStore"
    )

    mock_wrapper_class = mocker.patch(
        "storage.oauth_storage.FernetEncryptionWrapper"
    )

    monkeypatch.setenv(
        "SUPABASE_DB_URL",
        "postgresql://test:test@localhost:5432/test",
    )

    monkeypatch.setenv(
        "OAUTH_ENCRYPTION_KEY",
        valid_fernet_key,
    )

    store, encrypted_storage = create_oauth_storage()

    mock_store_class.assert_called_once_with(
        url="postgresql://test:test@localhost:5432/test",
        table_name="fastmcp_oauth_kv",
        default_collection="fastmcp_oauth",
        auto_create=True,
    )

    mock_wrapper_class.assert_called_once()

    assert store is mock_store_class.return_value
    assert encrypted_storage is mock_wrapper_class.return_value


@pytest.mark.parametrize(
    "missing_variable",
    [
        "SUPABASE_DB_URL",
        "OAUTH_ENCRYPTION_KEY",
    ],
)
def test_create_oauth_storage_rejects_missing_environment_variables(
    monkeypatch,
    missing_variable,
    valid_fernet_key,
):
    monkeypatch.setenv(
        "SUPABASE_DB_URL",
        "postgresql://test:test@localhost:5432/test",
    )

    monkeypatch.setenv(
        "OAUTH_ENCRYPTION_KEY",
        valid_fernet_key,
    )

    monkeypatch.delenv(
        missing_variable,
        raising=False,
    )

    with pytest.raises(RuntimeError):
        create_oauth_storage()


@pytest.mark.parametrize(
    "variable",
    [
        "SUPABASE_DB_URL",
        "OAUTH_ENCRYPTION_KEY",
    ],
)
def test_create_oauth_storage_rejects_empty_environment_variables(
    monkeypatch,
    variable,
    valid_fernet_key,
):
    monkeypatch.setenv(
        "SUPABASE_DB_URL",
        "postgresql://test:test@localhost:5432/test",
    )

    monkeypatch.setenv(
        "OAUTH_ENCRYPTION_KEY",
        valid_fernet_key,
    )

    monkeypatch.setenv(variable, "   ")

    with pytest.raises(RuntimeError):
        create_oauth_storage()


def test_create_oauth_storage_rejects_invalid_fernet_key(
    monkeypatch,
):
    monkeypatch.setenv(
        "SUPABASE_DB_URL",
        "postgresql://test:test@localhost:5432/test",
    )

    monkeypatch.setenv(
        "OAUTH_ENCRYPTION_KEY",
        "invalid-encryption-key",
    )

    with pytest.raises(RuntimeError, match="valid Fernet key"):
        create_oauth_storage()


def test_create_oauth_storage_uses_fernet_encryption(
    monkeypatch,
    mocker,
    valid_fernet_key,
):
    wrapper_class = mocker.patch(
        "storage.oauth_storage.FernetEncryptionWrapper"
    )

    mocker.patch(
        "storage.oauth_storage.PgBouncerCompatiblePostgreSQLStore"
    )

    monkeypatch.setenv(
        "SUPABASE_DB_URL",
        "postgresql://test:test@localhost:5432/test",
    )

    monkeypatch.setenv(
        "OAUTH_ENCRYPTION_KEY",
        valid_fernet_key,
    )

    create_oauth_storage()

    kwargs = wrapper_class.call_args.kwargs

    assert "fernet" in kwargs
    assert isinstance(kwargs["fernet"], Fernet)


@pytest.mark.asyncio
async def test_pool_configuration_disables_statement_cache(mocker):
    store = PgBouncerCompatiblePostgreSQLStore.__new__(
        PgBouncerCompatiblePostgreSQLStore
    )

    store._url = "postgresql://test:test@localhost:5432/test"

    create_pool = mocker.patch(
        "storage.oauth_storage.asyncpg.create_pool",
        new_callable=mocker.AsyncMock,
    )

    await store._create_pool()

    create_pool.assert_awaited_once_with(
        store._url,
        min_size=1,
        max_size=2,
        statement_cache_size=0,
    )
