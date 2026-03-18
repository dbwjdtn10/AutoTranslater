"""파일 파싱 테스트"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from file_handler import extract_text


def test_txt_utf8():
    data = "Hello World".encode("utf-8")
    assert extract_text("test.txt", data) == "Hello World"


def test_txt_korean_utf8():
    data = "안녕하세요".encode("utf-8")
    assert extract_text("test.txt", data) == "안녕하세요"


def test_txt_cp949():
    data = "안녕하세요".encode("cp949")
    result = extract_text("test.txt", data)
    assert "안녕하세요" in result


def test_txt_euc_kr():
    data = "테스트 문자열".encode("euc-kr")
    result = extract_text("test.txt", data)
    assert "테스트" in result


def test_unsupported_format():
    assert extract_text("test.xyz", b"data") == ""


def test_unsupported_format_returns_empty():
    assert extract_text("image.png", b"\x89PNG") == ""


def test_txt_empty():
    assert extract_text("empty.txt", b"") == ""


def test_txt_multiline():
    text = "Line 1\nLine 2\nLine 3"
    data = text.encode("utf-8")
    assert extract_text("test.txt", data) == text
