from dataclasses import dataclass, field
import os
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import URL


class DatabaseConfigurationError(ValueError):
    """Configuração ausente ou inválida para a conexão MySQL."""


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: int
    database: str
    user: str
    password: str = field(repr=False)

    @classmethod
    def from_env(cls, env_file: Path = Path(".env")) -> "DatabaseSettings":
        """Lê a configuração local, com precedência para variáveis do processo."""
        values = {**dotenv_values(env_file, interpolate=False), **os.environ}
        password = values.get("MYSQL_PASSWORD")
        if not password:
            raise DatabaseConfigurationError("Configure MYSQL_PASSWORD em .env ou no ambiente.")

        user = values.get("MYSQL_USER") or "ae_ai_app"
        if user.strip().lower() in {"", "root"}:
            raise DatabaseConfigurationError("Configure MYSQL_USER com um usuário da aplicação.")

        port_value = values.get("MYSQL_PORT") or "3306"
        try:
            port = int(port_value)
        except ValueError:
            raise DatabaseConfigurationError("MYSQL_PORT deve ser um inteiro de 1 a 65535.") from None
        if not 1 <= port <= 65535:
            raise DatabaseConfigurationError("MYSQL_PORT deve ser um inteiro de 1 a 65535.")

        return cls(
            host=values.get("MYSQL_HOST") or "127.0.0.1",
            port=port,
            database=values.get("MYSQL_DATABASE") or "ae_ai",
            user=user,
            password=password,
        )

    @property
    def url(self) -> URL:
        return URL.create(
            drivername="mysql+pymysql",
            username=self.user,
            password=self.password,
            host=self.host,
            port=self.port,
            database=self.database,
            query={"charset": "utf8mb4"},
        )
