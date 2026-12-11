import re

with open('app.py', 'r', encoding='utf-8') as f:
    content = f.read()

new_handlers = """
        if action == 'update_address':
            coin = request.form.get('coin')
            new_address = request.form.get('new_address')
            if coin and new_address:
                cur = conn.cursor()
                cur.execute('UPDATE deposit_addresses SET address=? WHERE coin=?', (new_address, coin))
                if cur.rowcount == 0:
                    cur.execute('INSERT INTO deposit_addresses (coin, address) VALUES (?, ?)', (coin, new_address))
                conn.commit()

        if action == 'update_settings':
            telegram = request.form.get('telegram_link')
            whatsapp = request.form.get('whatsapp_number')
            if telegram is not None:
                cur = conn.cursor()
                cur.execute('UPDATE admin_settings SET value=? WHERE key=?', (telegram, 'telegram_link'))
                if cur.rowcount == 0:
                    cur.execute('INSERT INTO admin_settings (key, value) VALUES (?, ?)', ('telegram_link', telegram))
            if whatsapp is not None:
                cur = conn.cursor()
                cur.execute('UPDATE admin_settings SET value=? WHERE key=?', (whatsapp, 'whatsapp_number'))
                if cur.rowcount == 0:
                    cur.execute('INSERT INTO admin_settings (key, value) VALUES (?, ?)', ('whatsapp_number', whatsapp))
            conn.commit()

        if action in ['add_balance', 'take_balance']:"""

target = "        if action in ['add_balance', 'take_balance']:"

if target in content and "action == 'update_address'" not in content:
    content = content.replace(target, new_handlers)
    with open('app.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("SUCCESS: Injected update_address and update_settings handlers.")
else:
    print("WARNING: Target not found or handlers already exist.")
