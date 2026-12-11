import sqlite3
import os

def check_db():
    if not os.path.exists('egocrypto.db'):
        print("ERROR: egocrypto.db not found.")
        return

    conn = sqlite3.connect('egocrypto.db')
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    print("=" * 50)
    print("DATABASE INTEGRITY CHECK REPORT")
    print("=" * 50)

    # 1. Check Tables
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r['name'] for r in cur.fetchall()]
    print(f"\n[1] TABLES FOUND ({len(tables)}):")
    print(", ".join(tables))

    # 2. Admin Users
    try:
        cur.execute("SELECT id, username, role FROM users WHERE role IN ('admin', 'subadmin')")
        admins = cur.fetchall()
        print(f"\n[2] ADMIN USERS ({len(admins)}):")
        for a in admins:
            print(f"    - ID: {a['id']} | {a['username']} ({a['role']})")
    except Exception as e:
        print(f"    Error checking admins: {e}")

    # 3. Deposit Addresses
    try:
        cur.execute("SELECT coin, address FROM deposit_addresses")
        addrs = cur.fetchall()
        print(f"\n[3] DEPOSIT ADDRESSES ({len(addrs)}):")
        for a in addrs:
            print(f"    - {a['coin']}: {a['address']}")
    except Exception as e:
        print(f"    Error: {e}")

    # 4. Settings
    try:
        cur.execute("SELECT key, value FROM settings")
        settings = cur.fetchall()
        print(f"\n[4] GLOBAL SETTINGS ({len(settings)}):")
        for s in settings:
            print(f"    - {s['key']}: {s['value']}")
    except Exception as e:
        print(f"    Error: {e}")

    # 5. User Count
    try:
        cur.execute("SELECT COUNT(*) as c FROM users")
        print(f"\n[5] TOTAL USERS: {cur.fetchone()['c']}")
    except:
        pass

    # 6. KYC Records
    try:
        cur.execute("SELECT COUNT(*) as c FROM users WHERE kyc_status IN ('pending', 'approved')")
        print(f"[6] KYC RECORDS: {cur.fetchone()['c']}")
    except:
        pass

    # 7. Deposit Requests
    try:
        cur.execute("SELECT COUNT(*) as c FROM deposit_requests")
        print(f"[7] DEPOSIT REQUESTS: {cur.fetchone()['c']}")
    except:
        pass

    # 8. Withdraw Requests
    try:
        cur.execute("SELECT COUNT(*) as c FROM withdraw_requests")
        print(f"[8] WITHDRAW REQUESTS: {cur.fetchone()['c']}")
    except:
        pass

    # 9. Trade Control Settings
    try:
        cur.execute("SELECT user_id, forced_result FROM admin_settings")
        tc = cur.fetchall()
        print(f"\n[9] TRADE CONTROL SETTINGS ({len(tc)}):")
        for t in tc:
            print(f"    - User ID {t['user_id']}: {t['forced_result']}")
    except Exception as e:
        print(f"    Error: {e}")

    # 10. Active Trades
    try:
        cur.execute("SELECT COUNT(*) as c FROM trades WHERE status='pending'")
        print(f"\n[10] ACTIVE (PENDING) TRADES: {cur.fetchone()['c']}")
    except:
        pass

    print("\n" + "=" * 50)
    print("CHECK COMPLETE")
    print("=" * 50)
    conn.close()

if __name__ == '__main__':
    check_db()
