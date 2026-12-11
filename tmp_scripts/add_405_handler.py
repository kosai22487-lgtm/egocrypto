from pathlib import Path
import py_compile

p = Path("app.py")
src = p.read_text(encoding="utf-8")

start_tag = "# === ADMIN 405 HANDLER START ==="
end_tag = "# === ADMIN 405 HANDLER END ==="

if start_tag in src:
    s_idx = src.index(start_tag)
    e_idx = src.index(end_tag) + len(end_tag)
    src = src[:s_idx] + src[e_idx:]

handler_block = f"""{start_tag}
@app.errorhandler(405)
def handle_method_not_allowed(e):
    path = request.path or ""
    if path.startswith("/api/"):
        return jsonify({{"ok": False, "error": "Method not allowed"}}), 405
    if path.startswith("/admin") and session.get("is_admin_logged"):
        return redirect(url_for("admin_dashboard"))
    return redirect(url_for("admin_login_page")) if path.startswith("/admin") else ("Method Not Allowed", 405)
{end_tag}
"""

anchor = "if __name__ == '__main__':"
if anchor in src:
    src = src.replace(anchor, handler_block + "\n" + anchor, 1)
else:
    src = src + "\n" + handler_block

p.write_text(src, encoding="utf-8")
py_compile.compile("app.py", doraise=True)
print("Successfully added 405 handler and checked app.py")
