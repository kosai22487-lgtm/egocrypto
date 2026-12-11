with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
skip_next = False
for i, line in enumerate(lines):
    # မှားယွင်းနေတဲ့ commit နဲ့ return redirect ကို ဖျက်မယ်
    if "conn.commit()" in line and "return redirect(url_for('admin_dashboard'))" in lines[i+1]:
        continue
    if "return redirect(url_for('admin_dashboard'))" in line and "conn.commit()" in lines[i-1]:
        continue
        
    new_lines.append(line)

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)
print("SUCCESS: Removed premature return statement.")
