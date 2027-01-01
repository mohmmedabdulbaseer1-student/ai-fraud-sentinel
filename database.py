import sqlite3
from datetime import datetime, timedelta

DB_NAME = "sentinel.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            recipient_id TEXT NOT NULL,
            amount REAL NOT NULL,
            device_id TEXT NOT NULL,
            decision TEXT NOT NULL,
            risk_score INTEGER NOT NULL,
            reason TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS frozen_accounts (
            user_id TEXT PRIMARY KEY,
            reason TEXT NOT NULL,
            frozen_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def is_account_frozen(user_id: str) -> dict | None:
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT reason, frozen_at FROM frozen_accounts WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {"reason": row[0], "frozen_at": row[1]}
    return None

def freeze_account(user_id: str, reason: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR REPLACE INTO frozen_accounts (user_id, reason, frozen_at) VALUES (?, ?, ?)",
        (user_id, reason, datetime.utcnow().isoformat())
    )
    conn.commit()
    conn.close()

def unfreeze_account(user_id: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM frozen_accounts WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

def get_recent_velocity(user_id: str, window_seconds: int = 120) -> dict:
    """Checks how many transfers and total amount this user attempted in the last 2 minutes."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cutoff = (datetime.utcnow() - timedelta(seconds=window_seconds)).isoformat()
    cursor.execute("""
        SELECT COUNT(*), COALESCE(SUM(amount), 0), COUNT(DISTINCT recipient_id)
        FROM transactions
        WHERE user_id = ? AND timestamp >= ?
    """, (user_id, cutoff))
    count, total_amount, unique_recipients = cursor.fetchone()
    conn.close()
    return {
        "tx_count_2min": count,
        "total_amount_2min": total_amount,
        "unique_recipients_2min": unique_recipients
    }

def get_active_otp_holds(user_id: str, window_seconds: int = 300) -> dict:
    """Counts active FREEZE_FOR_OTP holds per user and globally in the last 5 minutes."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cutoff = (datetime.utcnow() - timedelta(seconds=window_seconds)).isoformat()
    cursor.execute(
        "SELECT COUNT(*) FROM transactions WHERE user_id = ? AND decision = 'FREEZE_FOR_OTP' AND timestamp >= ?",
        (user_id, cutoff)
    )
    user_holds = cursor.fetchone()[0]
    cursor.execute(
        "SELECT COUNT(*) FROM transactions WHERE decision = 'FREEZE_FOR_OTP' AND timestamp >= ?",
        (cutoff,)
    )
    global_holds = cursor.fetchone()[0]
    conn.close()
    return {"user_holds": user_holds, "global_holds": global_holds}

def log_transaction(user_id: str, recipient_id: str, amount: float, device_id: str, decision: str, risk_score: int, reason: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO transactions (user_id, recipient_id, amount, device_id, decision, risk_score, reason, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, recipient_id, amount, device_id, decision, risk_score, reason, datetime.utcnow().isoformat()))
    conn.commit()
    conn.close()

def get_all_transactions(limit: int = 20) -> list[dict]:
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id, user_id, recipient_id, amount, decision, risk_score, reason, timestamp FROM transactions ORDER BY id DESC LIMIT ?", (limit,))
    rows = cursor.fetchall()
    conn.close()
    return [
        {"id": r[0], "user_id": r[1], "recipient_id": r[2], "amount": r[3], "decision": r[4], "risk_score": r[5], "reason": r[6], "timestamp": r[7]}
        for r in rows
    ]
