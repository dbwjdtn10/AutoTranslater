"""SQLite 데이터베이스 모듈

번역 기록, 블랙리스트, 번역 캐시, 사용자 쿼타를 관리합니다.
"""

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Optional

from logger_setup import logger

DB_FILE = os.environ.get("DB_FILE", "translator.db")


@contextmanager
def get_db():
    """SQLite 커넥션 컨텍스트 매니저."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"DB 트랜잭션 오류: {e}")
        raise
    finally:
        conn.close()


def init_db():
    """데이터베이스 테이블을 초기화합니다."""
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS translations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                sender TEXT NOT NULL,
                subject TEXT,
                plan TEXT,
                files TEXT,
                source_lang TEXT,
                target_lang TEXT,
                input_tokens INTEGER DEFAULT 0,
                output_tokens INTEGER DEFAULT 0,
                tokens_used INTEGER DEFAULT 0,
                estimated_cost_usd REAL DEFAULT 0,
                total_chars INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS blacklist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                added_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS translation_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text_hash TEXT NOT NULL UNIQUE,
                source_lang TEXT NOT NULL,
                target_lang TEXT NOT NULL,
                original_text TEXT NOT NULL,
                translated_text TEXT NOT NULL,
                input_tokens INTEGER DEFAULT 0,
                output_tokens INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_quotas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender TEXT NOT NULL COLLATE NOCASE,
                date TEXT NOT NULL,
                chars_used INTEGER DEFAULT 0,
                requests_count INTEGER DEFAULT 0,
                UNIQUE(sender, date)
            );

            CREATE TABLE IF NOT EXISTS service_state (
                key TEXT PRIMARY KEY,
                value TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_translations_sender
                ON translations(sender);
            CREATE INDEX IF NOT EXISTS idx_translations_timestamp
                ON translations(timestamp);
            CREATE INDEX IF NOT EXISTS idx_cache_hash
                ON translation_cache(text_hash);
            CREATE INDEX IF NOT EXISTS idx_quotas_sender_date
                ON user_quotas(sender, date);
        """)
    logger.info("데이터베이스 초기화 완료")


# ============================================================
# Service State (key-value)
# ============================================================
def get_state(key: str, default: str = "") -> str:
    with get_db() as conn:
        row = conn.execute(
            "SELECT value FROM service_state WHERE key = ?", (key,)
        ).fetchone()
    return row["value"] if row else default


def set_state(key: str, value: str):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO service_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = ?",
            (key, value, value),
        )


# ============================================================
# Translation Log
# ============================================================
def log_translation(entry: dict):
    """번역 기록을 저장합니다."""
    with get_db() as conn:
        conn.execute(
            """INSERT INTO translations
            (timestamp, sender, subject, plan, files, source_lang, target_lang,
             input_tokens, output_tokens, tokens_used, estimated_cost_usd, total_chars)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                entry["timestamp"],
                entry["sender"],
                entry.get("subject", ""),
                entry.get("plan", ""),
                json.dumps(entry.get("files", []), ensure_ascii=False),
                entry.get("source_lang", ""),
                entry.get("target_lang", ""),
                entry.get("input_tokens", 0),
                entry.get("output_tokens", 0),
                entry.get("tokens_used", 0),
                entry.get("estimated_cost_usd", 0),
                entry.get("total_chars", 0),
            ),
        )


def get_recent_logs(limit: int = 10) -> list:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM translations ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_user_logs(sender: str, limit: int = 10) -> list:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM translations WHERE LOWER(sender) LIKE ? ORDER BY id DESC LIMIT ?",
            (f"%{sender.lower()}%", limit),
        ).fetchall()
    return [dict(r) for r in rows]


def get_user_stats(sender: str) -> dict:
    with get_db() as conn:
        row = conn.execute(
            """SELECT
                COUNT(*) as total_count,
                COALESCE(SUM(tokens_used), 0) as total_tokens,
                COALESCE(SUM(estimated_cost_usd), 0) as total_cost
            FROM translations WHERE LOWER(sender) LIKE ?""",
            (f"%{sender.lower()}%",),
        ).fetchone()
    return dict(row)


def get_all_stats() -> dict:
    with get_db() as conn:
        row = conn.execute(
            """SELECT
                COUNT(*) as total_count,
                COALESCE(SUM(tokens_used), 0) as total_tokens,
                COALESCE(SUM(estimated_cost_usd), 0) as total_cost,
                COALESCE(SUM(total_chars), 0) as total_chars
            FROM translations"""
        ).fetchone()
    return dict(row)


def get_period_stats(since: str) -> dict:
    """특정 시점 이후의 통계를 반환합니다."""
    with get_db() as conn:
        row = conn.execute(
            """SELECT
                COUNT(*) as total_count,
                COALESCE(SUM(tokens_used), 0) as total_tokens,
                COALESCE(SUM(estimated_cost_usd), 0) as total_cost,
                COUNT(DISTINCT LOWER(sender)) as unique_users
            FROM translations WHERE timestamp >= ?""",
            (since,),
        ).fetchone()
    return dict(row)


def get_top_users(since: str, limit: int = 5) -> list:
    """특정 시점 이후 상위 사용자를 반환합니다."""
    with get_db() as conn:
        rows = conn.execute(
            """SELECT sender,
                COUNT(*) as count,
                COALESCE(SUM(tokens_used), 0) as tokens,
                COALESCE(SUM(estimated_cost_usd), 0) as cost
            FROM translations
            WHERE timestamp >= ?
            GROUP BY LOWER(sender)
            ORDER BY count DESC
            LIMIT ?""",
            (since, limit),
        ).fetchall()
    return [dict(r) for r in rows]


# ============================================================
# Blacklist
# ============================================================
def get_blacklist() -> list:
    with get_db() as conn:
        rows = conn.execute("SELECT email FROM blacklist ORDER BY added_at").fetchall()
    return [r["email"] for r in rows]


def add_to_blacklist(email: str) -> bool:
    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO blacklist (email, added_at) VALUES (?, ?)",
                (email, datetime.now().isoformat()),
            )
        return True
    except sqlite3.IntegrityError:
        return False


def remove_from_blacklist(email: str) -> bool:
    with get_db() as conn:
        cursor = conn.execute(
            "DELETE FROM blacklist WHERE email = ? COLLATE NOCASE", (email,)
        )
    return cursor.rowcount > 0


def is_blacklisted(sender: str) -> bool:
    blacklist = get_blacklist()
    sender_lower = sender.lower()
    return any(blocked.lower() in sender_lower for blocked in blacklist)


# ============================================================
# Translation Cache
# ============================================================
def _hash_text(text: str, source_lang: str) -> str:
    return hashlib.sha256(f"{source_lang}:{text}".encode()).hexdigest()


def get_cached_translation(text: str, source_lang: str) -> Optional[dict]:
    """캐시된 번역 결과를 조회합니다."""
    text_hash = _hash_text(text, source_lang)
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM translation_cache WHERE text_hash = ?", (text_hash,)
        ).fetchone()
    return dict(row) if row else None


def cache_translation(
    text: str,
    source_lang: str,
    target_lang: str,
    translated_text: str,
    input_tokens: int,
    output_tokens: int,
):
    """번역 결과를 캐시에 저장합니다."""
    text_hash = _hash_text(text, source_lang)
    try:
        with get_db() as conn:
            conn.execute(
                """INSERT INTO translation_cache
                (text_hash, source_lang, target_lang, original_text, translated_text,
                 input_tokens, output_tokens, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    text_hash,
                    source_lang,
                    target_lang,
                    text,
                    translated_text,
                    input_tokens,
                    output_tokens,
                    datetime.now().isoformat(),
                ),
            )
    except sqlite3.IntegrityError:
        pass


def get_cache_stats() -> dict:
    """캐시 통계를 반환합니다."""
    with get_db() as conn:
        row = conn.execute(
            """SELECT COUNT(*) as entries,
                COALESCE(SUM(input_tokens + output_tokens), 0) as saved_tokens
            FROM translation_cache"""
        ).fetchone()
    return dict(row)


# ============================================================
# User Quotas
# ============================================================
def get_user_daily_usage(sender: str) -> dict:
    today = datetime.now().strftime("%Y-%m-%d")
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM user_quotas WHERE sender = ? COLLATE NOCASE AND date = ?",
            (sender, today),
        ).fetchone()
    if row:
        return dict(row)
    return {"sender": sender, "date": today, "chars_used": 0, "requests_count": 0}


def get_user_monthly_usage(sender: str) -> dict:
    month_start = datetime.now().strftime("%Y-%m-01")
    with get_db() as conn:
        row = conn.execute(
            """SELECT
                COALESCE(SUM(chars_used), 0) as chars_used,
                COALESCE(SUM(requests_count), 0) as requests_count
            FROM user_quotas
            WHERE sender = ? COLLATE NOCASE AND date >= ?""",
            (sender, month_start),
        ).fetchone()
    return dict(row)


def update_user_quota(sender: str, chars: int):
    """사용자 쿼타를 갱신합니다."""
    today = datetime.now().strftime("%Y-%m-%d")
    with get_db() as conn:
        conn.execute(
            """INSERT INTO user_quotas (sender, date, chars_used, requests_count)
            VALUES (?, ?, ?, 1)
            ON CONFLICT(sender, date) DO UPDATE SET
                chars_used = chars_used + ?,
                requests_count = requests_count + 1""",
            (sender, today, chars, chars),
        )


