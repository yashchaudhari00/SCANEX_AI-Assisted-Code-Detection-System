"""
Documentation Analyzer
Analyzes README files and docstring coverage for AI-generation patterns.
"""

import os
import re
import math
from typing import Dict, List


def analyze_documentation(repo_path: str) -> Dict:
    """
    Analyze documentation quality in a cloned repository.
    Returns features about README structure and docstring coverage.
    """
    features: Dict = {}

    # README analysis
    features.update(_analyze_readme(repo_path))

    # Docstring coverage for Python files
    features.update(_analyze_docstrings(repo_path))

    # Aggregate documentation AI score
    features["doc_ai_score"] = _compute_doc_score(features)

    return features


# ─────────────────────────────────────────────
# README Analysis
# ─────────────────────────────────────────────

_STANDARD_SECTIONS = [
    r"install", r"usage", r"getting\s*started", r"contribut",
    r"license", r"features", r"overview", r"introduction",
    r"requirements", r"prerequisites", r"api", r"configuration",
    r"examples?", r"table\s+of\s+contents", r"acknowledgment",
]


def _analyze_readme(repo_path: str) -> Dict:
    """Analyze README file if present."""
    readme_path = _find_readme(repo_path)
    if not readme_path:
        return {
            "has_readme": False,
            "readme_length": 0,
            "readme_sections": 0,
            "readme_has_badges": False,
            "readme_has_code_blocks": False,
            "readme_has_toc": False,
            "readme_standard_section_ratio": 0.0,
        }

    with open(readme_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    lines = content.splitlines()
    headings = [l for l in lines if re.match(r"^#{1,4}\s+", l)]
    heading_texts = [re.sub(r"^#+\s*", "", h).strip().lower() for h in headings]

    # Count how many standard sections appear
    matched = 0
    for sec in _STANDARD_SECTIONS:
        if any(re.search(sec, ht, re.I) for ht in heading_texts):
            matched += 1

    std_ratio = matched / len(_STANDARD_SECTIONS) if _STANDARD_SECTIONS else 0.0

    return {
        "has_readme": True,
        "readme_length": len(content),
        "readme_sections": len(headings),
        "readme_has_badges": bool(re.search(r"\[!\[.*?\]\(.*?\)\]\(.*?\)", content)),
        "readme_has_code_blocks": bool(re.search(r"```", content)),
        "readme_has_toc": bool(re.search(r"table\s+of\s+contents", content, re.I)),
        "readme_standard_section_ratio": round(std_ratio, 4),
    }


def _find_readme(repo_path: str) -> str | None:
    for name in ("README.md", "readme.md", "README.rst", "README.txt", "README"):
        path = os.path.join(repo_path, name)
        if os.path.isfile(path):
            return path
    return None


# ─────────────────────────────────────────────
# Docstring Coverage (Python files)
# ─────────────────────────────────────────────

def _analyze_docstrings(repo_path: str) -> Dict:
    """Compute docstring coverage across Python files in the repo."""
    import ast

    py_files = _collect_files(repo_path, (".py",))
    if not py_files:
        return {"docstring_coverage": 0.0, "py_files_count": 0, "functions_total": 0, "functions_with_docstring": 0}

    total_funcs = 0
    with_doc = 0

    for fp in py_files:
        try:
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                source = f.read()
            tree = ast.parse(source)
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                total_funcs += 1
                if ast.get_docstring(node):
                    with_doc += 1

    coverage = with_doc / total_funcs if total_funcs else 0.0

    return {
        "docstring_coverage": round(coverage, 4),
        "py_files_count": len(py_files),
        "functions_total": total_funcs,
        "functions_with_docstring": with_doc,
    }


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def _collect_files(repo_path: str, extensions: tuple) -> List[str]:
    """Recursively collect files with given extensions, skipping hidden/venv dirs."""
    skip = {".git", "__pycache__", "node_modules", ".venv", "venv", "env", ".tox", "dist", "build"}
    results: List[str] = []
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in skip]
        for fname in files:
            if any(fname.endswith(ext) for ext in extensions):
                results.append(os.path.join(root, fname))
    return results


# ─────────────────────────────────────────────
# Scoring
# ─────────────────────────────────────────────

def _compute_doc_score(features: Dict) -> float:
    """Compute AI probability score from documentation features."""
    score = 0.0

    # High standard-section coverage → AI
    score += features.get("readme_standard_section_ratio", 0) * 3.0

    # Many sections → AI
    sections = features.get("readme_sections", 0)
    if sections >= 6:
        score += 1.5

    # Very high docstring coverage → AI
    ds = features.get("docstring_coverage", 0)
    if ds > 0.8:
        score += 2.0
    elif ds > 0.5:
        score += 1.0

    # Badges → slightly AI (template repos)
    if features.get("readme_has_badges"):
        score += 0.5

    # Table of contents → AI
    if features.get("readme_has_toc"):
        score += 1.0

    # No README → likely human (messy / WIP)
    if not features.get("has_readme"):
        score -= 2.0

    prob = 1 / (1 + math.exp(-score / 4))
    return round(prob, 4)
