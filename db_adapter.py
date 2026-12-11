import os
import re
import sqlite3
import psycopg2
import psycopg2.extras


TABLES_WITH_ID = (
    "users",
    "active_plans",
    "trades",
    "admin_settings",
    "transactions",
    "deposit_requests",
    "withdraw_requests",
    "referral_codes",
    "chat_messages",
    "bank_accounts",
    "debit_cards",
)


def _rewrite_insert_or_replace(sql_text):
    """Convert SQLite INSERT OR REPLACE INTO <tbl> (...) VALUES (...) into PostgreSQL ON CONFLICT DO UPDATE."""
    match = re.match(
        r"^\s*INSERT\s+OR\s+REPLACE\s+INTO\s+([a-zA-Z0-9_\"\.]+)\s*\(([^)]+)\)\s*VALUES\s*\((.+)\)\s*;?\s*$",
        sql_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not match:
        return None

    raw_table, raw_cols, raw_vals = match.groups()
    clean_table = raw_table.strip().strip('"').split(".")[-1].lower()
    cols = [c.strip().strip('"') for c in raw_cols.split(",")]
    col_sql = ", ".join(f'"{c}"' for c in cols)
    base_sql = f'INSERT INTO "{clean_table}" ({col_sql}) VALUES ({raw_vals.strip()})'

    conflict_map = {
        "settings": ["key"],
        "admin_chat_seen": ["user_id"],
        "admin_settings": ["user_id"],
        "deposit_addresses": ["coin"],
    }
    conflict_cols = conflict_map.get(clean_table)
    if not conflict_cols:
        return f"{base_sql} ON CONFLICT DO NOTHING"

    conflict_target = ", ".join(f'"{c}"' for c in conflict_cols)
    update_cols = [c for c in cols if c.lower() not in {x.lower() for x in conflict_cols}]
    if not update_cols:
        return f"{base_sql} ON CONFLICT ({conflict_target}) DO NOTHING"

    assignments = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in update_cols)
    return f"{base_sql} ON CONFLICT ({conflict_target}) DO UPDATE SET {assignments}"


class PostgresCursor:
    def __init__(self, conn):
        self._conn = conn
        self._cur = conn._pg_conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        self._pragma_mode = False
        self.lastrowid = None

    @property
    def rowcount(self):
        return self._cur.rowcount

    def _has_id_column(self, table_name):
        if not table_name:
            return False
        if table_name in TABLES_WITH_ID:
            return True
        cache = getattr(self._conn, "_id_tables_cache", None)
        if cache is None:
            try:
                chk_cur = self._conn._pg_conn.cursor()
                chk_cur.execute("""
                    SELECT table_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public' AND column_name = 'id'
                """)
                loaded = {row[0] for row in chk_cur.fetchall()}
                chk_cur.close()
                if loaded:
                    self._conn._id_tables_cache = loaded
                    cache = loaded
            except Exception:
                cache = None
        return bool(cache and table_name in cache)

    def _translate_sql(self, sql_text):
        stmt = sql_text.strip()
        upper = stmt.upper()

        if upper.startswith("PRAGMA"):
            return None, True

        # Convert INSERT OR REPLACE first before generic INSERT translations
        if re.match(r"^\s*INSERT\s+OR\s+REPLACE\s+INTO", stmt, flags=re.IGNORECASE):
            rewritten = _rewrite_insert_or_replace(stmt)
            if rewritten:
                stmt = rewritten.replace("?", "%s")
                return stmt, False

        # Convert INSERT OR IGNORE INTO -> INSERT INTO ... ON CONFLICT DO NOTHING
        has_or_ignore = bool(re.search(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", stmt, flags=re.IGNORECASE))
        stmt = re.sub(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", stmt, flags=re.IGNORECASE)
        stmt = re.sub(r"\bINSERT\s+OR\s+REPLACE\s+INTO\b", "INSERT INTO", stmt, flags=re.IGNORECASE)

        # Convert SQLite AUTOINCREMENT -> PostgreSQL BIGSERIAL
        stmt = re.sub(
            r"\bINTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT\b",
            "BIGSERIAL PRIMARY KEY",
            stmt,
            flags=re.IGNORECASE,
        )

        # Convert SQLite parameter placeholder ? -> %s
        stmt = stmt.replace("?", "%s")

        clean_no_semi = stmt.rstrip().rstrip(";").strip()
        clean_upper = clean_no_semi.upper()
        is_insert = clean_upper.startswith("INSERT")

        if is_insert:
            tbl_match = re.match(r"^INSERT\s+INTO\s+([a-zA-Z0-9_\"\.]+)", clean_no_semi, flags=re.IGNORECASE)
            table_name = tbl_match.group(1).strip('"').split(".")[-1].lower() if tbl_match else ""

            if has_or_ignore and "ON CONFLICT" not in clean_upper:
                clean_no_semi = f"{clean_no_semi} ON CONFLICT DO NOTHING"
                clean_upper = clean_no_semi.upper()

            if (
                self._has_id_column(table_name)
                and "RETURNING" not in clean_upper
                and "ON CONFLICT" not in clean_upper
            ):
                clean_no_semi = f"{clean_no_semi} RETURNING id"

        return clean_no_semi, False

    def execute(self, sql_text, params=None):
        self.lastrowid = None
        translated, is_pragma = self._translate_sql(sql_text)
        self._pragma_mode = is_pragma

        if is_pragma or translated is None:
            return self

        try:
            if params is not None:
                self._cur.execute(translated, params)
            else:
                self._cur.execute(translated)

            if "RETURNING id" in translated.upper():
                try:
                    row = self._cur.fetchone()
                    if row is not None:
                        val = row["id"] if ("id" in row.keys() if hasattr(row, "keys") else False) else row[0]
                        if val is not None:
                            self.lastrowid = int(val)
                except Exception:
                    pass
        except Exception:
            try:
                self._conn._pg_conn.rollback()
                self._cur = self._conn._pg_conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            except Exception:
                pass
            raise

        return self

    def fetchone(self):
        if self._pragma_mode:
            return None
        return self._cur.fetchone()

    def fetchall(self):
        if self._pragma_mode:
            return []
        return self._cur.fetchall()

    def __iter__(self):
        if self._pragma_mode:
            return iter([])
        return iter(self._cur)

    def close(self):
        self._cur.close()


class PostgresConnection:
    def __init__(self, db_url):
        self._pg_conn = psycopg2.connect(db_url)
        self.row_factory = None


    def sync_sequences(self):
        cur = self._pg_conn.cursor()
        cur.execute("""
            SELECT table_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND column_name = 'id'
            ORDER BY table_name
        """)
        tables = [row[0] for row in cur.fetchall()]
        for tbl in tables:
            qualified_tbl = f'public."{tbl}"'
            cur.execute("SELECT pg_get_serial_sequence(%s, 'id')", (qualified_tbl,))
            seq_row = cur.fetchone()
            seq_name = seq_row[0] if seq_row else None
            if not seq_name:
                continue
            cur.execute(f'SELECT MAX(id) FROM {qualified_tbl}')
            max_row = cur.fetchone()
            max_id = int(max_row[0]) if (max_row and max_row[0] is not None) else 0
            floor_id = 87421 if tbl == 'users' else 0
            target_val = max(max_id, floor_id)
            if target_val >= 1:
                cur.execute("SELECT setval(%s, %s, true)", (seq_name, target_val))
            else:
                cur.execute("SELECT setval(%s, 1, false)", (seq_name,))
        self._pg_conn.commit()
        cur.close()

    def cursor(self):
        return PostgresCursor(self)

    def execute(self, sql_text, params=None):
        cur = self.cursor()
        return cur.execute(sql_text, params)

    def commit(self):
        self._pg_conn.commit()

    def rollback(self):
        self._pg_conn.rollback()

    def close(self):
        self._pg_conn.close()

    def __getattr__(self, name):
        return getattr(self._pg_conn, name)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.rollback()
        else:
            self.commit()
        self.close()


def get_db_connection():
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if database_url:
        return PostgresConnection(database_url)

    conn = sqlite3.connect("egocrypto.db", timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn
