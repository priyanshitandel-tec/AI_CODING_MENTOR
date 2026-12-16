import os
import sqlite3

from database import create_user, list_users


def test_list_users_returns_rows():
    conn = sqlite3.connect(os.path.join(os.path.dirname(__file__), 'mentor.db'))
    conn.execute("DELETE FROM users")
    conn.execute(
        "INSERT INTO users (name, email, password, language) VALUES (?, ?, ?, ?)",
        ("AIOT", "admin@aiot.com", "123456", "Python"),
    )
    conn.execute(
        "INSERT INTO users (name, email, password, language) VALUES (?, ?, ?, ?)",
        ("Alice", "alice@example.com", "pass123", "Java"),
    )
    conn.commit()
    conn.close()

    users = list_users()
    assert len(users) >= 2
    assert any(u["name"] == "AIOT" for u in users)
    assert any(u["email"] == "alice@example.com" for u in users)


def test_duplicate_emails_are_allowed():
    conn = sqlite3.connect(os.path.join(os.path.dirname(__file__), 'mentor.db'))
    conn.execute("DELETE FROM users")
    conn.commit()
    conn.close()

    first_user = create_user("Alice", "same@example.com", "pass123")
    second_user = create_user("Bob", "same@example.com", "pass456")

    assert first_user is not None
    assert second_user is not None
    assert len(list_users()) >= 2
