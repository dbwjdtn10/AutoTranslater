"""테스트 공통 설정 - config.py 임포트 전에 환경변수 설정"""

import os

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-for-testing")
