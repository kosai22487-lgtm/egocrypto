from pathlib import Path
import py_compile

p = Path("app.py")
src = p.read_text(encoding="utf-8")

old_snip = """    cur.execute('''INSERT INTO trades (user_id, symbol, trade_type, amount, price, duration, profit_percent, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)''',
                (current_user.id, symbol, trade_type, amount, price, duration, profit_percent, now_str))
    trade_id = cur.lastrowid"""

new_snip = """    cur.execute('''INSERT INTO trades (user_id, symbol, trade_type, amount, price, duration, profit_percent, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)''',
                (current_user.id, symbol, trade_type, amount, price, duration, profit_percent, now_str))
    lastrowid_val = cur.lastrowid
    latest_row = cur.execute('SELECT id FROM trades WHERE user_id=? ORDER BY id DESC LIMIT 1', (current_user.id,)).fetchone()
    latest_id = latest_row['id'] if latest_row else None
    print(f"[TRADE_ID_DIAG] user={current_user.id} lastrowid={lastrowid_val!r} latest_id={latest_id!r}", flush=True)
    trade_id = lastrowid_val if lastrowid_val is not None else latest_id"""

if old_snip not in src:
    raise RuntimeError("Could not find INSERT INTO trades block in app.py")

src = src.replace(old_snip, new_snip, 1)
p.write_text(src, encoding="utf-8")
py_compile.compile("app.py", doraise=True)
print("Updated app.py with [TRADE_ID_DIAG]")
