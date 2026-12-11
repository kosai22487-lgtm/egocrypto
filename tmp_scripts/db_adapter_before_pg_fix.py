import os
import sqlite3
import psycopg2
import psycopg2.extras
import re

class PostgresCursor:
    def __init__(self, conn):
        self._conn = conn
        self._cur = conn._pg_conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
        self.lastrowid = None

    def execute(self, sql, params=None):
        sql = sql.strip()
        upper = sql.upper()
        
        # Translate SQLite syntax to Postgres
        sql = sql.replace('?', '%s')
        sql = re.sub(r'INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT', 'SERIAL PRIMARY KEY', sql, flags=re.IGNORECASE)
        sql = re.sub(r'INSERT\s+OR\s+REPLACE\s+INTO', 'INSERT INTO', sql, flags=re.IGNORECASE)
        sql = re.sub(r'INSERT\s+OR\s+IGNORE\s+INTO', 'INSERT INTO', sql, flags=re.IGNORECASE)
        
        # Ignore PRAGMA commands
        if upper.startswith('PRAGMA'):
            return self

        is_insert = upper.startswith('INSERT')
        
        # Handle ON CONFLICT for INSERT OR REPLACE
        if is_insert and 'ON CONFLICT' not in upper:
            if 'INSERT INTO settings' in sql or 'INSERT INTO admin_settings' in sql or 'INSERT INTO deposit_addresses' in sql:
                if 'key' in sql:
                    sql = sql.rstrip().rstrip(';') + ' ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value'
                elif 'user_id' in sql and 'forced_result' in sql:
                    sql = sql.rstrip().rstrip(';') + ' ON CONFLICT (user_id) DO UPDATE SET forced_result = EXCLUDED.forced_result'
                elif 'coin' in sql:
                    sql = sql.rstrip().rstrip(';') + ' ON CONFLICT (coin) DO UPDATE SET address = EXCLUDED.address'

        # Add RETURNING id if it's a standard INSERT
        if is_insert and 'RETURNING' not in upper and 'ON CONFLICT' not in upper:
            no_id_tables = ['user_profiles', 'passcodes', 'deposit_addresses', 'settings', 'chat_read_status', 'wishlist', 'admin_settings']
            if not any(t in sql.lower() for t in no_id_tables):
                sql = sql.rstrip().rstrip(';') + ' RETURNING id'

        try:
            if params:
                self._cur.execute(sql, params)
            else:
                self._cur.execute(sql)

            if is_insert and 'RETURNING' in sql:
                try:
                    row = self._cur.fetchone()
                    if row: self.lastrowid = row[0]
                except:
                    pass
        except Exception as e:
            # On error, rollback the connection to avoid aborted states
            try:
                self._conn._pg_conn.rollback()
                self._cur = self._conn._pg_conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
            except:
                pass
            raise e
        return self

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def __iter__(self):
        return iter(self._cur)

    def close(self):
        self._cur.close()

class PostgresConnection:
    def __init__(self, db_url):
        self._pg_conn = psycopg2.connect(db_url)
        self.row_factory = None

    def cursor(self):
        return PostgresCursor(self)

    def execute(self, sql, params=None):
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def commit(self):
        self._pg_conn.commit()

    def rollback(self):
        self._pg_conn.rollback()

    def close(self):
        self._pg_conn.close()

    def __getattr__(self, name):
        return getattr(self._pg_conn, name)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.rollback()
        else:
            self.commit()

def get_db_connection():
    DATABASE_URL = os.environ.get('DATABASE_URL')
    if DATABASE_URL:
        return PostgresConnection(DATABASE_URL)
    else:
        # Fallback to SQLite for local testing
        conn = sqlite3.connect('egocrypto.db')
        conn.row_factory = sqlite3.Row
        return conn
