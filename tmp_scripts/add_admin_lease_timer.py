from pathlib import Path
import py_compile
import re

p = Path("app.py")
src = p.read_text(encoding="utf-8")

marker_start = "# === ADMIN LEASE TIMER START ==="
marker_end = "# === ADMIN LEASE TIMER END ==="

if marker_start in src:
    start_idx = src.index(marker_start)
    end_idx = src.index(marker_end) + len(marker_end)
    src = src[:start_idx] + src[end_idx:]

helper_block = f"""{marker_start}
from datetime import datetime, timedelta, timezone
import os

LEASE_MIN_PW_LEN = 12
LEASE_DEFAULT_WARNING_DAYS = 3

def _get_setting_val(conn, key, default=""):
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    if not row:
        return default
    val = row["value"] if isinstance(row, dict) or hasattr(row, "__getitem__") else row[0]
    return val if val is not None else default

def _set_setting_val(conn, key, value):
    existing = conn.execute("SELECT key FROM settings WHERE key=?", (key,)).fetchone()
    if existing:
        conn.execute("UPDATE settings SET value=? WHERE key=?", (str(value), key))
    else:
        conn.execute("INSERT INTO settings (key, value) VALUES (?, ?)", (str(key), str(value)))

def _verify_lease_password(conn, raw_pw):
    pw = (raw_pw or "").strip()
    if not pw:
        return False, "Password is required."
    env_master = os.environ.get("ADMIN_LEASE_MASTER_PASSWORD", "").strip()
    stored_hash = _get_setting_val(conn, "admin_lease_pw_hash", "").strip()

    if env_master:
        if pw != env_master:
            return False, "Invalid lease master password."
        if len(pw) < LEASE_MIN_PW_LEN:
            return False, f"Lease password must be at least {{LEASE_MIN_PW_LEN}} characters."
        return True, "OK"

    if stored_hash:
        if check_password_hash(stored_hash, pw):
            return True, "OK"
        return False, "Invalid lease password."

    if len(pw) < LEASE_MIN_PW_LEN:
        return False, f"Please set a long password of at least {{LEASE_MIN_PW_LEN}} characters."
    _set_setting_val(conn, "admin_lease_pw_hash", generate_password_hash(pw, method="scrypt"))
    return True, "OK"

def get_admin_lease_status(conn=None):
    close_conn = False
    if conn is None:
        conn = get_db()
        close_conn = True
    try:
        expires_str = _get_setting_val(conn, "admin_lease_expires_at", "").strip()
        warn_raw = _get_setting_val(conn, "admin_lease_warning_days", str(LEASE_DEFAULT_WARNING_DAYS)).strip()
        try:
            warning_days = max(1, int(warn_raw))
        except Exception:
            warning_days = LEASE_DEFAULT_WARNING_DAYS

        has_password = bool(_get_setting_val(conn, "admin_lease_pw_hash", "").strip() or os.environ.get("ADMIN_LEASE_MASTER_PASSWORD", "").strip())

        if not expires_str:
            return {{
                "active": False,
                "expired": False,
                "warning": False,
                "expires_at": "",
                "warning_days": warning_days,
                "remaining_seconds": None,
                "remaining_days": None,
                "has_password": has_password,
            }}

        try:
            exp_dt = datetime.fromisoformat(expires_str)
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
        except Exception:
            return {{
                "active": False,
                "expired": False,
                "warning": False,
                "expires_at": expires_str,
                "warning_days": warning_days,
                "remaining_seconds": None,
                "remaining_days": None,
                "has_password": has_password,
            }}

        now_dt = datetime.now(timezone.utc)
        rem_sec = int((exp_dt - now_dt).total_seconds())
        expired = rem_sec <= 0
        rem_days = max(0.0, rem_sec / 86400.0)
        warning = (not expired) and (rem_days <= warning_days)

        return {{
            "active": True,
            "expired": expired,
            "warning": warning,
            "expires_at": exp_dt.isoformat(),
            "warning_days": warning_days,
            "remaining_seconds": max(0, rem_sec),
            "remaining_days": round(rem_days, 2),
            "has_password": has_password,
        }}
    finally:
        if close_conn:
            conn.close()

@app.route("/api/admin/lease-timer", methods=["GET", "POST"])
def api_admin_lease_timer():
    if not session.get("is_admin_logged"):
        return jsonify({{"ok": False, "error": "Admin login required."}}), 401

    conn = get_db()
    try:
        if request.method == "GET":
            return jsonify({{"ok": True, "lease": get_admin_lease_status(conn)}})

        data = request.get_json(silent=True) or request.form or {{}}
        action = (data.get("action") or "set").strip().lower()
        lease_pw = data.get("lease_password") or ""

        ok_pw, pw_msg = _verify_lease_password(conn, lease_pw)
        if not ok_pw:
            return jsonify({{"ok": False, "error": pw_msg}}), 403

        if action == "clear":
            _set_setting_val(conn, "admin_lease_expires_at", "")
            conn.commit()
            return jsonify({{"ok": True, "message": "Admin lease timer cleared.", "lease": get_admin_lease_status(conn)}})

        if action in ("set", "reset"):
            try:
                days = int(data.get("days", 30))
            except Exception:
                return jsonify({{"ok": False, "error": "Days must be a valid integer."}}), 400
            if days < 1 or days > 3650:
                return jsonify({{"ok": False, "error": "Days must be between 1 and 3650."}}), 400

            try:
                warning_days = int(data.get("warning_days", _get_setting_val(conn, "admin_lease_warning_days", str(LEASE_DEFAULT_WARNING_DAYS))))
            except Exception:
                warning_days = LEASE_DEFAULT_WARNING_DAYS
            warning_days = max(1, min(warning_days, 365))

            exp_dt = datetime.now(timezone.utc) + timedelta(days=days)
            _set_setting_val(conn, "admin_lease_expires_at", exp_dt.isoformat())
            _set_setting_val(conn, "admin_lease_warning_days", str(warning_days))
            conn.commit()
            return jsonify({{
                "ok": True,
                "message": f"Admin lease timer set for {{days}} day(s).",
                "lease": get_admin_lease_status(conn),
            }})

        return jsonify({{"ok": False, "error": "Unsupported action."}}), 400
    finally:
        conn.close()
{marker_end}
"""

target_route = "@app.route('/api/admin/settings', methods=['POST'])"
if target_route not in src:
    raise RuntimeError("Could not find /api/admin/settings route in app.py")

src = src.replace(target_route, helper_block + "\n" + target_route, 1)

# Insert cleanly right after "def before_request():\n"
m = re.search(r"def before_request\(\):\s*\n", src)
if not m:
    raise RuntimeError("Could not find def before_request(): in app.py")

indent = "    "
guard_code = (
    f"{indent}# === ADMIN LEASE EXPIRY GUARD START ===\n"
    f"{indent}if session.get('is_admin_logged'):\n"
    f"{indent}    _p = request.path or ''\n"
    f"{indent}    if (_p.startswith('/admin') or _p.startswith('/api/admin')) and _p not in ('/admin/login', '/admin/logout', '/api/admin/lease-timer'):\n"
    f"{indent}        _lc = get_db()\n"
    f"{indent}        try:\n"
    f"{indent}            _ls = get_admin_lease_status(_lc)\n"
    f"{indent}        finally:\n"
    f"{indent}            _lc.close()\n"
    f"{indent}        if _ls.get('expired'):\n"
    f"{indent}            if _p.startswith('/api/'):\n"
    f"{indent}                return jsonify({{'ok': False, 'error': 'Admin dashboard lease expired.', 'lease': _ls}}), 423\n"
    f"{indent}            return (\n"
    f"{indent}                \"<div style='font-family:sans-serif;max-width:520px;margin:60px auto;padding:28px;border-radius:14px;background:#111827;color:#f9fafb;border:1px solid #ef4444'>\"\n"
    f"{indent}                \"<h2 style='margin-top:0;color:#f87171'>Admin Dashboard Lease Expired</h2>\"\n"
    f"{indent}                \"<p>Admin dashboard access period has ended. Main user platform remains unaffected.</p>\"\n"
    f"{indent}                \"<p style='font-size:13px;color:#9ca3af'>To renew or reset the lease timer with your long password, send a POST request to <code>/api/admin/lease-timer</code>.</p>\"\n"
    f"{indent}                \"<p><a href='/admin/logout' style='color:#60a5fa'>Logout Admin Session</a></p>\"\n"
    f"{indent}                \"</div>\", 423\n"
    f"{indent}            )\n"
    f"{indent}# === ADMIN LEASE EXPIRY GUARD END ===\n"
)

insert_at = m.end()
src = src[:insert_at] + guard_code + src[insert_at:]

p.write_text(src, encoding="utf-8")
py_compile.compile("app.py", doraise=True)
print("Successfully updated and syntax-checked app.py")
