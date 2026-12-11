from pathlib import Path
import py_compile

p = Path("app.py")
src = p.read_text(encoding="utf-8")

target = """                try:
                    cur.execute(
                        'INSERT INTO transactions (user_id, type, amount, description, created_at) VALUES (?, ?, ?, ?, ?)',
                        tx_params
                    )"""

replacement = """                _sync_pg_sequence(cur, 'transactions')
                try:
                    cur.execute(
                        'INSERT INTO transactions (user_id, type, amount, description, created_at) VALUES (?, ?, ?, ?, ?)',
                        tx_params
                    )"""

if target in src and "_sync_pg_sequence(cur, 'transactions')\n                try:" not in src:
    src = src.replace(target, replacement, 1)
    p.write_text(src, encoding="utf-8")

py_compile.compile("app.py", doraise=True)
print("Checked and verified app.py compiles cleanly")
