"""사용자 쿼타 테스트"""

import sys
import os
import tempfile

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-for-testing")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
import database
from main import check_user_quota


def setup_function():
    database.DB_FILE = tempfile.mktemp(suffix=".db")
    database.init_db()


def teardown_function():
    try:
        os.unlink(database.DB_FILE)
    except Exception:
        pass


def test_within_daily_limit():
    config.DAILY_CHAR_LIMIT = 50000
    config.MONTHLY_CHAR_LIMIT = 500000
    result = check_user_quota("user@test.com", 1000)
    assert result is None  # 통과


def test_daily_limit_exceeded():
    config.DAILY_CHAR_LIMIT = 5000
    config.MONTHLY_CHAR_LIMIT = 0
    database.update_user_quota("user@test.com", 4000)
    result = check_user_quota("user@test.com", 2000)
    assert result is not None
    assert "일일" in result


def test_daily_limit_disabled():
    config.DAILY_CHAR_LIMIT = 0
    config.MONTHLY_CHAR_LIMIT = 0
    database.update_user_quota("user@test.com", 999999)
    result = check_user_quota("user@test.com", 999999)
    assert result is None  # 무제한


def test_monthly_limit_exceeded():
    config.DAILY_CHAR_LIMIT = 0
    config.MONTHLY_CHAR_LIMIT = 10000
    database.update_user_quota("user@test.com", 9000)
    result = check_user_quota("user@test.com", 2000)
    assert result is not None
    assert "월간" in result
