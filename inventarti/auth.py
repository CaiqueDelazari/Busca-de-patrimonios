import hashlib
from typing import Any, Dict, Optional

from psycopg2.errors import UndefinedColumn

from inventarti.db import get_cursor


def _verify_password(plain_password: str, stored_password: str) -> bool:
    if not stored_password:
        return False

    if stored_password.startswith("sha256$"):
        expected_hash = stored_password.split("$", maxsplit=1)[1]
        received_hash = hashlib.sha256(plain_password.encode("utf-8")).hexdigest()
        return received_hash == expected_hash

    return plain_password == stored_password


def authenticate_user(login: str, password: str) -> Optional[Dict[str, Any]]:
    login_query = """
        SELECT id, nome, login AS user_login, cargo, permissao, senha
        FROM usuarios
        WHERE login = %s
        LIMIT 1
    """
    usuario_query = """
        SELECT id, nome, usuario AS user_login, cargo, permissao, senha
        FROM usuarios
        WHERE usuario = %s
        LIMIT 1
    """
    matricula_query = """
        SELECT id, nome, matricula::text AS user_login, cargo, permissao, senha
        FROM usuarios
        WHERE matricula = %s
        LIMIT 1
    """

    user = None
    with get_cursor() as cur:
        try:
            cur.execute(login_query, (login,))
            user = cur.fetchone()
        except UndefinedColumn:
            cur.connection.rollback()
            user = None

        if not user:
            try:
                cur.execute(usuario_query, (login,))
                user = cur.fetchone()
            except UndefinedColumn:
                cur.connection.rollback()
                user = None

        if not user and login.isdigit():
            cur.execute(matricula_query, (int(login),))
            user = cur.fetchone()

    if not user:
        return None

    if not _verify_password(password, user.get("senha", "")):
        return None

    return {
        "id": user["id"],
        "nome": user["nome"],
        "login": user.get("user_login"),
        "cargo": user.get("cargo"),
        "permissao": user.get("permissao"),
    }
