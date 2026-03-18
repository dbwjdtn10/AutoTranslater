"""비용 계산 테스트"""

import sys
import os

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-for-testing")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from main import calculate_cost


def test_zero_tokens():
    assert calculate_cost(0, 0) == 0


def test_input_only():
    cost = calculate_cost(1000, 0)
    assert abs(cost - 0.003) < 0.0001


def test_output_only():
    cost = calculate_cost(0, 1000)
    assert abs(cost - 0.015) < 0.0001


def test_mixed_tokens():
    cost = calculate_cost(500, 200)
    assert abs(cost - 0.0045) < 0.0001


def test_large_volume():
    cost = calculate_cost(1_000_000, 1_000_000)
    assert abs(cost - 18.0) < 0.01
