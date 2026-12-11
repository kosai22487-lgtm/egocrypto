import re

with open("app.py", "r", encoding="utf-8") as f:
    content = f.read()

new_init_db = '''def init_db():
    import os
    conn = get_db()
    cur = conn.cursor()
    is_pg = bool(os.environ.get("DATABASE_URL", "").strip())

    cur.execute("""CREATE TABLE IF NOT EXISTS active_plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        plan_name TEXT,
        escrow_amount REAL,
        daily_income_percent REAL,
        total_days INTEGER,
        start_time TEXT,
        end_time TEXT,
        status TEXT DEFAULT 'active',
        total_income REAL DEFAULT 0.0,
        created_at TEXT
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'user',
        balance REAL DEFAULT 0.0,
        btc_balance REAL DEFAULT 0.0,
        eth_balance REAL DEFAULT 0.0,
        usdt_balance REAL DEFAULT 0.0,
        status TEXT DEFAULT 'Offline',
        ip_address TEXT DEFAULT '127.0.0.1',
        login_time TEXT DEFAULT '',
        last_online TEXT DEFAULT '',
        deposit_limit REAL DEFAULT 10000.0,
        withdraw_limit REAL DEFAULT 5000.0
    )""")

    extra_user_cols = [
        ("escrow_balance", "REAL DEFAULT 0.0"),
        ("real_name", "TEXT DEFAULT ''"),
        ("phone", "TEXT DEFAULT ''"),
        ("city", "TEXT DEFAULT ''"),
        ("country", "TEXT DEFAULT ''"),
        ("profile_pic", "TEXT DEFAULT ''"),
        ("account_status", "TEXT DEFAULT 'active'"),
        ("assigned_admin_id", "INTEGER DEFAULT 0"),
        ("passcode_hash", "TEXT DEFAULT ''"),
        ("anti_phishing_code", "TEXT DEFAULT ''"),
        ("kyc_status", "TEXT DEFAULT 'not_submitted'"),
        ("kyc_doc_path", "TEXT DEFAULT ''"),
        ("kyc_submitted_at", "TEXT DEFAULT ''"),
        ("kyc_full_name", "TEXT DEFAULT ''"),
        ("kyc_dob", "TEXT DEFAULT ''"),
        ("kyc_nationality", "TEXT DEFAULT ''"),
        ("kyc_address_line1", "TEXT DEFAULT ''"),
        ("kyc_address_city", "TEXT DEFAULT ''"),
        ("kyc_address_state", "TEXT DEFAULT ''"),
        ("kyc_address_postal", "TEXT DEFAULT ''"),
        ("kyc_address_country", "TEXT DEFAULT ''"),
        ("kyc_id_type", "TEXT DEFAULT ''"),
        ("kyc_id_number", "TEXT DEFAULT ''"),
        ("kyc_id_front_path", "TEXT DEFAULT ''"),
        ("kyc_id_back_path", "TEXT DEFAULT ''"),
        ("kyc_selfie_path", "TEXT DEFAULT ''"),
        ("referral_code", "TEXT DEFAULT ''"),
        ("twofa_enabled", "INTEGER DEFAULT 0"),
        ("register_date", "TEXT DEFAULT ''"),
        ("created_at", "TEXT DEFAULT ''"),
    ]
    for col_name, col_def in extra_user_cols:
        try:
            if is_pg:
                cur.execute(f'ALTER TABLE users ADD COLUMN IF NOT EXISTS "{col_name}" {col_def}')
            else:
                cur.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")
        except Exception:
            pass

    if is_pg:
        try:
            cur.execute("""
                SELECT setval(
                    pg_get_serial_sequence('users', 'id'),
                    GREATEST(COALESCE((SELECT MAX(id) FROM users), 87421), 87421),
                    true
                )
            """)
        except Exception:
            pass
    else:
        try:
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.fetchall()
            cur.execute(
                "INSERT INTO sqlite_sequence (name, seq) SELECT 'users', 87421 "
                "WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name='users')"
            )
        except Exception:
            pass

    cur.execute("""CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        symbol TEXT,
        trade_type TEXT,
        amount REAL,
        price REAL,
        duration INTEGER,
        profit_percent REAL,
        status TEXT DEFAULT 'pending',
        result TEXT DEFAULT 'pending',
        created_at TEXT
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS admin_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE,
        forced_result TEXT DEFAULT 'auto'
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        type TEXT,
        amount REAL,
        description TEXT,
        created_at TEXT
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS wallet_balances (
        user_id INTEGER,
        coin TEXT,
        balance REAL DEFAULT 0.0,
        PRIMARY KEY (user_id, coin)
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS deposit_addresses (
        coin TEXT PRIMARY KEY,
        address TEXT NOT NULL
    )""")
    cur.execute("INSERT OR IGNORE INTO deposit_addresses (coin, address) VALUES ('BTC', 'bc1qvzxcctt3kd6kvjqdg24rqfzytdncyc4hul8g46')")
    cur.execute("INSERT OR IGNORE INTO deposit_addresses (coin, address) VALUES ('ETH', '0xDAaf41254f7cCfD4bCE565EE354DfDe225c5E74')")
    cur.execute("INSERT OR IGNORE INTO deposit_addresses (coin, address) VALUES ('USDT', '0xDAaf41254f7cCfD4bCE565EE354DfDe225c5E74')")

    cur.execute("""CREATE TABLE IF NOT EXISTS deposit_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount REAL,
        coin TEXT,
        tx_hash TEXT,
        status TEXT DEFAULT 'pending',
        created_at TEXT
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS withdraw_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        amount REAL,
        address TEXT,
        coin TEXT DEFAULT 'USDT',
        status TEXT DEFAULT 'pending',
        created_at TEXT
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT DEFAULT ''
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS referral_codes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        admin_id INTEGER,
        active INTEGER DEFAULT 1,
        created_at TEXT
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS chat_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        sender TEXT,
        message TEXT,
        created_at TEXT
    )""")

    cur.execute("""CREATE TABLE IF NOT EXISTS admin_chat_seen (
        user_id INTEGER PRIMARY KEY,
        last_seen_chat_id INTEGER DEFAULT 0
    )""")

    conn.commit()
    conn.close()

'''

pattern_init = re.compile(r"def init_db\(\):.*?(?=\nimport time\b)", flags=re.DOTALL)
if pattern_init.search(content):
    content = pattern_init.sub(lambda _: new_init_db.rstrip("\n"), content, count=1)
    print("Patched: init_db")
else:
    print("Skipped init_db (already patched or pattern not matched)")

bad_insert_users = """    cur.execute('''INSERT INTO users (username, email, password_hash, balance, btc_balance, eth_balance, usdt_balance, status, ip_address, login_time, last_online, phone, country, register_date, created_at), assigned_admin_id
                   VALUES (?, ?, ?, 0.0, 0.0, 0.0, 0.0, 'Online', ?, ?, ?, ?, ?, ?, ?, ?)''',
                (username, email, generate_password_hash(password, method='scrypt'), request.remote_addr, now_str, now_str, phone, country, now_str, now_str, assigned_admin_id))"""

good_insert_users = """    cur.execute('''INSERT INTO users (username, email, password_hash, balance, btc_balance, eth_balance, usdt_balance, status, ip_address, login_time, last_online, phone, country, register_date, created_at, assigned_admin_id)
                   VALUES (?, ?, ?, 0.0, 0.0, 0.0, 0.0, 'Online', ?, ?, ?, ?, ?, ?, ?, ?)''',
                (username, email, generate_password_hash(password, method='scrypt'), request.remote_addr, now_str, now_str, phone, country, now_str, now_str, assigned_admin_id))"""

if bad_insert_users in content:
    content = content.replace(bad_insert_users, good_insert_users, 1)
    print("Patched: INSERT INTO users column/value alignment")
else:
    print("Skipped INSERT INTO users fix (already patched or not found)")

bad_subadmin_insert = 'cur.execute(\'INSERT INTO users (username, email, password_hash, role, balance, usdt_balance, escrow_balance, account_status) VALUES (?, ?, ?, "subadmin", 0, 0, 0, "active"),'
good_subadmin_insert = "cur.execute('INSERT INTO users (username, email, password_hash, role, balance, usdt_balance, escrow_balance, account_status) VALUES (?, ?, ?, \\'subadmin\\', 0, 0, 0, \\'active\\'),"

if bad_subadmin_insert in content:
    content = content.replace(bad_subadmin_insert, good_subadmin_insert, 1)
    print("Patched: subadmin string literals")
else:
    print("Skipped subadmin string fix (already patched or not found)")

commented_main_block = """#if __name__ == '__main__':
#    init_db()

from waitress import serve
#    serve(app, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
"""
if commented_main_block in content:
    content = content.replace(commented_main_block, "", 1)
    print("Patched: removed commented __main__ block")

startup_hook = """def _safe_startup_init():
    try:
        init_db()
    except Exception as exc:
        print(f"Startup init_db notice: {exc}")

_safe_startup_init()

if __name__ == '__main__':"""

if "_safe_startup_init()" not in content and "if __name__ == '__main__':" in content:
    content = content.replace("if __name__ == '__main__':", startup_hook, 1)
    print("Patched: added _safe_startup_init()")

with open("app.py", "w", encoding="utf-8") as f:
    f.write(content)

print("Saved app.py successfully.")
