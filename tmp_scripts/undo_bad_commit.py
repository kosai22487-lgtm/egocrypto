with open('app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# မှားယွင်းစွာ ထည့်သွင်းမိတဲ့ ကုတ်လေးကို ဖျက်မယ်
bad_code = """            if not assigned or assigned['assigned_admin_id'] != admin_id:
                conn.close()

        conn.commit()
        return redirect(url_for('admin_dashboard'))
"""

good_code = """            if not assigned or assigned['assigned_admin_id'] != admin_id:
                conn.close()

"""

if bad_code in content:
    content = content.replace(bad_code, good_code)
    with open('app.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("SUCCESS: Removed wrongly injected commit and redirect.")
else:
    print("WARNING: Could not find the exact bad code block.")
