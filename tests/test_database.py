"""데이터베이스 모듈 테스트"""

import sys
import os
import tempfile

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-for-testing")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database


def setup_function():
    """각 테스트 전에 임시 DB 사용."""
    database.DB_FILE = tempfile.mktemp(suffix=".db")
    database.init_db()


def teardown_function():
    """각 테스트 후 임시 DB 삭제."""
    try:
        os.unlink(database.DB_FILE)
    except Exception:
        pass


def test_blacklist_add_and_check():
    assert database.add_to_blacklist("test@example.com")
    assert database.is_blacklisted("test@example.com")
    assert not database.is_blacklisted("other@example.com")


def test_blacklist_duplicate():
    database.add_to_blacklist("dup@example.com")
    assert not database.add_to_blacklist("dup@example.com")


def test_blacklist_remove():
    database.add_to_blacklist("remove@example.com")
    assert database.remove_from_blacklist("remove@example.com")
    assert not database.is_blacklisted("remove@example.com")


def test_blacklist_case_insensitive():
    database.add_to_blacklist("User@Example.com")
    assert database.is_blacklisted("user@example.com")


def test_log_translation():
    entry = {
        "timestamp": "2026-03-17T10:00:00",
        "sender": "test@example.com",
        "subject": "[번역] 테스트",
        "plan": "기본",
        "files": ["test.txt"],
        "source_lang": "ko",
        "target_lang": "en",
        "input_tokens": 100,
        "output_tokens": 200,
        "tokens_used": 300,
        "estimated_cost_usd": 0.0033,
        "total_chars": 500,
    }
    database.log_translation(entry)
    logs = database.get_recent_logs(10)
    assert len(logs) == 1
    assert logs[0]["sender"] == "test@example.com"


def test_get_user_logs():
    for i in range(3):
        database.log_translation({
            "timestamp": f"2026-03-17T10:0{i}:00",
            "sender": "user@test.com",
            "subject": f"[번역] test {i}",
            "plan": "기본",
            "files": [],
            "source_lang": "ko",
            "target_lang": "en",
            "input_tokens": 100,
            "output_tokens": 200,
            "tokens_used": 300,
            "estimated_cost_usd": 0.003,
            "total_chars": 100,
        })
    logs = database.get_user_logs("user@test.com")
    assert len(logs) == 3


def test_cache_translation():
    database.cache_translation(
        "안녕하세요", "ko", "en", "Hello", 50, 30
    )
    cached = database.get_cached_translation("안녕하세요", "ko")
    assert cached is not None
    assert cached["translated_text"] == "Hello"


def test_cache_miss():
    cached = database.get_cached_translation("없는 텍스트", "ko")
    assert cached is None


def test_user_quota():
    database.update_user_quota("user@test.com", 1000)
    daily = database.get_user_daily_usage("user@test.com")
    assert daily["chars_used"] == 1000
    assert daily["requests_count"] == 1

    database.update_user_quota("user@test.com", 500)
    daily = database.get_user_daily_usage("user@test.com")
    assert daily["chars_used"] == 1500
    assert daily["requests_count"] == 2


def test_all_stats():
    database.log_translation({
        "timestamp": "2026-03-17T10:00:00",
        "sender": "a@test.com",
        "plan": "기본",
        "files": [],
        "source_lang": "ko",
        "target_lang": "en",
        "input_tokens": 100,
        "output_tokens": 200,
        "tokens_used": 300,
        "estimated_cost_usd": 0.003,
        "total_chars": 500,
    })
    stats = database.get_all_stats()
    assert stats["total_count"] == 1
    assert stats["total_tokens"] == 300


def test_service_state():
    database.set_state("test_key", "test_value")
    assert database.get_state("test_key") == "test_value"
    assert database.get_state("missing", "default") == "default"


def test_cache_stats():
    database.cache_translation("text1", "ko", "en", "trans1", 100, 50)
    database.cache_translation("text2", "ko", "en", "trans2", 200, 100)
    stats = database.get_cache_stats()
    assert stats["entries"] == 2
    assert stats["saved_tokens"] == 450
