from pathlib import Path
import py_compile

p = Path("app.py")
src = p.read_text(encoding="utf-8")

start_tag = "# === CLEAN ADMIN ACTION GET REDIRECTS START ==="
end_tag = "# === CLEAN ADMIN ACTION GET REDIRECTS END ==="

if start_tag in src:
    s_idx = src.index(start_tag)
    e_idx = src.index(end_tag) + len(end_tag)
    src = src[:s_idx] + src[e_idx:]

block = f"""{start_tag}
def _admin_get_redirect():
    if not session.get("is_admin_logged"):
        return redirect(url_for("admin_login_page"))
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/approve-kyc/<int:user_id>", methods=["GET"])
def admin_approve_kyc_get(user_id):
    return _admin_get_redirect()

@app.route("/admin/reject-kyc/<int:user_id>", methods=["GET"])
def admin_reject_kyc_get(user_id):
    return _admin_get_redirect()

@app.route("/admin/approve-deposit/<int:req_id>", methods=["GET"])
def admin_approve_deposit_get(req_id):
    return _admin_get_redirect()

@app.route("/admin/reject-deposit/<int:req_id>", methods=["GET"])
def admin_reject_deposit_get(req_id):
    return _admin_get_redirect()

@app.route("/admin/approve-withdraw/<int:req_id>", methods=["GET"])
def admin_approve_withdraw_get(req_id):
    return _admin_get_redirect()

@app.route("/admin/reject-withdraw/<int:req_id>", methods=["GET"])
def admin_reject_withdraw_get(req_id):
    return _admin_get_redirect()
{end_tag}
"""

anchor = "if __name__ == '__main__':"
if anchor in src:
    src = src.replace(anchor, block + "\n" + anchor, 1)
else:
    src = src + "\n" + block

p.write_text(src, encoding="utf-8")
py_compile.compile("app.py", doraise=True)
print("Successfully added clean GET redirects and checked app.py")
