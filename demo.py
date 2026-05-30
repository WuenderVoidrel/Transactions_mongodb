"""Demonstração das transações ACID da biblioteca.

Pré-requisito: um MongoDB rodando como REPLICA SET (veja o README.md).
Conexão definida por MONGODB_URI (padrão: mongodb://localhost:27017/?replicaSet=rs1).

Execute na raiz do projeto:
    python demo.py
"""

from biblioteca.db import get_client, get_db, DEFAULT_URI
from biblioteca.seed import seed
from biblioteca.emprestimos import registrar_emprestimo, devolver_livro


def mostrar_livros(client, titulo):
    print(f"\n== {titulo} ==")
    livros = get_db(client).livros.find().sort("titulo", 1)
    for l in livros:
        print(
            f"  - {l['titulo']:<22} disponiveis={l['exemplares_disponiveis']} "
            f"/ total={l['exemplares_total']}"
        )


def main():
    print(f"Conectando em: {DEFAULT_URI}")
    client = get_client()
    try:
        # Falha rápido e com mensagem clara se o servidor não for replica set.
        client.admin.command("ping")

        ids = seed(client)
        id_dom_casmurro = ids[0]  # Dom Casmurro (3 disponíveis)
        id_1984 = ids[2]          # 1984 (0 disponíveis)

        mostrar_livros(client, "Estado inicial")

        # -----------------------------------------------------------------
        # CENÁRIO 1 — Empréstimo com sucesso (COMMIT)
        # -----------------------------------------------------------------
        print('\n[1] registrar_emprestimo(Dom Casmurro, "Maria Silva") -> espera COMMIT')
        emp = registrar_emprestimo(client, id_dom_casmurro, "Maria Silva")
        print(f"    -> empréstimo criado: {emp['_id']} | status: {emp['status']}")
        mostrar_livros(client, "Após empréstimo (Dom Casmurro: 3 -> 2)")

        # -----------------------------------------------------------------
        # CENÁRIO 2 — Devolução com sucesso (COMMIT)
        # -----------------------------------------------------------------
        print("\n[2] devolver_livro(empréstimo da Maria) -> espera COMMIT")
        dev = devolver_livro(client, emp["_id"])
        print(
            f"    -> status: {dev['status']} | "
            f"data_devolucao_real: {dev['data_devolucao_real'].isoformat()}"
        )
        mostrar_livros(client, "Após devolução (Dom Casmurro: 2 -> 3)")

        # -----------------------------------------------------------------
        # CENÁRIO 3 — Empréstimo sem exemplar disponível (ROLLBACK)
        # -----------------------------------------------------------------
        print('\n[3] registrar_emprestimo(1984, "João Souza") -> espera ERRO + ROLLBACK')
        try:
            registrar_emprestimo(client, id_1984, "João Souza")
            print("    -> NÃO deveria chegar aqui!")
        except Exception as err:
            print(f"    -> erro capturado (esperado): {err}")
        total = get_db(client).emprestimos.count_documents({})
        print(f"    -> nº de empréstimos no banco: {total} (nenhum criado para o 1984)")
        mostrar_livros(client, "Após tentativa falha (1984 continua com 0 — nada mudou)")

        # -----------------------------------------------------------------
        # CENÁRIO 4 — Devolver um empréstimo já devolvido (ROLLBACK)
        # -----------------------------------------------------------------
        print("\n[4] devolver_livro(empréstimo já devolvido) -> espera ERRO + ROLLBACK")
        try:
            devolver_livro(client, emp["_id"])
            print("    -> NÃO deveria chegar aqui!")
        except Exception as err:
            print(f"    -> erro capturado (esperado): {err}")

        print("\nDemonstração concluída com sucesso. ✅")
    finally:
        client.close()


if __name__ == "__main__":
    main()
