import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from abstats import holm, sample_ratio_p_value, standardized_difference, two_proportion_test  # noqa: E402


def test_no_difference_gives_high_p_value():
    r = two_proportion_test(100, 1000, 100, 1000)
    assert r["diff"] == 0
    assert r["p_value"] == pytest.approx(1.0)
    assert r["ci_low"] < 0 < r["ci_high"]


def test_known_difference():
    # 20% vs 15% on 2,000 each: textbook z of about 4.1
    r = two_proportion_test(400, 2000, 300, 2000)
    assert r["diff"] == pytest.approx(-0.05)
    assert r["p_value"] < 0.001
    assert r["ci_high"] < 0


def test_balanced_split_passes_sample_ratio_check():
    assert sample_ratio_p_value(10_000, 10_050) > 0.05


def test_broken_split_fails_sample_ratio_check():
    assert sample_ratio_p_value(10_000, 11_000) < 0.001


def test_holm_matches_hand_calculation():
    # sorted p: 0.01, 0.02, 0.04 -> 0.03, 0.04, 0.04
    assert holm([0.04, 0.01, 0.02]) == pytest.approx([0.04, 0.03, 0.04])


def test_standardized_difference():
    assert standardized_difference(10, 11, 5, 5) == pytest.approx(0.2)
