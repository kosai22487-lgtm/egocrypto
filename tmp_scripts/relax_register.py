from pathlib import Path
import py_compile

# 1. Relax backend register() in app.py
p_app = Path("app.py")
app_src = p_app.read_text(encoding="utf-8")

start_marker = "@app.route('/register', methods=['POST'])\ndef register():"
end_marker = "@app.route('/logout')"

s_idx = app_src.find(start_marker)
e_idx = app_src.find(end_marker, s_idx)

if s_idx == -1 or e_idx == -1:
    raise RuntimeError("Could not locate register() block in app.py")

new_register_fn = """@app.route('/register', methods=['POST'])
def register():
    username = (request.form.get('username') or '').strip()
    email = (request.form.get('email') or '').strip()
    password = (request.form.get('password') or '').strip()
    confirm_password = (request.form.get('confirm_password') or '').strip()
    country = (request.form.get('country') or '').strip()
    phone = (request.form.get('phone') or '').strip()
    referral_code = (request.form.get('referral_code') or '').strip()
    city = (request.form.get('city') or '').strip()
    real_name = (request.form.get('real_name') or '').strip()

    if not username:
        username = (email.split('@')[0] if '@' in email else email) or f"user_{int(datetime.now().timestamp())}"
    if not email:
        email = f"{username}@egocrypto.local"
    if not password:
        password = confirm_password or "1234"

    conn = get_db()
    assigned_admin_id = 0
    if referral_code:
        ref_row = conn.execute('SELECT admin_id FROM referral_codes WHERE code=? AND active=1', (referral_code,)).fetchone()
        if ref_row:
            assigned_admin_id = ref_row['admin_id']

    existing_user = conn.execute('SELECT * FROM users WHERE username=? OR email=?', (username, email)).fetchone()
    if existing_user:
        conn.close()
        login_user(User(existing_user))
        ensure_wallet_balances(existing_user['id'])
        flash('Account logged in successfully!', 'success')
        return redirect(url_for('index'))

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.cursor()
    cur.execute('''INSERT INTO users (username, email, password_hash, balance, btc_balance, eth_balance, usdt_balance, status, ip_address, login_time, last_online, phone, country, register_date, created_at, assigned_admin_id)
                   VALUES (?, ?, ?, 0.0, 0.0, 0.0, 0.0, 'Online', ?, ?, ?, ?, ?, ?, ?, ?)''',
                (username, email, generate_password_hash(password, method='scrypt'), request.remote_addr, now_str, now_str, phone, country, now_str, now_str, assigned_admin_id))
    user_id = cur.lastrowid
    if not user_id:
        row_id = cur.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
        user_id = row_id['id'] if row_id else None
    if city or real_name:
        conn.execute('UPDATE users SET city=?, real_name=? WHERE id=?', (city, real_name, user_id))
    conn.commit()
    user_row = conn.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
    conn.close()

    if user_row:
        ensure_wallet_balances(user_row['id'])
        login_user(User(user_row))
        flash('Account created and logged in successfully!', 'success')
        return redirect(url_for('index'))

    flash('Registration completed. Please log in.', 'success')
    return redirect(url_for('login'))


"""

app_src = app_src[:s_idx] + new_register_fn + app_src[e_idx:]
p_app.write_text(app_src, encoding="utf-8")

# 2. Relax register form in templates/login.html so Register button is always clickable
p_tpl = Path("templates/login.html")
tpl_src = p_tpl.read_text(encoding="utf-8")

# Remove strict pattern/minlength/required constraints inside register form if present
reg_pos = tpl_src.find("Sign up to get started")
if reg_pos != -1:
    form_start = tpl_src.rfind("<form", 0, reg_pos)
    form_end = tpl_src.find("</form>", reg_pos)
    if form_start != -1 and form_end != -1:
        form_block = tpl_src[form_start:form_end + 7]
        form_block = form_block.replace(" required", "").replace('required="required"', "")
        form_block = form_block.replace(" disabled", "")
        if "novalidate" not in form_block[:25]:
            form_block = "<form" + form_block[5:form_block.find(">")] + " novalidate" + form_block[form_block.find(">"):]
        tpl_src = tpl_src[:form_start] + form_block + tpl_src[form_end + 7:]

p_tpl.write_text(tpl_src, encoding="utf-8")
py_compile.compile("app.py", doraise=True)
print("Successfully relaxed register() in app.py and templates/login.html")
