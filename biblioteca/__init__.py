"""Pacote do sistema de biblioteca com transações ACID no MongoDB."""

from .db import get_client, get_db, DB_NAME, DEFAULT_URI
from .seed import seed
from .emprestimos import (
    registrar_emprestimo,
    devolver_livro,
    registrarEmprestimo,
    devolverLivro,
)

__all__ = [
    "get_client",
    "get_db",
    "DB_NAME",
    "DEFAULT_URI",
    "seed",
    "registrar_emprestimo",
    "devolver_livro",
    "registrarEmprestimo",
    "devolverLivro",
]
