import os

from dotenv import load_dotenv

load_dotenv()


def get_api_keys() -> dict[str, str]:
    """Parse API_KEYS="alice:key1,bob:key2" into {username: key}."""
    keys = {}
    for pair in os.getenv("API_KEYS", "").split(","):
        name, _, key = pair.strip().partition(":")
        if name and key:
            keys[name] = key
    return keys


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", "sqlite:///./app.db")