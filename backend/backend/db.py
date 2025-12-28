import os
import psycopg2
from psycopg2.extras import RealDictCursor
import json

DATABASE_URL = os.environ.get('DATABASE_URL')

def get_db_connection():
    return psycopg2.connect(DATABASE_URL)

def init_db():
    conn = get_db_connection()
    cur = conn.cursor()
    # Rooms table
    cur.execute('''
        CREATE TABLE IF NOT EXISTS rooms (
            room_id TEXT PRIMARY KEY,
            state JSONB,
            auth JSONB
        )
    ''')
    # History table
    cur.execute('''
        CREATE TABLE IF NOT EXISTS history (
            id SERIAL PRIMARY KEY,
            room_id TEXT,
            final_state JSONB,
            completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    cur.close()
    conn.close()

def save_room(room_id, state, auth):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''
        INSERT INTO rooms (room_id, state, auth)
        VALUES (%s, %s, %s)
        ON CONFLICT (room_id) DO UPDATE SET state = %s, auth = %s
    ''', (room_id, json.dumps(state), json.dumps(auth), json.dumps(state), json.dumps(auth)))
    conn.commit()
    cur.close()
    conn.close()

def load_rooms():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute('SELECT * FROM rooms')
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return {row['room_id']: {'state': row['state'], 'auth': row['auth']} for row in rows}

def add_history(room_id, final_state):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('''
        INSERT INTO history (room_id, final_state)
        VALUES (%s, %s)
    ''', (room_id, json.dumps(final_state)))
    conn.commit()
    cur.close()
    conn.close()

def get_history():
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute('SELECT * FROM history ORDER BY completed_at DESC')
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows
