import sqlite3, hashlib, secrets, os
from datetime import date, timedelta
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mentor.db")
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()
def init_db():
    conn = get_conn()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, email TEXT NOT NULL, password TEXT NOT NULL,
        language TEXT DEFAULT 'Python', created_at TEXT DEFAULT (datetime('now')));
    CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
        created_at TEXT DEFAULT (datetime('now')));
    CREATE TABLE IF NOT EXISTS quiz_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id),
        title TEXT, score INTEGER, total INTEGER, accuracy REAL, xp INTEGER,
        created_at TEXT DEFAULT (date('now')));
    CREATE TABLE IF NOT EXISTS chat_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id),
        role TEXT, content TEXT, created_at TEXT DEFAULT (datetime('now')));
    """)
    # Seed Admin User (AIOT / 123456)
    conn.execute("INSERT OR IGNORE INTO users (name, email, password, language) VALUES (?, ?, ?, ?)",
                 ("AIOT", "aiot@admin.local", hash_pw("123456"), "Python"))
    conn.commit(); conn.close()
def create_user(name, email, password):
    conn = get_conn()
    try:
        cur = conn.execute("INSERT INTO users (name,email,password) VALUES (?,?,?)", (name, email, hash_pw(password)))
        conn.commit(); uid = cur.lastrowid
    except sqlite3.IntegrityError:
        conn.close(); return None
    conn.close(); return get_user_by_id(uid)
def verify_user(email, password):
    conn = get_conn()
    row = conn.execute("SELECT id,name,email,language FROM users WHERE email=? AND password=?", (email, hash_pw(password))).fetchone()
    conn.close(); return row
def get_user_by_id(uid):
    conn = get_conn()
    row = conn.execute("SELECT id,name,email,language,created_at FROM users WHERE id=?", (uid,)).fetchone()
    conn.close(); return row
def get_user_by_email(email):
    conn = get_conn()
    row = conn.execute("SELECT id,name,email,language,created_at FROM users WHERE email=?", (email,)).fetchone()
    conn.close(); return row
def list_users():
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT id, name, email, language, created_at FROM users ORDER BY id")]
    conn.close(); return rows
def list_users_with_work():
    users = list_users()
    for user in users:
        s = stats(user["id"])
        user["quizzes"] = s["quizzes"]
        user["accuracy"] = s["accuracy"]
        user["xp"] = s["xp"]
        user["total"] = s["total"]
    return users
def create_token(uid):
    token = secrets.token_hex(24)
    conn = get_conn(); conn.execute("INSERT INTO sessions (token,user_id) VALUES (?,?)", (token, uid))
    conn.commit(); conn.close(); return token
def user_from_token(token):
    if not token: return None
    conn = get_conn()
    row = conn.execute("SELECT user_id FROM sessions WHERE token=?", (token,)).fetchone()
    conn.close()
    return get_user_by_id(row["user_id"]) if row else None
def update_user(uid, name=None, email=None, language=None):
    conn = get_conn()
    if name is not None: conn.execute("UPDATE users SET name=? WHERE id=?", (name, uid))
    if email is not None: conn.execute("UPDATE users SET email=? WHERE id=?", (email, uid))
    if language is not None: conn.execute("UPDATE users SET language=? WHERE id=?", (language, uid))
    conn.commit(); conn.close(); return get_user_by_id(uid)
def add_quiz_result(uid, title, score, total):
    acc = round(100 * score / total) if total else 0
    conn = get_conn()
    conn.execute("INSERT INTO quiz_results (user_id,title,score,total,accuracy,xp) VALUES (?,?,?,?,?,?)",
                 (uid, title, score, total, acc, score * 10))
    conn.commit(); conn.close(); return acc
def compute_streak(dates):
    if not dates: return 0
    ds = sorted({date.fromisoformat(d) for d in dates}, reverse=True)
    if ds[0] < date.today() - timedelta(days=1): return 0
    streak, expected = 0, ds[0]
    for d in ds:
        if d == expected: streak += 1; expected = d - timedelta(days=1)
        elif d < expected: break
    return streak
def stats(uid):
    conn = get_conn()
    row = conn.execute("SELECT COUNT(*) q, COALESCE(SUM(score),0) c, COALESCE(SUM(total),0) t, COALESCE(SUM(xp),0) x FROM quiz_results WHERE user_id=?", (uid,)).fetchone()
    dates = [r["created_at"] for r in conn.execute("SELECT DISTINCT created_at FROM quiz_results WHERE user_id=?", (uid,))]
    history = [dict(r) for r in conn.execute("SELECT title,score,total,accuracy,xp,created_at FROM quiz_results WHERE user_id=? ORDER BY id", (uid,))]
    conn.close()
    return {"quizzes": row["q"], "correct": row["c"], "total": row["t"], "xp": row["x"],
            "accuracy": round(100 * row["c"] / row["t"]) if row["t"] else 0,
            "streak": compute_streak(dates), "history": history}
def add_chat(uid, role, content):
    conn = get_conn(); conn.execute("INSERT INTO chat_messages (user_id,role,content) VALUES (?,?,?)", (uid, role, content))
    conn.commit(); conn.close()
def chat_history(uid, limit=50):
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT role,content FROM chat_messages WHERE user_id=? ORDER BY id DESC LIMIT ?", (uid, limit))]
    conn.close(); return list(reversed(rows))
def reset_progress(uid):
    conn = get_conn()
    conn.execute("DELETE FROM quiz_results WHERE user_id=?", (uid,))
    conn.execute("DELETE FROM chat_messages WHERE user_id=?", (uid,))
    conn.commit(); conn.close()