from collections.abc import Iterator
from functools import cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from .config import DatabaseSettings


def create_database_engine(settings: DatabaseSettings | None = None) -> Engine:
    """Configura o acesso ao MySQL. A conexão é aberta sob demanda."""
    settings = settings or DatabaseSettings.from_env()
    return create_engine(
        settings.url,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 3},
    )


@cache
def get_engine() -> Engine:
    """Reutiliza o pool de conexões durante a execução da API."""
    return create_database_engine()


def get_session() -> Iterator[Session]:
    """Fornece uma sessão por requisição e fecha a sessão ao final."""
    with Session(get_engine()) as session:
        yield session
