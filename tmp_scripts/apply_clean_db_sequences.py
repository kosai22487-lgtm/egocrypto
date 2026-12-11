from pathlib import Path
import py_compile

# 1. Add sync_sequences() to PostgresConnection in db_adapter.py
p_db = Path("db_adapter.py")
db_src = p_db.read_text(encoding="utf-8")

sync_method = """
    def sync_sequences(self):
        cur = self._pg_conn.cursor()
        cur.execute(\"\"\"
            SELECT table_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND column_name = 'id'
            ORDER BY table_name
        \"\"\")
        tables = [row[0] for row in cur.fetchall()]
        for tbl in tables:
            if tbl == 'users':
                continue
            cur.execute("SELECT pg_get_serial_sequence(%s, 'id')", (tbl,))
            seq_row = cur.fetchone()
            seq_name = seq_row[0] if seq_row else None
            if not seq_name:
                continue
            cur.execute(f'SELECT MAX(id) FROM "{tbl}"')
            max_row = cur.fetchone()
            max_id = max_row[0] if max_row else None
            if max_id is not None and int(max_id) >= 1:
                cur.execute("SELECT setval(%s, %s, true)", (seq_name, int(max_id)))
            else:
                cur.execute("SELECT setval(%s, 1, false)", (seq_name,))
        self._pg_conn.commit()
        cur.close()
"""

if "def sync_sequences(self):" not in db_src:
    anchor = "    def cursor(self):"
    if anchor not in db_src:
        raise RuntimeError("Could not find PostgresConnection.cursor in db_adapter.py")
    db_src = db_src.replace(anchor, sync_method + "\n" + anchor, 1)
    p_db.write_text(db_src, encoding="utf-8")

# 2. Call conn.sync_sequences() in init_db() and remove per-request try/except sequence hacks in app.py
p_app = Path("app.py")
app_src = p_app.read_text(encoding="utf-8")

users_seq_block = """                    SELECT setval(
                        pg_get_serial_sequence('users', 'id'),
                        GREATEST(COALESCE((SELECT MAX(id) FROM users), 87421), 87421),
                        true
                    )
                \"\"\")
            except Exception:
                pass"""

if users_seq_block in app_src and "conn.sync_sequences()" not in app_src:
    app_src = app_src.replace(
        users_seq_block,
        users_seq_block + "\n            try:\n                if hasattr(conn, 'sync_sequences'):\n                    conn.sync_sequences()\n            except Exception as seq_err:\n                print(f'Sequence sync warning: {seq_err}')",
        1,
    )

# Clean up temporary try/except duplicate retry blocks in app.py
old_tx_block = """                _sync_pg_sequence(cur, 'transactions')
                try:
                    cur.execute(
                        'INSERT INTO transactions (user_id, type, amount, description, created_at) VALUES (?, ?, ?, ?, ?)',
                        tx_params
                    )
                except Exception as tx_err:
                    if 'transactions_pkey' in str(tx_err) or 'duplicate key' in str(tx_err).lower():
                        _sync_pg_sequence(cur, 'transactions')
                        cur.execute(
                            'INSERT INTO transactions (user_id, type, amount, description, created_at) VALUES (?, ?, ?, ?, ?)',
                            tx_params
                        )
                    else:
                        raise"""

new_tx_block = """                cur.execute(
                    'INSERT INTO transactions (user_id, type, amount, description, created_at) VALUES (?, ?, ?, ?, ?)',
                    tx_params
                )"""

if old_tx_block in app_src:
    app_src = app_src.replace(old_tx_block, new_tx_block, 1)

old_trade_block = """    trade_params = (current_user.id, symbol, trade_type, amount, price, duration, profit_percent, now_str)
    trade_sql = '''INSERT INTO trades (user_id, symbol, trade_type, amount, price, duration, profit_percent, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)'''
    try:
        cur.execute(trade_sql, trade_params)
    except Exception as trade_err:
        if 'trades_pkey' in str(trade_err) or 'duplicate key' in str(trade_err).lower():
            if '_sync_pg_sequence' in globals() or '_sync_pg_sequence' in src:
                _sync_pg_sequence(cur, 'trades')
            cur.execute(trade_sql, trade_params)
        else:
            raise"""

new_trade_block = """    cur.execute('''INSERT INTO trades (user_id, symbol, trade_type, amount, price, duration, profit_percent, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)''',
                (current_user.id, symbol, trade_type, amount, price, duration, profit_percent, now_str))"""

if old_trade_block in app_src:
    app_src = app_src.replace(old_trade_block, new_trade_block, 1)

helper_func = """
def _sync_pg_sequence(cur, table_name):
    try:
        cur.execute(
            f"SELECT setval(pg_get_serial_sequence('{table_name}', 'id'), COALESCE((SELECT MAX(id) FROM {table_name}), 1), true)"
        )
    except Exception:
        pass
"""
app_src = app_src.replace(helper_func, "")

p_app.write_text(app_src, encoding="utf-8")

py_compile.compile("db_adapter.py", doraise=True)
py_compile.compile("app.py", doraise=True)
print("Successfully applied clean PostgreSQL sequence synchronization in db_adapter.py and app.py")
