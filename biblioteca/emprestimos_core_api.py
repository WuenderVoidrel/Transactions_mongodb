"""Mesma lógica de transações, porém usando a API PRINCIPAL (Core API).

Diferença em relação à API de Callback (emprestimos.py):
  - Aqui o desenvolvedor chama explicitamente start_transaction(),
    commit_transaction() e abort_transaction();
  - NÃO há tratamento automático de erros transitórios — se quiséssemos
    repetição automática, teríamos que implementá-la manualmente.

Os slides do curso comparam exatamente essas duas abordagens; este módulo
existe para demonstrar que a atividade foi compreendida nas duas formas.
"""

from datetime import datetime, timedelta, timezone

from bson import ObjectId
from pymongo import WriteConcern
from pymongo.read_concern import ReadConcern

from .db import get_db


def _to_object_id(value):
    return ObjectId(value) if isinstance(value, str) else value


def registrar_emprestimo_core(client, livro_id, usuario_nome, dias_prazo=14):
    """1º DESAFIO usando a API Principal (commit/abort explícitos)."""
    db = get_db(client)
    _id = _to_object_id(livro_id)

    with client.start_session() as session:
        session.start_transaction(
            read_concern=ReadConcern("snapshot"),
            write_concern=WriteConcern("majority"),
        )
        try:
            livro = db.livros.find_one({"_id": _id}, session=session)
            if livro is None:
                raise ValueError(f"Livro {_id} não encontrado.")
            if livro["exemplares_disponiveis"] <= 0:
                raise ValueError(
                    f'Sem exemplares disponíveis do livro "{livro["titulo"]}".'
                )

            dec = db.livros.update_one(
                {"_id": _id, "exemplares_disponiveis": {"$gt": 0}},
                {"$inc": {"exemplares_disponiveis": -1}},
                session=session,
            )
            if dec.modified_count != 1:
                raise ValueError("Não foi possível reservar o exemplar (concorrência).")

            data_emprestimo = datetime.now(timezone.utc)
            doc = {
                "livro_id": _id,
                "usuario_nome": usuario_nome,
                "data_emprestimo": data_emprestimo,
                "data_devolucao_prevista": data_emprestimo + timedelta(days=dias_prazo),
                "status": "ativo",
            }
            ins = db.emprestimos.insert_one(doc, session=session)
            doc["_id"] = ins.inserted_id

            session.commit_transaction()  # COMMIT explícito
            return doc
        except Exception:
            session.abort_transaction()  # ROLLBACK explícito
            raise


def devolver_livro_core(client, emprestimo_id):
    """2º DESAFIO usando a API Principal (commit/abort explícitos)."""
    db = get_db(client)
    _id = _to_object_id(emprestimo_id)

    with client.start_session() as session:
        session.start_transaction(
            read_concern=ReadConcern("snapshot"),
            write_concern=WriteConcern("majority"),
        )
        try:
            emprestimo = db.emprestimos.find_one({"_id": _id}, session=session)
            if emprestimo is None:
                raise ValueError(f"Empréstimo {_id} não encontrado.")
            if emprestimo["status"] != "ativo":
                raise ValueError(
                    f'Empréstimo {_id} não está ativo '
                    f'(status atual: "{emprestimo["status"]}").'
                )

            data_devolucao_real = datetime.now(timezone.utc)
            upd = db.emprestimos.update_one(
                {"_id": _id, "status": "ativo"},
                {"$set": {"status": "devolvido", "data_devolucao_real": data_devolucao_real}},
                session=session,
            )
            if upd.modified_count != 1:
                raise ValueError("Não foi possível atualizar o empréstimo (concorrência).")

            db.livros.update_one(
                {"_id": emprestimo["livro_id"]},
                {"$inc": {"exemplares_disponiveis": 1}},
                session=session,
            )

            session.commit_transaction()  # COMMIT explícito
            emprestimo["status"] = "devolvido"
            emprestimo["data_devolucao_real"] = data_devolucao_real
            return emprestimo
        except Exception:
            session.abort_transaction()  # ROLLBACK explícito
            raise
