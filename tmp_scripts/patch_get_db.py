with open('app.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
skip = False
for line in lines:
    if line.startswith("def get_db():"):
        skip = True
        new_lines.append("def get_db():\n")
        new_lines.append("    from db_adapter import get_db_connection\n")
        new_lines.append("    return get_db_connection()\n")
        continue
    
    if skip:
        # Skip the old get_db body until the next def/class at top level
        if line.startswith("def ") or line.startswith("class ") or line.startswith("@app.route"):
            skip = False
        else:
            continue
            
    new_lines.append(line)

with open('app.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)
print("SUCCESS: app.py get_db() replaced with db_adapter.")
