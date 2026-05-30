"""Transações ACID da biblioteca usando a API de CALLBACK do PyMongo.

A API de Callback (session.with_transaction) é a abordagem RECOMENDADA pelo
MongoDB: ela inicia a transação, executa o callback, confirma (commit) ao final
ou cancela (abort/rollback) em caso de erro — e ainda trata automaticamente
erros transitórios (TransientTransactionError, UnknownTransactionCommitResult),
repetindo a operação quando necessário.
"""

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from pymongo import WriteConcern
from pymongo.read_concern import ReadConcern

from .db import get_db


def _to_object_id(value):
    """Aceita tanto str quanto ObjectId e devolve sempre um ObjectId."""
    return ObjectId(value) if isinstance(value, str) else value


def registrar_emprestimo(client, livro_id, usuario_nome, dias_prazo=14):
    """1º DESAFIO — Registra um empréstimo dentro de uma transação ACID.

    Passos (tudo ou nada):
      1. Verifica se há exemplares disponíveis; se não houver, lança erro
         (o que faz o with_transaction abortar => ROLLBACK);
      2. Decrementa exemplares_disponiveis em 1 na collection livros;
      3. Insere um documento em emprestimos com status "ativo";
      4. Confirma a transação (COMMIT) ao final; em caso de erro, ABORT.

    Retorna o documento de empréstimo criado.
    """
    db = get_db(client)
    _id = _to_object_id(livro_id)
    resultado = {}

    def callback(session):
        livros = db.livros
        emprestimos = db.emprestimos

        # (1) Verifica disponibilidade DENTRO da transação.
        livro = livros.find_one({"_id": _id}, session=session)
        if livro is None:
            raise ValueError(f"Livro {_id} não encontrado.")
        if livro["exemplares_disponiveis"] <= 0:
            # Lançar exceção faz o with_transaction abortar => ROLLBACK.
            raise ValueError(
                f'Sem exemplares disponíveis do livro "{livro["titulo"]}". '
                "Empréstimo não registrado."
            )

        # (2) Decremento atômico e CONDICIONAL (defesa extra contra concorrência:
        #     só decrementa se ainda houver exemplar disponível).
        dec = livros.update_one(
            {"_id": _id, "exemplares_disponiveis": {"$gt": 0}},
            {"$inc": {"exemplares_disponiveis": -1}},
            session=session,
        )
        if dec.modified_count != 1:
            raise ValueError("Não foi possível reservar o exemplar (concorrência).")

        # (3) Cria o empréstimo com status "ativo".
        data_emprestimo = datetime.now(timezone.utc)
        doc = {
            "livro_id": _id,
            "usuario_nome": usuario_nome,
            "data_emprestimo": data_emprestimo,
            "data_devolucao_prevista": data_emprestimo + timedelta(days=dias_prazo),
            "status": "ativo",
        }
        ins = emprestimos.insert_one(doc, session=session)
        doc["_id"] = ins.inserted_id
        resultado.clear()
        resultado.update(doc)
        # Ao retornar sem erro, o with_transaction faz COMMIT automaticamente.

    with client.start_session() as session:
        session.with_transaction(
            callback,
            read_concern=ReadConcern("snapshot"),
            write_concern=WriteConcern("majority"),
        )

    return resultado


def devolver_livro(client, emprestimo_id):
    """2º DESAFIO — Devolve um livro dentro de uma transação ACID.

    Passos (tudo ou nada):
      1. Busca o empréstimo e verifica se o status é "ativo"; se não for,
         aborta a operação (ROLLBACK);
      2. Atualiza o status para "devolvido" e registra data_devolucao_real;
      3. Incrementa exemplares_disponiveis em 1 na collection livros.

    Retorna o empréstimo atualizado.
    """
    db = get_db(client)
    _id = _to_object_id(emprestimo_id)
    resultado = {}

    def callback(session):
        livros = db.livros
        emprestimos = db.emprestimos

        # (1) Busca o empréstimo e valida o status.
        emprestimo = emprestimos.find_one({"_id": _id}, session=session)
        if emprestimo is None:
            raise ValueError(f"Empréstimo {_id} não encontrado.")
        if emprestimo["status"] != "ativo":
            raise ValueError(
                f'Empréstimo {_id} não está ativo '
                f'(status atual: "{emprestimo["status"]}"). Operação abortada.'
            )

        # (2) Marca como devolvido e registra a data de devolução real.
        #     A condição status="ativo" protege contra devolução dupla concorrente.
        data_devolucao_real = datetime.now(timezone.utc)
        upd = emprestimos.update_one(
            {"_id": _id, "status": "ativo"},
            {"$set": {"status": "devolvido", "data_devolucao_real": data_devolucao_real}},
            session=session,
        )
        if upd.modified_count != 1:
            raise ValueError("Não foi possível atualizar o empréstimo (concorrência).")

        # (3) Devolve o exemplar ao acervo.
        livros.update_one(
            {"_id": emprestimo["livro_id"]},
            {"$inc": {"exemplares_disponiveis": 1}},
            session=session,
        )

        emprestimo["status"] = "devolvido"
        emprestimo["data_devolucao_real"] = data_devolucao_real
        resultado.clear()
        resultado.update(emprestimo)

    with client.start_session() as session:
        session.with_transaction(
            callback,
            read_concern=ReadConcern("snapshot"),
            write_concern=WriteConcern("majority"),
        )

    return resultado


# Aliases em camelCase, exatamente como os nomes pedidos no enunciado
# (registrarEmprestimo / devolverLivro).
registrarEmprestimo = registrar_emprestimo
devolverLivro = devolver_livro
