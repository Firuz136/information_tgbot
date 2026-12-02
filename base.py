import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / 'info_bot.db'


def init_db():
    db = sqlite3.connect(DB_PATH)
    cursor = db.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id INTEGER NOT NULL,
        category TEXT NOT NULL,
        query TEXT NOT NULL,
        result TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    db.commit()
    db.close()


def save_history(chat_id, category, query, result):
    db = sqlite3.connect(DB_PATH)
    cursor = db.cursor()
    cursor.execute(
        'INSERT INTO history(chat_id, category, query, result) VALUES (?, ?, ?, ?)',
        (chat_id, category, query, result)
    )
    db.commit()
    db.close()


def get_history(chat_id):
    db = sqlite3.connect(DB_PATH)
    cursor = db.cursor()
    cursor.execute(
        'SELECT category, query, result FROM history WHERE chat_id = ? ORDER BY id DESC LIMIT 10',
        (chat_id,)
    )
    rows = cursor.fetchall()
    db.close()
    return rows
