"""
Commit Behavior Analyzer
Analyzes Git commit history for patterns indicative of AI-assisted development.
"""

import re
import math
from datetime import datetime
from typing import Dict, List, Optional
from collections import Counter


def analyze_commits(repo) -> Dict:
    """
    Analyze commit history of a GitPython Repo object.
    Returns a dict of commit-behavior features.
    """
    commits = list(repo.iter_commits("HEAD", max_count=500))
    if not commits:
        return _empty()

    messages = [c.message.strip() for c in commits]
    sizes = [c.stats.total["lines"] for c in commits]
    timestamps = [datetime.fromtimestamp(c.committed_date) for c in commits]

    features: Dict = {}

    # 1. Commit message quality / structure
    features.update(_message_quality(messages))

    # 2. Commit size patterns
    features.update(_size_patterns(sizes))

    # 3. Temporal patterns
    features.update(_temporal_patterns(timestamps))

    # 4. Overall commit stats
    features["total_commits"] = len(commits)
    total_loc = sum(sizes)
    features["total_loc"] = total_loc
    features["loc_per_commit"] = round(total_loc / len(commits), 2)

    # Aggregate a sub-score for this dimension
    ai_score = _compute_commit_score(features)
    features["commit_ai_score"] = ai_score

    return features


# ─────────────────────────────────────────────
# Message quality
# ─────────────────────────────────────────────

_CONVENTIONAL_RE = re.compile(
    r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\(.+?\))?!?:\s.+",
    re.IGNORECASE,
)


def _message_quality(messages: List[str]) -> Dict:
    """Evaluate commit message structure and quality."""
    if not messages:
        return {"msg_conventional_ratio": 0.0, "msg_avg_length": 0.0, "msg_capitalized_ratio": 0.0}

    conventional_count = sum(1 for m in messages if _CONVENTIONAL_RE.match(m))
    capitalized = sum(1 for m in messages if m and m[0].isupper())
    avg_len = sum(len(m) for m in messages) / len(messages)

    return {
        "msg_conventional_ratio": round(conventional_count / len(messages), 4),
        "msg_avg_length": round(avg_len, 2),
        "msg_capitalized_ratio": round(capitalized / len(messages), 4),
    }


# ─────────────────────────────────────────────
# Commit size patterns
# ─────────────────────────────────────────────

def _size_patterns(sizes: List[int]) -> Dict:
    """Analyze commit size distribution."""
    if not sizes:
        return {"size_avg": 0.0, "size_std": 0.0, "large_commit_ratio": 0.0}

    avg = sum(sizes) / len(sizes)
    variance = sum((s - avg) ** 2 for s in sizes) / len(sizes) if len(sizes) > 1 else 0.0
    std = math.sqrt(variance)
    large = sum(1 for s in sizes if s > 200)

    return {
        "size_avg": round(avg, 2),
        "size_std": round(std, 2),
        "large_commit_ratio": round(large / len(sizes), 4),
    }


# ─────────────────────────────────────────────
# Temporal patterns
# ─────────────────────────────────────────────

def _temporal_patterns(timestamps: List[datetime]) -> Dict:
    """Analyze commit timing."""
    if not timestamps:
        return {"odd_hour_ratio": 0.0, "weekend_ratio": 0.0, "burst_ratio": 0.0}

    hours = [t.hour for t in timestamps]
    odd_hours = sum(1 for h in hours if h < 6 or h > 23)

    weekdays = [t.weekday() for t in timestamps]
    weekend = sum(1 for d in weekdays if d >= 5)

    # Burst detection: commits within 5 minutes of each other
    sorted_ts = sorted(timestamps)
    bursts = 0
    for i in range(1, len(sorted_ts)):
        diff = (sorted_ts[i] - sorted_ts[i - 1]).total_seconds()
        if diff < 300:  # 5 minutes
            bursts += 1

    n = len(timestamps)
    return {
        "odd_hour_ratio": round(odd_hours / n, 4),
        "weekend_ratio": round(weekend / n, 4),
        "burst_ratio": round(bursts / max(n - 1, 1), 4),
    }


# ─────────────────────────────────────────────
# Scoring
# ─────────────────────────────────────────────

def _compute_commit_score(features: Dict) -> float:
    """Compute an AI-probability score from commit features (0=human, 1=AI)."""
    score = 0.0
    total_commits = features.get("total_commits", 0)
    loc_per_commit = features.get("loc_per_commit", 0)
    total_loc = features.get("total_loc", 0)

    # ── CRITICAL: Very few commits with lots of code  ─────────────
    # This is the strongest signal — humans don't write thousands
    # of lines and commit them all at once.
    if total_commits <= 2 and total_loc > 500:
        score += 6.0  # very strong AI signal
    elif total_commits <= 2 and total_loc > 200:
        score += 4.0
    elif total_commits <= 5 and loc_per_commit > 500:
        score += 3.5

    # High LOC-per-commit in general
    if loc_per_commit > 1000:
        score += 3.0
    elif loc_per_commit > 400:
        score += 2.0
    elif loc_per_commit > 200:
        score += 1.0

    # High conventional commit ratio → AI indicator
    score += features.get("msg_conventional_ratio", 0) * 2.5

    # Very structured messages (sweet-spot length typical of AI)
    avg_len = features.get("msg_avg_length", 0)
    if 30 < avg_len < 80:
        score += 0.8

    # Large commits → AI (generates whole features at once)
    score += features.get("large_commit_ratio", 0) * 2.5

    # Burst commits → AI indicator (paste multiple generated chunks quickly)
    score += features.get("burst_ratio", 0) * 2.0

    # Odd hours → slightly AI
    score += features.get("odd_hour_ratio", 0) * 0.5

    # ── Counter-signals: signs of human behavior ──────────────────
    # Many small incremental commits → human
    if total_commits > 20 and loc_per_commit < 50:
        score -= 3.0
    elif total_commits > 10 and loc_per_commit < 100:
        score -= 1.5

    # Low size std with many commits → uniform work sessions (human)
    size_std = features.get("size_std", 0)
    if total_commits > 10 and size_std < 30:
        score -= 1.0

    # Normalize — divisor of 5 gives much better spread than 4
    # With the new score ranges (-4 to ~14), this produces:
    #   score=-4 → prob≈0.31,  score=0 → prob=0.50,
    #   score=6  → prob≈0.77,  score=10 → prob≈0.88
    prob = 1 / (1 + math.exp(-score / 5))
    return round(min(prob, 0.99), 4)


def _empty() -> Dict:
    return {
        "msg_conventional_ratio": 0.0,
        "msg_avg_length": 0.0,
        "msg_capitalized_ratio": 0.0,
        "size_avg": 0.0,
        "size_std": 0.0,
        "large_commit_ratio": 0.0,
        "odd_hour_ratio": 0.0,
        "weekend_ratio": 0.0,
        "burst_ratio": 0.0,
        "total_commits": 0,
        "total_loc": 0,
        "loc_per_commit": 0.0,
        "commit_ai_score": 0.5,
    }
