import os
import sys
import sqlite3
import psycopg2
from psycopg2 import sql

DEFAULT_HOST = 'ep-crimson-term-b8rsm466-pooler.c-14.us-east-1.aws.neon.tech'
DEFAULT_DB = 'neondb'
DEFAULT_USER = 'neondb_owner'

TABLES_IN_ORDER = [
    "users",
    "active_plans",
    "trades",
    "admin_settings",
    "transactions",
    "wallet_balances",
    "deposit_addresses",
    "deposit_requests",
    "withdraw_requests",
    "settings",
    "referral_codes",
    "chat_messages",
    "admin_chat_seen",
    "bank_accounts",
    "debit_cards",
]

UNIQUE_CONFLICTS = {
    "users": ["id"],
    "active_plans": ["id"],
    "trades": ["id"],
    "admin_settings": ["user_id"],
    "transactions": ["id"],
    "wallet_balances": ["user_id", "coin"],
    "deposit_addresses": ["coin"],
    "deposit_requests": ["id"],
    "withdraw_requests": ["id"],
    "settings": ["key"],
    "referral_codes": ["code"],
    "chat_messages": ["id"],
    "admin_chat_seen": ["user_id"],
    "bank_accounts": ["id"],
    "debit_cards": ["id"],
}

def map_pg_type(col_name, sqlite_type, is_pk):
    t = (sqlite_type or "TEXT").upper()
    if is_pk and col_name == "id" and "INT" in t:
        return "BIGSERIAL PRIMARY KEY"
    if "INT" in t:
        return "BIGINT"
    if any(k in t for k in ("REAL", "DOUB", "FLOA")):
        return "DOUBLE PRECISION"
    if any(k in t for k in ("NUM", "DEC")):
        return "NUMERIC"
    if "BLOB" in t:
        return "BYTEA"
    return "TEXT"

def create_table_from_sqlite(sq_cur, pg_cur, table):
    info = sq_cur.execute(f'PRAGMA table_info("{table}")').fetchall()
    if not info:
        raise RuntimeError(f"No columns found for SQLite table {table}")

    pk_cols = [row[1] for row in sorted(info, key=lambda r: r[5]) if r[5] > 0]
    col_defs = []
    for _, col_name, col_type, not_null, default_val, pk_idx in info:
        pg_type = map_pg_type(col_name, col_type, pk_idx > 0)
        parts = [sql.Identifier(col_name).as_string(pg_cur.connection), pg_type]
        if len(pk_cols) == 1 and pk_idx == 1 and "PRIMARY KEY" not in pg_type:
            parts.append("PRIMARY KEY")
        elif not_null and "PRIMARY KEY" not in pg_type:
            parts.append("NOT NULL")
        col_defs.append(" ".join(parts))

    if len(pk_cols) > 1:
        pk_list = ", ".join(sql.Identifier(c).as_string(pg_cur.connection) for c in pk_cols)
        col_defs.append(f"PRIMARY KEY ({pk_list})")

    ddl_row = sq_cur.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (table,)
    ).fetchone()
    ddl_sql = (ddl_row[0] or "") if ddl_row else ""
    for col_name in ("username", "email", "code"):
        if f'"{col_name}" TEXT UNIQUE' in ddl_sql or f"{col_name} TEXT UNIQUE" in ddl_sql:
            col_defs.append(f"UNIQUE ({sql.Identifier(col_name).as_string(pg_cur.connection)})")

    create_stmt = f'CREATE TABLE IF NOT EXISTS "{table}" ({", ".join(col_defs)})'
    pg_cur.execute(create_stmt)

def migrate_table_data(sq_cur, pg_cur, table):
    info = sq_cur.execute(f'PRAGMA table_info("{table}")').fetchall()
    cols = [row[1] for row in info]
    rows = sq_cur.execute(f'SELECT * FROM "{table}"').fetchall()

    if not rows:
        print(f"  - {table}: 0 rows (table ready)")
        return 0

    col_idents = ", ".join(f'"{c}"' for c in cols)
    placeholders = ", ".join(["%s"] * len(cols))
    conflict_cols = UNIQUE_CONFLICTS.get(table, [])

    if conflict_cols:
        conflict_target = ", ".join(f'"{c}"' for c in conflict_cols)
        insert_sql = (
            f'INSERT INTO "{table}" ({col_idents}) VALUES ({placeholders}) '
            f'ON CONFLICT ({conflict_target}) DO NOTHING'
        )
    else:
        insert_sql = f'INSERT INTO "{table}" ({col_idents}) VALUES ({placeholders})'

    inserted = 0
    for r in rows:
        pg_cur.execute(insert_sql, tuple(r))
        inserted += pg_cur.rowcount

    print(f"  + {table}: {len(rows)} source rows processed ({inserted} newly inserted)")
    return len(rows)

def sync_sequences(pg_cur):
    pg_cur.execute("""
        SELECT setval(
            pg_get_serial_sequence('users', 'id'),
            GREATEST(COALESCE((SELECT MAX(id) FROM users), 87421), 87421),
            true
        )
    """)
    for tbl in ("active_plans", "trades", "admin_settings", "transactions",
                "deposit_requests", "withdraw_requests", "referral_codes",
                "chat_messages", "bank_accounts", "debit_cards"):
        pg_cur.execute(f"""
            SELECT setval(
                pg_get_serial_sequence('{tbl}', 'id'),
                COALESCE((SELECT MAX(id) FROM "{tbl}"), 1),
                COALESCE((SELECT MAX(id) IS NOT NULL FROM "{tbl}"), false)
            )
        """)

def main():
    db_url = os.environ.get("DATABASE_URL", "").strip()
    if not db_url:
        if len(sys.argv) < 2:
            print("Usage: DATABASE_URL='...' python migrate_to_neon.py  OR  python migrate_to_neon.py <NEON_PASSWORD>")
            sys.exit(1)
        password = sys.argv[1]
        db_url = f"postgresql://{DEFAULT_USER}:{password}@{DEFAULT_HOST}/{DEFAULT_DB}?sslmode=require"

    if not os.path.exists("egocrypto.db"):
        print("ERROR: egocrypto.db not found in current directory.")
        sys.exit(1)

    sq_conn = sqlite3.connect("egocrypto.db")
    sq_cur = sq_conn.cursor()

    pg_conn = psycopg2.connect(db_url)
    pg_conn.autocommit = False
    pg_cur = pg_conn.cursor()

    try:
        existing_tables = {
            r[0] for r in sq_cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        ordered = [t for t in TABLES_IN_ORDER if t in existing_tables]
        for extra in sorted(existing_tables - set(ordered)):
            ordered.append(extra)

        print(f"Creating/verifying {len(ordered)} tables in PostgreSQL...")
        for tbl in ordered:
            create_table_from_sqlite(sq_cur, pg_cur, tbl)

        print("Migrating rows safely inside a single transaction...")
        source_counts = {}
        for tbl in ordered:
            source_counts[tbl] = migrate_table_data(sq_cur, pg_cur, tbl)

        print("Synchronizing PostgreSQL sequences...")
        sync_sequences(pg_cur)

        pg_conn.commit()
        print("\nMigration committed successfully. Verifying PostgreSQL row counts...")
        for tbl in ordered:
            pg_cnt = pg_cur.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
            print(f"  {tbl:20s}: SQLite={source_counts[tbl]:4d} | Postgres={pg_cnt:4d}")
    except Exception as exc:
        pg_conn.rollback()
        print(f"ERROR: Migration rolled back cleanly due to: {exc}")
        sys.exit(1)
    finally:
        sq_cur.close()
        sq_conn.close()
        pg_cur.close()
        pg_conn.close()

if __name__ == "__main__":
    main()
