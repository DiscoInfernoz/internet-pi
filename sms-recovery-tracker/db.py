import sqlite3
import os
from datetime import date, datetime

DB_PATH = os.environ.get("DB_PATH", "/app/data/recovery.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT UNIQUE NOT NULL,
                registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active INTEGER DEFAULT 1,
                streak_start DATE,
                longest_streak INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS checkins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                check_in_date DATE NOT NULL,
                prompted_at TIMESTAMP,
                responded_at TIMESTAMP,
                is_clean INTEGER,
                FOREIGN KEY (user_id) REFERENCES users(id),
                UNIQUE (user_id, check_in_date)
            );
        """)


def register_user(phone):
    """Register a new user or reactivate an existing one.

    Returns True if this is a brand-new registration, False if reactivated.
    """
    today = date.today().isoformat()
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id, is_active FROM users WHERE phone = ?", (phone,)
        ).fetchone()

        if existing is None:
            conn.execute(
                "INSERT INTO users (phone, streak_start) VALUES (?, ?)",
                (phone, today),
            )
            conn.commit()
            return True

        # Reactivate and reset streak for returning user
        conn.execute(
            "UPDATE users SET is_active = 1, streak_start = ? WHERE phone = ?",
            (today, phone),
        )
        conn.commit()
        return False


def get_user(phone):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        return dict(row) if row else None


def get_all_active_users():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM users WHERE is_active = 1").fetchall()
        return [dict(r) for r in rows]


def deactivate_user(phone):
    with get_db() as conn:
        conn.execute("UPDATE users SET is_active = 0 WHERE phone = ?", (phone,))
        conn.commit()


def get_current_streak(streak_start):
    """Return number of clean days since streak_start (inclusive of start day)."""
    if not streak_start:
        return 0
    start = date.fromisoformat(streak_start)
    return (date.today() - start).days


def reset_streak(user_id):
    """Reset streak to today, preserving longest_streak if current was higher."""
    today = date.today().isoformat()
    with get_db() as conn:
        user = conn.execute(
            "SELECT streak_start, longest_streak FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if user and user["streak_start"]:
            current = (date.today() - date.fromisoformat(user["streak_start"])).days
            if current > (user["longest_streak"] or 0):
                conn.execute(
                    "UPDATE users SET longest_streak = ? WHERE id = ?",
                    (current, user_id),
                )
        conn.execute(
            "UPDATE users SET streak_start = ? WHERE id = ?", (today, user_id)
        )
        conn.commit()


def log_checkin(user_id, is_clean, check_in_date=None):
    if check_in_date is None:
        check_in_date = date.today().isoformat()
    now = datetime.now().isoformat()
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO checkins (user_id, check_in_date, responded_at, is_clean)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, check_in_date) DO UPDATE SET
                responded_at = excluded.responded_at,
                is_clean = excluded.is_clean
            """,
            (user_id, check_in_date, now, 1 if is_clean else 0),
        )
        conn.commit()


def mark_checkin_prompted(user_id, check_in_date=None):
    if check_in_date is None:
        check_in_date = date.today().isoformat()
    now = datetime.now().isoformat()
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO checkins (user_id, check_in_date, prompted_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, check_in_date) DO UPDATE SET
                prompted_at = excluded.prompted_at
            """,
            (user_id, check_in_date, now),
        )
        conn.commit()


def has_pending_checkin(user_id):
    """Return True if today's check-in was sent but not yet answered."""
    today = date.today().isoformat()
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT id FROM checkins
            WHERE user_id = ?
              AND check_in_date = ?
              AND prompted_at IS NOT NULL
              AND responded_at IS NULL
            """,
            (user_id, today),
        ).fetchone()
        return row is not None
