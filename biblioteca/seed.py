"""Popula as collections 'livros' e 'emprestimos' com dados de exemplo.

Estrutura dos documentos (conforme o enunciado da atividade):
    livros:      titulo, autor, isbn, exemplares_total, exemplares_disponiveis
    emprestimos: livro_id, usuario_nome, data_emprestimo,
                 data_devolucao_prevista, status
"""

from .db import get_db


def seed(client):
    """Recria as collections com dados de exemplo e retorna os _id dos livros."""
    db = get_db(client)

    # Recomeça do zero a cada execução, para a demonstração ser determinística.
    db.livros.delete_many({})
    db.emprestimos.delete_many({})

    livros = [
        {
            "titulo": "Dom Casmurro",
            "autor": "Machado de Assis",
            "isbn": "978-8535910663",
            "exemplares_total": 3,
            "exemplares_disponiveis": 3,
        },
        {
            "titulo": "O Senhor dos Anéis",
            "autor": "J.R.R. Tolkien",
            "isbn": "978-8533613379",
            "exemplares_total": 2,
            "exemplares_disponiveis": 1,
        },
        {
            # Livro propositalmente sem exemplares, para demonstrar o ROLLBACK.
            "titulo": "1984",
            "autor": "George Orwell",
            "isbn": "978-8535914849",
            "exemplares_total": 1,
            "exemplares_disponiveis": 0,
        },
    ]

    result = db.livros.insert_many(livros)
    return result.inserted_ids
