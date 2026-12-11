from pathlib import Path
import py_compile

p = Path("app.py")
src = p.read_text(encoding="utf-8")

# 1. Remove temporary 405 handler block if present
start_405 = "# === ADMIN 405 HANDLER START ==="
end_405 = "# === ADMIN 405 HANDLER END ==="
if start_405 in src and end_405 in src:
    s_idx = src.index(start_405)
    e_idx = src.index(end_405) + len(end_405)
    src = src[:s_idx] + src[e_idx:]

# 2. Ensure POST on /admin/dashboard follows Post-Redirect-Get (PRG)
target_render = """    return render_template('admin.html',
                           users=users,
                           addresses=addresses,
                           deposit_requests=deposit_requests,
                           withdraw_requests=withdraw_requests,
                           is_superadmin=(admin_role == 'admin'),
                           subadmins=subadmins,
                           settings=settings,
                           referral_codes=referral_codes,
                           kyc_pending=kyc_pending,
                           debit_cards=debit_cards,
                           bank_accounts=bank_accounts)"""

prg_replacement = """    if request.method == 'POST':
        return redirect(url_for('admin_dashboard'))

""" + target_render

if target_render in src and "if request.method == 'POST':\n        return redirect(url_for('admin_dashboard'))" not in src:
    src = src.replace(target_render, prg_replacement, 1)

p.write_text(src, encoding="utf-8")
py_compile.compile("app.py", doraise=True)
print("Successfully polished app.py to clean standard")
