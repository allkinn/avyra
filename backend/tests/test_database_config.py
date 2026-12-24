from backend.app.core.config import DEFAULT_DATABASE_URL, resolve_database_url


def test_database_url_uses_default_when_environment_value_is_empty():
    assert resolve_database_url("", DEFAULT_DATABASE_URL) == DEFAULT_DATABASE_URL


def test_database_url_uses_default_when_environment_value_is_whitespace():
    assert resolve_database_url("   ", DEFAULT_DATABASE_URL) == DEFAULT_DATABASE_URL


def test_database_url_uses_explicit_configuration():
    configured = "postgresql+psycopg://avyra:secret@localhost:5432/avyra"
    assert resolve_database_url(configured, DEFAULT_DATABASE_URL) == configured


def test_database_url_treats_unset_value_as_default():
    assert resolve_database_url(None, DEFAULT_DATABASE_URL) == DEFAULT_DATABASE_URL
