"""청크 분할 테스트"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from translator_engine import split_into_chunks


def test_short_text_no_split():
    text = "Hello world."
    chunks = split_into_chunks(text, 100)
    assert len(chunks) == 1
    assert chunks[0] == text


def test_basic_sentence_split():
    text = "First sentence. Second sentence. Third sentence. Fourth sentence."
    chunks = split_into_chunks(text, 40)
    assert len(chunks) >= 2
    combined = " ".join(chunks)
    assert "First" in combined
    assert "Fourth" in combined


def test_preserves_all_text():
    sentences = [f"Sentence number {i}." for i in range(20)]
    text = " ".join(sentences)
    chunks = split_into_chunks(text, 100)
    combined = " ".join(chunks)
    for i in range(20):
        assert f"Sentence number {i}" in combined


def test_long_paragraph_force_split():
    text = "A" * 5000
    chunks = split_into_chunks(text, 2000)
    assert len(chunks) >= 3
    total_len = sum(len(c) for c in chunks)
    assert total_len == 5000


def test_empty_text():
    chunks = split_into_chunks("", 100)
    assert len(chunks) == 1


def test_single_chunk_exact_size():
    text = "A" * 100
    chunks = split_into_chunks(text, 100)
    assert len(chunks) == 1


def test_korean_sentences():
    text = "첫 번째 문장입니다. 두 번째 문장입니다. 세 번째 문장입니다."
    chunks = split_into_chunks(text, 30)
    assert len(chunks) >= 2
    combined = " ".join(chunks)
    assert "첫 번째" in combined
    assert "세 번째" in combined


def test_newline_based_split():
    text = "Line one.\nLine two.\nLine three.\nLine four."
    chunks = split_into_chunks(text, 25)
    assert len(chunks) >= 2
