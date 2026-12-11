from pathlib import Path
import py_compile

p_app = Path("app.py")
lines = p_app.read_text(encoding="utf-8").splitlines(keepends=True)

start = next(i for i, l in enumerate(lines) if l.startswith("def init_db("))
end = next(
    i for i in range(start + 1, len(lines))
    if lines[i].strip() and not lines[i].startswith((" ", "\t", "#"))
)

block = "".join(lines[start:end])
target = "    conn.commit()\n    conn.close()"
replacement = (
    "    if hasattr(conn, \"sync_sequences\"):\n"
    "        conn.sync_sequences()\n"
    "    conn.commit()\n"
    "    conn.close()"
)

if target not in block:
    raise RuntimeError(f"Could not find target block in init_db() ({start+1}..{end})")

lines[start:end] = [block.replace(target, replacement, 1)]
p_app.write_text("".join(lines), encoding="utf-8")

py_compile.compile("app.py", doraise=True)
print(f"Successfully wired conn.sync_sequences() inside init_db() ({start+1}..{end})")
