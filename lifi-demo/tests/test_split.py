import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "demo"))
from run_demo import split_amounts


def test_full_refund():
    assert split_amounts(10_000_000_000_000_000, 100) == (10_000_000_000_000_000, 0)


def test_full_release():
    assert split_amounts(10_000_000_000_000_000, 0) == (0, 10_000_000_000_000_000)


def test_partial_preserves_total():
    for amount in (1, 3, 999, 10_000_000_000_000_000, 123_456_789_123_456_789):
        for pct in range(0, 101):
            buyer, seller = split_amounts(amount, pct)
            assert buyer + seller == amount
            assert buyer == amount * pct // 100


def test_percent_is_not_amount():
    # 25% of 0.01 ETH is 0.0025 ETH in wei, never "25 wei" or "25 ETH".
    buyer, _ = split_amounts(10_000_000_000_000_000, 25)
    assert buyer == 2_500_000_000_000_000


if __name__ == "__main__":
    test_full_refund()
    test_full_release()
    test_partial_preserves_total()
    test_percent_is_not_amount()
    print("4/4 split tests PASS")
