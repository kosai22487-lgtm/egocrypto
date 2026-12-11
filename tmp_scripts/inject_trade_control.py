import re

with open('app.py', 'r', encoding='utf-8') as f:
    content = f.read()

new_code = """        elif action == 'set_result':
            if admin_role == 'admin':
                forced = request.form.get('forced_result', 'auto')
                if forced in ['auto', 'win', 'loss'] and user_id:
                    cur = conn.cursor()
                    existing = cur.execute('SELECT id FROM admin_settings WHERE user_id=?', (user_id,)).fetchone()
                    if existing:
                        cur.execute('UPDATE admin_settings SET forced_result=? WHERE user_id=?', (forced, user_id))
                    else:
                        cur.execute('INSERT INTO admin_settings (user_id, forced_result) VALUES (?, ?)', (user_id, forced))
                    conn.commit()

"""

# Find the create_subadmin block to inject before it, regardless of exact spaces
pattern = r"( +elif action == 'create_subadmin':)"

if "action == 'set_result'" not in content:
    new_content, count = re.subn(pattern, new_code + r"\1", content, count=1)
    if count > 0:
        with open('app.py', 'w', encoding='utf-8') as f:
            f.write(new_content)
        print("SUCCESS: Injected set_result handler into app.py.")
    else:
        print("WARNING: Could not find the target location.")
else:
    print("WARNING: Handler already exists in the file.")
