"""
Repository Analyzer — Orchestrator
Clones a GitHub repo, runs all three analysis dimensions,
and aggregates results into a final AI-probability score.
"""

import os
import shutil
import tempfile
import math
from typing import Dict, List, Tuple

from git import Repo

from .code_analyzer import analyze_code
from .commit_analyzer import analyze_commits
from .doc_analyzer import analyze_documentation


# Supported file extensions
_PY_EXTS = {".py"}
_JS_EXTS = {".js", ".jsx"}
_ALL_EXTS = _PY_EXTS | _JS_EXTS

# Directories to skip while walking
_SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    "env", ".tox", "dist", "build", ".next", ".nuxt", "coverage",
}

# ── Excluded repositories ─────────────────────
# Repos listed here are excluded from analysis (e.g. this project itself).
# Normalized to lowercase owner/repo format.
_EXCLUDED_REPOS: set[str] = {
    # Add your own repo here so it doesn't get scanned, e.g.:
    # "yourusername/scannex",
}


def _normalize_repo_id(url: str) -> str:
    """Extract 'owner/repo' from a GitHub URL, lowercased."""
    url = url.strip().rstrip("/").removesuffix(".git")
    parts = url.split("/")
    if len(parts) >= 2:
        return f"{parts[-2]}/{parts[-1]}".lower()
    return url.lower()


class RepoAnalyzer:
    """High-level API: clone → analyze → cleanup."""

    def __init__(self, repo_url: str, *, progress_callback=None):
        self.repo_url = repo_url.strip()
        self.progress = progress_callback or (lambda *_: None)
        self._tmp_dir: str | None = None
        self._repo: Repo | None = None

    # ── public ────────────────────────────────

    def run(self) -> Dict:
        """Execute full analysis pipeline. Returns aggregated results dict."""
        # Check if this repo is excluded
        repo_id = _normalize_repo_id(self.repo_url)
        if repo_id in _EXCLUDED_REPOS:
            return {
                "repo_url": self.repo_url,
                "excluded": True,
                "verdict": "Excluded",
                "message": "This repository has been excluded from analysis.",
            }

        try:
            self._clone()

            self.progress("step", "Analyzing code patterns…")
            code_results = self._analyze_code_files()

            self.progress("step", "Analyzing commit history…")
            commit_results = self._analyze_commits()

            self.progress("step", "Analyzing documentation…")
            doc_results = self._analyze_docs()

            self.progress("step", "Computing final score…")
            final = self._aggregate(code_results, commit_results, doc_results)
            return final
        finally:
            self._cleanup()

    # ── cloning ───────────────────────────────

    def _clone(self):
        self.progress("step", "Cloning repository…")
        self._tmp_dir = tempfile.mkdtemp(prefix="scannex_")
        self._repo = Repo.clone_from(self.repo_url, self._tmp_dir, depth=100)

    def _cleanup(self):
        if self._tmp_dir and os.path.isdir(self._tmp_dir):
            try:
                # On Windows, git files can be read-only
                def _rm_readonly(func, path, _):
                    import stat
                    os.chmod(path, stat.S_IWRITE)
                    func(path)
                shutil.rmtree(self._tmp_dir, onerror=_rm_readonly)
            except Exception:
                pass

    # ── code analysis ─────────────────────────

    def _analyze_code_files(self) -> Dict:
        """Analyze individual code files and aggregate."""
        files = self._collect_files()
        if not files:
            return {"files_analyzed": 0, "code_ai_score": 0.5, "per_file": []}

        per_file: List[Dict] = []
        scores: List[float] = []

        for fp in files:
            rel = os.path.relpath(fp, self._tmp_dir)
            ext = os.path.splitext(fp)[1]
            lang = "python" if ext in _PY_EXTS else "javascript"
            try:
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    code = f.read()
                if len(code.strip()) < 20:
                    continue
                result = analyze_code(code, lang)
                result["file"] = rel
                per_file.append(result)
                scores.append(result.get("confidence", 0.5))
            except Exception:
                continue

        avg_score = sum(scores) / len(scores) if scores else 0.5
        return {
            "files_analyzed": len(per_file),
            "code_ai_score": round(avg_score, 4),
            "per_file": per_file,
        }

    def _collect_files(self) -> List[str]:
        results: List[str] = []
        for root, dirs, files in os.walk(self._tmp_dir):
            dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
            for fname in files:
                ext = os.path.splitext(fname)[1]
                if ext in _ALL_EXTS:
                    results.append(os.path.join(root, fname))
        return results

    # ── commit analysis ───────────────────────

    def _analyze_commits(self) -> Dict:
        return analyze_commits(self._repo)

    # ── documentation analysis ────────────────

    def _analyze_docs(self) -> Dict:
        return analyze_documentation(self._tmp_dir)

    # ── repo-level signals ────────────────────

    def _repo_level_signals(self, code: Dict, commit: Dict) -> Dict:
        """
        Compute repo-level heuristics that no single dimension captures.
        These look at relationships *between* dimensions.
        """
        signals: Dict = {}
        total_loc = commit.get("total_loc", 0)
        total_commits = commit.get("total_commits", 0)
        files_analyzed = code.get("files_analyzed", 0)

        # LOC-to-commit ratio — the most telling repo-level signal
        loc_per_commit = total_loc / max(total_commits, 1)
        signals["loc_per_commit"] = round(loc_per_commit, 2)

        # Average file size
        if files_analyzed > 0:
            avg_file_loc = total_loc / files_analyzed
            signals["avg_file_loc"] = round(avg_file_loc, 2)
        else:
            signals["avg_file_loc"] = 0.0

        # Score contribution
        bonus = 0.0

        # 1-2 commits, lots of code → very strong AI
        if total_commits <= 2 and total_loc > 1000:
            bonus += 0.20
        elif total_commits <= 2 and total_loc > 300:
            bonus += 0.12
        elif total_commits <= 5 and loc_per_commit > 500:
            bonus += 0.10

        # Many files but few commits → dumped project
        if files_analyzed > 10 and total_commits <= 3:
            bonus += 0.08

        # Counter-signal: many small commits → human
        if total_commits > 30 and loc_per_commit < 50:
            bonus -= 0.10
        elif total_commits > 15 and loc_per_commit < 80:
            bonus -= 0.05

        signals["repo_bonus"] = round(bonus, 4)
        return signals

    # ── aggregation ───────────────────────────

    def _aggregate(self, code: Dict, commit: Dict, doc: Dict) -> Dict:
        """Combine dimension scores into one final result."""
        code_score = code.get("code_ai_score", 0.5)
        commit_score = commit.get("commit_ai_score", 0.5)
        doc_score = doc.get("doc_ai_score", 0.5)

        # Repo-level bonus/penalty
        repo_signals = self._repo_level_signals(code, commit)
        repo_bonus = repo_signals.get("repo_bonus", 0.0)

        # Weighted average — code patterns carry the most weight
        weights = {"code": 0.45, "commit": 0.30, "doc": 0.25}
        base_score = (
            code_score * weights["code"]
            + commit_score * weights["commit"]
            + doc_score * weights["doc"]
        )

        # If any single dimension is very high, don't let averaging drown it
        # Boost: if strongest signal is ≥0.80, pull final score toward it
        strongest = max(code_score, commit_score, doc_score)
        if strongest >= 0.80:
            base_score = base_score * 0.7 + strongest * 0.3

        # Apply repo-level bonus
        final_score = base_score + repo_bonus
        final_score = round(max(0.0, min(final_score, 0.99)), 4)

        if final_score > 0.60:
            verdict = "Likely AI-Assisted"
        elif final_score < 0.35:
            verdict = "Likely Human-Written"
        else:
            verdict = "Uncertain / Mixed Signals"

        return {
            "repo_url": self.repo_url,
            "verdict": verdict,
            "final_score": final_score,
            "dimensions": {
                "code_patterns": {
                    "score": code_score,
                    "weight": weights["code"],
                    "files_analyzed": code.get("files_analyzed", 0),
                    "per_file": code.get("per_file", []),
                },
                "commit_behavior": {
                    "score": commit_score,
                    "weight": weights["commit"],
                    "details": {k: v for k, v in commit.items() if k != "commit_ai_score"},
                },
                "documentation": {
                    "score": doc_score,
                    "weight": weights["doc"],
                    "details": {k: v for k, v in doc.items() if k != "doc_ai_score"},
                },
            },
            "repo_signals": repo_signals,
        }
