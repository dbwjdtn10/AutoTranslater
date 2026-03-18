"""플랜 판별 테스트"""

import sys
import os

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-for-testing")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import detect_plan


def test_basic_plan_tag():
    name, max_chars = detect_plan("[번역-기본] 테스트 문서")
    assert name == "기본"
    assert max_chars == 3000


def test_document_plan_tag():
    name, max_chars = detect_plan("[번역-문서] 계약서 번역")
    assert name == "문서"
    assert max_chars == 10000


def test_bulk_plan_tag():
    name, max_chars = detect_plan("[번역-대량] 보고서 전체")
    assert name == "대량"
    assert max_chars == 30000


def test_simple_tag_defaults_to_basic():
    name, max_chars = detect_plan("[번역] 간단한 문장")
    assert name == "기본"
    assert max_chars == 3000


def test_no_tag_defaults_to_basic():
    name, max_chars = detect_plan("일반 메일 제목")
    assert name == "기본"
    assert max_chars == 3000


def test_tag_in_middle_of_subject():
    name, max_chars = detect_plan("Re: [번역-문서] 수정 요청")
    assert name == "문서"
    assert max_chars == 10000
