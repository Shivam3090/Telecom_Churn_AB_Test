"""Small, tested statistics helpers for the A/B analysis."""
import math

from scipy import stats


def two_proportion_test(x_c, n_c, x_t, n_t, alpha=0.05):
    """Compare a rate in control (c) and treatment (t).

    Returns the two rates, the difference (treatment minus control),
    its confidence interval, and a two-sided p-value.
    The p-value uses the pooled standard error (the null says the rates are equal);
    the interval uses the unpooled standard error (it describes the real difference).
    """
    p_c, p_t = x_c / n_c, x_t / n_t
    diff = p_t - p_c

    p_pool = (x_c + x_t) / (n_c + n_t)
    se_pool = math.sqrt(p_pool * (1 - p_pool) * (1 / n_c + 1 / n_t))
    z = diff / se_pool
    p_value = 2 * stats.norm.sf(abs(z))

    se = math.sqrt(p_c * (1 - p_c) / n_c + p_t * (1 - p_t) / n_t)
    z_crit = stats.norm.ppf(1 - alpha / 2)
    return {
        "rate_control": p_c,
        "rate_treatment": p_t,
        "diff": diff,
        "ci_low": diff - z_crit * se,
        "ci_high": diff + z_crit * se,
        "p_value": p_value,
    }


def sample_ratio_p_value(n_c, n_t, expected_share_t=0.5):
    """Chi-square test that the split between arms matches the design.
    A tiny p-value (under 0.001) means the randomization or logging is broken."""
    total = n_c + n_t
    expected = [total * (1 - expected_share_t), total * expected_share_t]
    return stats.chisquare([n_c, n_t], expected).pvalue


def holm(p_values):
    """Holm adjustment for testing several segments at once. Returns adjusted p-values."""
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted = [0.0] * len(p_values)
    running = 0.0
    m = len(p_values)
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def standardized_difference(mean_c, mean_t, sd_c, sd_t):
    """Balance check for a covariate. Under 0.1 in absolute value is considered balanced."""
    pooled = math.sqrt((sd_c**2 + sd_t**2) / 2)
    return 0.0 if pooled == 0 else (mean_t - mean_c) / pooled
