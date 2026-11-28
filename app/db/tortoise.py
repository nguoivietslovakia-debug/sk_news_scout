"""Tortoise ORM configuration."""

from app.config.settings import settings


def _database_credentials() -> dict[str, object]:
    """Build asyncpg credentials from environment settings."""
    credentials = {
        "host": settings.database_host,
        "port": settings.database_port,
        "user": settings.database_user,
        "password": settings.database_password,
        "database": settings.database_name,
        "minsize": 1,
        "maxsize": 5,
        "command_timeout": 60,
    }
    if settings.use_database_ssl:
        credentials["ssl"] = "require"
    if settings.database_statement_cache_size is not None:
        credentials["statement_cache_size"] = settings.database_statement_cache_size
    return credentials


TORTOISE_ORM = {
    "connections": {
        "default": {
            "engine": "tortoise.backends.asyncpg",
            "credentials": _database_credentials(),
        }
    },
    "apps": {
        "models": {
            "models": ["app.models", "aerich.models"],
            "default_connection": "default",
        }
    },
    "use_tz": True,
    "timezone": "UTC",
}
