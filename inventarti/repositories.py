from functools import lru_cache
from typing import Any, Dict, List

from psycopg2 import sql

from inventarti.db import get_cursor


def _to_int_or_none(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text.isdigit():
        return int(text)
    return None


@lru_cache(maxsize=1)
def _dispositivos_columns() -> set[str]:
    query = """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'dispositivos'
    """
    with get_cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()
    return {row["column_name"] for row in rows}


@lru_cache(maxsize=1)
def _dispositivos_column_types() -> dict[str, str]:
    query = """
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'dispositivos'
    """
    with get_cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()
    return {row["column_name"]: row["data_type"] for row in rows}


@lru_cache(maxsize=1)
def _usuarios_columns() -> set[str]:
    query = """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'usuarios'
    """
    with get_cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()
    return {row["column_name"] for row in rows}


@lru_cache(maxsize=1)
def _usuarios_column_types() -> dict[str, str]:
    query = """
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'usuarios'
    """
    with get_cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()
    return {row["column_name"]: row["data_type"] for row in rows}


def _normalize_for_column(column_name: str | None, value: Any) -> Any:
    if not column_name:
        return None
    column_types = _dispositivos_column_types()
    data_type = column_types.get(column_name, "")

    if data_type in {
        "smallint",
        "integer",
        "bigint",
        "numeric",
        "real",
        "double precision",
        "decimal",
    }:
        return _to_int_or_none(value)

    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def _normalize_user_value(column_name: str, value: Any) -> Any:
    column_types = _usuarios_column_types()
    data_type = column_types.get(column_name, "")

    if data_type in {
        "smallint",
        "integer",
        "bigint",
        "numeric",
        "real",
        "double precision",
        "decimal",
    }:
        return _to_int_or_none(value)

    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


def get_dispositivos_form_fields() -> List[Dict[str, Any]]:
    query = """
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'dispositivos'
        ORDER BY ordinal_position
    """
    with get_cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()

    fields: List[Dict[str, Any]] = []
    for row in rows:
        name = row["column_name"]
        if name == "id":
            continue
        fields.append(
            {
                "name": name,
                "data_type": row["data_type"],
                "required": row["is_nullable"] == "NO",
            }
        )
    return fields


def create_device_full(device_data: Dict[str, Any]) -> int:
    columns = _dispositivos_columns()
    insert_columns: List[str] = []
    params: List[Any] = []

    for column_name, raw_value in device_data.items():
        if column_name not in columns or column_name == "id":
            continue
        normalized_value = _normalize_for_column(column_name, raw_value)
        if normalized_value is None and (raw_value is None or str(raw_value).strip() == ""):
            continue
        insert_columns.append(column_name)
        params.append(normalized_value)

    if not insert_columns:
        raise ValueError("Nenhum campo valido foi informado para cadastro.")

    query = sql.SQL("INSERT INTO dispositivos ({fields}) VALUES ({values}) RETURNING id").format(
        fields=sql.SQL(", ").join(sql.Identifier(col) for col in insert_columns),
        values=sql.SQL(", ").join(sql.Placeholder() for _ in insert_columns),
    )

    with get_cursor() as cur:
        cur.execute(query, params)
        row = cur.fetchone()
    return int(row["id"])


def get_device_full_by_id(device_id: int) -> Dict[str, Any] | None:
    query = """
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'dispositivos'
        ORDER BY ordinal_position
    """
    with get_cursor() as cur:
        cur.execute(query)
        cols = [r["column_name"] for r in cur.fetchall()]

    if not cols:
        return None

    select_query = sql.SQL("SELECT {fields} FROM dispositivos WHERE id = %s LIMIT 1").format(
        fields=sql.SQL(", ").join(sql.Identifier(c) for c in cols)
    )
    with get_cursor() as cur:
        cur.execute(select_query, (device_id,))
        return cur.fetchone()


def update_device_full(device_id: int, device_data: Dict[str, Any]) -> None:
    columns = _dispositivos_columns()

    updates: List[sql.Composable] = []
    params: List[Any] = []

    for column_name, raw_value in device_data.items():
        if column_name not in columns or column_name == "id":
            continue

        normalized_value = _normalize_for_column(column_name, raw_value)
        updates.append(
            sql.SQL("{} = {}").format(sql.Identifier(column_name), sql.Placeholder())
        )
        params.append(normalized_value)

    if not updates:
        raise ValueError("Nenhum campo valido foi informado para atualizar.")

    params.append(device_id)
    query = sql.SQL("UPDATE dispositivos SET {updates} WHERE id = %s").format(
        updates=sql.SQL(", ").join(updates)
    )
    with get_cursor() as cur:
        cur.execute(query, params)


def _so_expression(columns: set[str]) -> str:
    if "so" in columns and "marca" in columns:
        return "COALESCE(so, marca, '')"
    if "so" in columns:
        return "COALESCE(so, '')"
    if "marca" in columns:
        return "COALESCE(marca, '')"
    return "''"


def _secretaria_expression(columns: set[str]) -> str:
    if "secretaria" in columns and "setor" in columns:
        return "COALESCE(secretaria::text, setor::text, 'Sem secretaria')"
    if "secretaria" in columns:
        return "COALESCE(secretaria::text, 'Sem secretaria')"
    if "setor" in columns:
        return "COALESCE(setor::text, 'Sem secretaria')"
    return "'Sem secretaria'"


def _rustdesk_expression(columns: set[str]) -> str:
    if "rustdesk" in columns:
        return "COALESCE(rustdesk::text, '')"
    return "''"


def _anydesk_column_name(columns: set[str]) -> str | None:
    if "anydesky" in columns:
        return "anydesky"
    if "anydesk" in columns:
        return "anydesk"
    if "any_desky" in columns:
        return "any_desky"
    if "remoto" in columns:
        return "remoto"
    if "remota" in columns:
        return "remota"
    return None


def _anydesk_source_expression(columns: set[str]) -> str:
    if "anydesky" in columns:
        return "COALESCE(anydesky::text, '')"
    if "anydesk" in columns:
        return "COALESCE(anydesk::text, '')"
    if "any_desky" in columns:
        return "COALESCE(any_desky::text, '')"
    if "remoto" in columns:
        return "COALESCE(remoto::text, '')"
    if "remota" in columns:
        return "COALESCE(remota::text, '')"
    if "rustdesk" in columns:
        return "COALESCE(rustdesk::text, '')"
    return "''"


def _anydesk_expression(columns: set[str]) -> str:
    return _anydesk_source_expression(columns)


def _observacao_expression(columns: set[str]) -> str:
    if "observacao" in columns:
        return "COALESCE(observacao, '')"
    return "''"


def search_devices(search_text: str) -> List[Dict[str, Any]]:
    columns = _dispositivos_columns()
    so_expr = _so_expression(columns)
    secretaria_expr = _secretaria_expression(columns)
    rustdesk_expr = _rustdesk_expression(columns)
    anydesk_expr = _anydesk_expression(columns)
    observacao_expr = _observacao_expression(columns)

    term = f"%{search_text.strip()}%"
    query = f"""
        SELECT id,
               patrimonio,
               COALESCE(responsavel, '') AS responsavel,
               ip,
               mac,
               {secretaria_expr} AS setor,
               {so_expr} AS so,
               {rustdesk_expr} AS rustdesk,
               {anydesk_expr} AS anydesky,
               {observacao_expr} AS observacao
        FROM dispositivos
        WHERE patrimonio::text ILIKE %s OR COALESCE(responsavel, '') ILIKE %s
        ORDER BY responsavel, patrimonio
    """
    with get_cursor() as cur:
        cur.execute(query, (term, term))
        return cur.fetchall()


def get_dashboard_data() -> Dict[str, Any]:
    columns = _dispositivos_columns()
    secretaria_expr = _secretaria_expression(columns)

    total_query = "SELECT COUNT(*) AS total FROM dispositivos"
    grouped_query = f"""
        SELECT {secretaria_expr} AS secretaria,
               COUNT(*) AS total
        FROM dispositivos
        GROUP BY {secretaria_expr}
        ORDER BY total DESC, secretaria
    """
    with get_cursor() as cur:
        cur.execute(total_query)
        total_row = cur.fetchone() or {"total": 0}

        cur.execute(grouped_query)
        grouped_rows = cur.fetchall()

    return {
        "total_dispositivos": int(total_row["total"]),
        "por_secretaria": grouped_rows,
    }


def create_device(device_data: Dict[str, Any]) -> int:
    columns = _dispositivos_columns()
    setor_int = _to_int_or_none(device_data.get("setor"))
    anydesk_value = device_data.get("anydesky", device_data.get("remoto"))
    anydesk_col = _anydesk_column_name(columns)
    anydesk_db_value = _normalize_for_column(anydesk_col, anydesk_value)

    insert_columns: List[str] = []
    params: List[Any] = []

    if "patrimonio" in columns:
        insert_columns.append("patrimonio")
        params.append(_to_int_or_none(device_data.get("patrimonio")))
    if "responsavel" in columns:
        insert_columns.append("responsavel")
        params.append(device_data.get("responsavel"))
    if "ip" in columns:
        insert_columns.append("ip")
        params.append(device_data.get("ip"))
    if "mac" in columns:
        insert_columns.append("mac")
        params.append(device_data.get("mac"))
    if "setor" in columns:
        insert_columns.append("setor")
        params.append(setor_int)
    if "secretaria" in columns:
        insert_columns.append("secretaria")
        params.append(setor_int)
    if "so" in columns:
        insert_columns.append("so")
        params.append(device_data.get("so"))
    if "marca" in columns:
        insert_columns.append("marca")
        params.append(device_data.get("so"))
    if "rustdesk" in columns:
        insert_columns.append("rustdesk")
        params.append(device_data.get("rustdesk"))
    if anydesk_col:
        insert_columns.append(anydesk_col)
        params.append(anydesk_db_value)
    if "observacao" in columns:
        insert_columns.append("observacao")
        params.append(device_data.get("observacao"))

    query = sql.SQL("INSERT INTO dispositivos ({fields}) VALUES ({values}) RETURNING id").format(
        fields=sql.SQL(", ").join(sql.Identifier(col) for col in insert_columns),
        values=sql.SQL(", ").join(sql.Placeholder() for _ in insert_columns),
    )
    with get_cursor() as cur:
        cur.execute(query, params)
        row = cur.fetchone()
    return int(row["id"])


def update_device(device_id: int, device_data: Dict[str, Any]) -> None:
    columns = _dispositivos_columns()
    setor_int = _to_int_or_none(device_data.get("setor"))
    anydesk_value = device_data.get("anydesky", device_data.get("remoto"))
    anydesk_col = _anydesk_column_name(columns)
    anydesk_db_value = _normalize_for_column(anydesk_col, anydesk_value)

    updates: List[sql.Composable] = []
    params: List[Any] = []

    if "patrimonio" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("patrimonio"), sql.Placeholder()))
        params.append(_to_int_or_none(device_data.get("patrimonio")))
    if "responsavel" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("responsavel"), sql.Placeholder()))
        params.append(device_data.get("responsavel"))
    if "ip" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("ip"), sql.Placeholder()))
        params.append(device_data.get("ip"))
    if "mac" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("mac"), sql.Placeholder()))
        params.append(device_data.get("mac"))
    if "setor" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("setor"), sql.Placeholder()))
        params.append(setor_int)
    if "secretaria" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("secretaria"), sql.Placeholder()))
        params.append(setor_int)
    if "so" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("so"), sql.Placeholder()))
        params.append(device_data.get("so"))
    if "marca" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("marca"), sql.Placeholder()))
        params.append(device_data.get("so"))
    if "rustdesk" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("rustdesk"), sql.Placeholder()))
        params.append(device_data.get("rustdesk"))
    if anydesk_col:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier(anydesk_col), sql.Placeholder()))
        params.append(anydesk_db_value)
    if "observacao" in columns:
        updates.append(sql.SQL("{} = {}").format(sql.Identifier("observacao"), sql.Placeholder()))
        params.append(device_data.get("observacao"))

    if not updates:
        return

    params.append(device_id)
    query = sql.SQL("UPDATE dispositivos SET {updates} WHERE id = %s").format(
        updates=sql.SQL(", ").join(updates)
    )
    with get_cursor() as cur:
        cur.execute(query, params)


def get_device_by_id(device_id: int) -> Dict[str, Any] | None:
    columns = _dispositivos_columns()
    so_expr = _so_expression(columns)
    secretaria_expr = _secretaria_expression(columns)
    rustdesk_expr = _rustdesk_expression(columns)
    anydesk_expr = _anydesk_expression(columns)
    observacao_expr = _observacao_expression(columns)

    query = f"""
        SELECT id,
               patrimonio,
               COALESCE(responsavel, '') AS responsavel,
               ip,
               mac,
               {secretaria_expr} AS setor,
               {so_expr} AS so,
               {rustdesk_expr} AS rustdesk,
               {anydesk_expr} AS anydesky,
               {observacao_expr} AS observacao
        FROM dispositivos
        WHERE id = %s
        LIMIT 1
    """
    with get_cursor() as cur:
        cur.execute(query, (device_id,))
        return cur.fetchone()


def create_system_user(user_data: Dict[str, Any]) -> int:
    columns = _usuarios_columns()
    login_value = str(user_data.get("login", "")).strip()

    with get_cursor() as cur:
        if "usuario" in columns and login_value:
            cur.execute("SELECT id FROM usuarios WHERE usuario = %s LIMIT 1", (login_value,))
            if cur.fetchone():
                raise ValueError("Ja existe usuario com esse login.")
        if "login" in columns and login_value:
            cur.execute("SELECT id FROM usuarios WHERE login = %s LIMIT 1", (login_value,))
            if cur.fetchone():
                raise ValueError("Ja existe usuario com esse login.")

    insert_columns: List[str] = []
    params: List[Any] = []

    mappings = [
        ("nome", user_data.get("nome")),
        ("sobrenome", user_data.get("sobrenome")),
        ("matricula", user_data.get("matricula")),
        ("cargo", user_data.get("cargo")),
        ("usuario", login_value),
        ("login", login_value),
        ("email", user_data.get("email")),
        ("senha", user_data.get("senha")),
        ("permissao", user_data.get("permissao")),
        ("status", user_data.get("status")),
    ]

    for column_name, raw_value in mappings:
        if column_name in columns:
            insert_columns.append(column_name)
            params.append(_normalize_user_value(column_name, raw_value))

    query = sql.SQL("INSERT INTO usuarios ({fields}) VALUES ({values}) RETURNING id").format(
        fields=sql.SQL(", ").join(sql.Identifier(col) for col in insert_columns),
        values=sql.SQL(", ").join(sql.Placeholder() for _ in insert_columns),
    )

    with get_cursor() as cur:
        cur.execute(query, params)
        row = cur.fetchone()
    return int(row["id"])
