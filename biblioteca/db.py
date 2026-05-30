"""Configuração de conexão com o MongoDB.

IMPORTANTE: Transações no MongoDB SÓ funcionam em um Replica Set (ou cluster
sharded). Em um servidor "standalone" o MongoDB retorna o erro:
    "Transaction numbers are only allowed on a replica set member or mongos".

Por padrão apontamos para o replica set "rs1" ensinado no curso. Você pode
sobrescrever pela variável de ambiente MONGODB_URI (por exemplo, para listar
os três nós: mongodb://localhost:27017,localhost:27018,localhost:27019/?replicaSet=rs1).
"""

import os

from pymongo import MongoClient

DEFAULT_URI = os.environ.get(
    "MONGODB_URI",
    "mongodb://localhost:27017/?replicaSet=rs1",
)

DB_NAME = os.environ.get("MONGODB_DB", "biblioteca")


def get_client(uri: str = DEFAULT_URI) -> MongoClient:
    """Cria um MongoClient conectado ao replica set."""
    return MongoClient(uri)


def get_db(client: MongoClient):
    """Retorna o banco 'biblioteca' a partir de um client conectado."""
    return client[DB_NAME]
