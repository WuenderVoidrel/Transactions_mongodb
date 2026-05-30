# Biblioteca — Transações ACID no MongoDB (Python / PyMongo)

Atividade: realizar um **empréstimo de livro de forma segura** usando o conceito
de **Transações ACID** no MongoDB, sobre o sistema de biblioteca com as
collections `livros` e `emprestimos`.

Uma transação é atômica (**tudo ou nada**): ou todas as operações são
confirmadas juntas (**COMMIT**), ou nenhuma é aplicada (**ROLLBACK**).

> Implementação em **Python com PyMongo**, seguindo o material do curso, que
> compara a **API de Callback** (recomendada) com a **API Principal (Core API)**.

## Estrutura dos documentos

```text
livros:      { titulo, autor, isbn, exemplares_total, exemplares_disponiveis }
emprestimos: { livro_id, usuario_nome, data_emprestimo,
               data_devolucao_prevista, status }      # status: "ativo" | "devolvido"
               # ao devolver, acrescenta o campo: data_devolucao_real
```

## Os dois desafios

### 1º — `registrar_emprestimo(client, livro_id, usuario_nome)`
Dentro de uma transação:
1. Verifica se há exemplares disponíveis; **se não houver, lança erro e faz ROLLBACK**;
2. Decrementa `exemplares_disponiveis` em 1 na collection `livros`;
3. Insere um documento em `emprestimos` com `status: "ativo"`;
4. **COMMIT** ao final; em caso de erro, **ABORT/ROLLBACK**.

### 2º — `devolver_livro(client, emprestimo_id)`
Dentro de uma transação:
1. Busca o empréstimo e verifica se o `status` é `"ativo"`; **se não for, aborta**;
2. Atualiza o `status` para `"devolvido"` e registra `data_devolucao_real`;
3. Incrementa `exemplares_disponiveis` em 1 na collection `livros`.

> As funções também estão disponíveis com os nomes em camelCase do enunciado
> (`registrarEmprestimo` / `devolverLivro`), como aliases no módulo
> [biblioteca/emprestimos.py](biblioteca/emprestimos.py).

## ⚠️ Pré-requisito: Replica Set

**Transações no MongoDB só funcionam em um Replica Set** (ou cluster sharded).
Em um servidor *standalone* o MongoDB retorna:
`Transaction numbers are only allowed on a replica set member or mongos`.

### Opção A — Replica Set de 3 nós `rs1` (como no curso, Windows)

```powershell
# 1) cria os diretórios de dados de cada nó
md c:\data\db1 c:\data\db2 c:\data\db3

# 2) inicia os três nós (cada comando em um terminal/prompt separado)
mongod --replSet rs1 --dbpath c:\data\db1 --port 27017 --oplogSize 200
mongod --replSet rs1 --dbpath c:\data\db2 --port 27018 --oplogSize 200
mongod --replSet rs1 --dbpath c:\data\db3 --port 27019 --oplogSize 200

# 3) em um quarto terminal, conecte e inicialize o conjunto (apenas na 1ª vez)
mongosh --port 27017
```
Dentro do `mongosh`:
```js
rsconf = {
  _id: "rs1",
  members: [
    { _id: 0, host: "localhost:27017" },
    { _id: 1, host: "localhost:27018" },
    { _id: 2, host: "localhost:27019" }
  ]
}
rs.initiate(rsconf)
```
URI para conectar:
`mongodb://localhost:27017,localhost:27018,localhost:27019/?replicaSet=rs1`

### Opção B — Replica Set de 1 nó (mais rápido para testar)

Suficiente para usar transações:
```powershell
md c:\data\rs1
mongod --replSet rs1 --dbpath c:\data\rs1 --port 27017
# em outro terminal, inicialize uma única vez:
mongosh --port 27017 --eval "rs.initiate()"
```
URI: `mongodb://localhost:27017/?replicaSet=rs1`

> Dica: se o `mongod` não estiver no PATH, use o caminho completo, por exemplo
> `"C:\Program Files\MongoDB\Server\8.3\bin\mongod.exe"`.

## Como rodar

```powershell
# 1) (opcional) ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2) instale a dependência
pip install -r requirements.txt

# 3) (se usou outra URI) defina a variável de ambiente
$env:MONGODB_URI = "mongodb://localhost:27017/?replicaSet=rs1"

# 4) rode a demonstração
python demo.py
```

## O que a demonstração prova

O [demo.py](demo.py) executa 4 cenários:

| # | Cenário | Resultado esperado |
|---|---------|--------------------|
| 1 | Emprestar "Dom Casmurro" (3 disponíveis) | **COMMIT** — disponíveis 3 → 2, empréstimo `ativo` criado |
| 2 | Devolver esse empréstimo | **COMMIT** — status `devolvido`, disponíveis 2 → 3 |
| 3 | Emprestar "1984" (0 disponíveis) | **ROLLBACK** — erro lançado, nada é alterado |
| 4 | Devolver um empréstimo já devolvido | **ROLLBACK** — erro lançado, nada é alterado |

## Usando as funções no seu código

```python
from biblioteca.db import get_client
from biblioteca.seed import seed
from biblioteca.emprestimos import registrar_emprestimo, devolver_livro

client = get_client()            # usa MONGODB_URI (replica set rs1)
ids = seed(client)

emp = registrar_emprestimo(client, ids[0], "Maria Silva")
devolver_livro(client, emp["_id"])

client.close()
```

## As duas APIs de transação (como no curso)

- **API de Callback** — `session.with_transaction(callback, ...)`:
  inicia, executa, confirma/cancela e **trata erros transitórios
  automaticamente**. É a forma recomendada e está em
  [biblioteca/emprestimos.py](biblioteca/emprestimos.py).
- **API Principal (Core API)** — `start_transaction()` +
  `commit_transaction()` / `abort_transaction()` explícitos, **sem** repetição
  automática. A mesma lógica está em
  [biblioteca/emprestimos_core_api.py](biblioteca/emprestimos_core_api.py).

## Por que isso é ACID?

- **Atomicidade**: o `with_transaction` confirma todas as escritas juntas, ou
  desfaz todas em caso de erro (`abort_transaction`).
- **Consistência**: `exemplares_disponiveis` nunca fica negativo e cada
  empréstimo ativo corresponde a um exemplar a menos no acervo.
- **Isolamento**: usamos `ReadConcern("snapshot")`, então a transação enxerga
  um instantâneo consistente dos dados.
- **Durabilidade**: `WriteConcern("majority")` garante que o COMMIT foi
  persistido na maioria dos membros do replica set.

## Estrutura do projeto

```text
.
├── biblioteca/
│   ├── __init__.py
│   ├── db.py                     # conexão e configuração (replica set rs1)
│   ├── seed.py                   # popula livros e emprestimos
│   ├── emprestimos.py            # registrar_emprestimo + devolver_livro (API de Callback)
│   └── emprestimos_core_api.py   # mesma lógica com a API Principal
├── demo.py                       # demonstração do COMMIT e do ROLLBACK
├── requirements.txt
└── README.md
```
