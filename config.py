"""설정 관리 모듈 - .env 파일 기반 환경변수 로딩"""

import os
from dotenv import load_dotenv

load_dotenv()

# --- API Keys ---
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# --- Translation ---
MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-20250514")
MAX_TOKENS = 16384
CHUNK_SIZE = int(os.environ.get("CHUNK_SIZE", "2000"))

# --- Output ---
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", "output")

# --- Plans ---
PLANS = {
    "기본": {"max_chars": 3000, "tag": "[번역-기본]"},
    "문서": {"max_chars": 10000, "tag": "[번역-문서]"},
    "대량": {"max_chars": 30000, "tag": "[번역-대량]"},
}

# --- Cost Rates (Claude Sonnet per token) ---
COST_RATES = {
    "input": 0.000003,   # $3 / 1M input tokens
    "output": 0.000015,  # $15 / 1M output tokens
}

# --- User Quotas (0 = 무제한) ---
DAILY_CHAR_LIMIT = int(os.environ.get("DAILY_CHAR_LIMIT", "50000"))
MONTHLY_CHAR_LIMIT = int(os.environ.get("MONTHLY_CHAR_LIMIT", "500000"))


def validate():
    """서비스 실행 전 필수 설정을 검증합니다."""
    if not ANTHROPIC_API_KEY:
        raise EnvironmentError(
            "ANTHROPIC_API_KEY 환경변수가 설정되지 않았습니다.\n"
            "  .env 파일에 ANTHROPIC_API_KEY=sk-... 형태로 추가하거나,\n"
            "  환경변수로 직접 설정해 주세요."
        )
