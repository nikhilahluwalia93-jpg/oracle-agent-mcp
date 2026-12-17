import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_csv_upper(value: str | None) -> frozenset[str]:
    if not value:
        return frozenset()
    return frozenset(item.strip().upper() for item in value.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    oracle_user: str
    oracle_password: str
    oracle_dsn: str
    oracle_client_lib_dir: str | None
    max_rows: int
    pool_min: int
    pool_max: int
    allow_mock_db_insert: bool
    mock_allowed_schemas: frozenset[str]
    mcp_transport: str
    mcp_host: str
    mcp_port: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            oracle_user=os.getenv("ORACLE_USER", ""),
            oracle_password=os.getenv("ORACLE_PASSWORD", ""),
            oracle_dsn=os.getenv("ORACLE_DSN", ""),
            oracle_client_lib_dir=os.getenv("ORACLE_CLIENT_LIB_DIR") or None,
            max_rows=int(os.getenv("MAX_ROWS", "200")),
            pool_min=int(os.getenv("ORACLE_POOL_MIN", "1")),
            pool_max=int(os.getenv("ORACLE_POOL_MAX", "5")),
            allow_mock_db_insert=_parse_bool(os.getenv("ALLOW_MOCK_DB_INSERT"), False),
            mock_allowed_schemas=_parse_csv_upper(os.getenv("MOCK_ALLOWED_SCHEMAS")),
            mcp_transport=os.getenv("MCP_TRANSPORT", "stdio").strip().lower(),
            mcp_host=os.getenv("MCP_HOST", "127.0.0.1"),
            mcp_port=int(os.getenv("MCP_PORT", "8000")),
        )
