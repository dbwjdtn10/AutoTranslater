"""언어 감지 테스트"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from translator_engine import detect_language


def test_korean_text():
    assert detect_language("안녕하세요 반갑습니다 좋은 하루 보내세요") == "ko"


def test_english_text():
    assert detect_language("Hello, how are you doing today?") == "en"


def test_mixed_mostly_korean():
    assert detect_language("이것은 한국어로 작성된 텍스트입니다. 대부분 한국어이고 영어는 조금만 포함됩니다.") == "ko"


def test_mixed_mostly_english():
    assert detect_language("This is mostly English text with just 일부") == "en"


def test_numbers_only():
    assert detect_language("1234567890 100 200 300") == "en"


def test_empty_string():
    assert detect_language("") == "en"


def test_single_korean_char():
    assert detect_language("가") == "ko"


def test_korean_with_special_chars():
    assert detect_language("안녕하세요! 잘 지내시나요? 좋은 하루 되세요~") == "ko"
