"""
Code Pattern Analyzer
Analyzes code files for patterns indicative of AI-generated code.
Supports Python and JavaScript files.
"""

import ast
import math
import re
from collections import Counter
from typing import Dict, List, Tuple, Union


# ─────────────────────────────────────────────
# Python Analyzer
# ─────────────────────────────────────────────

class PythonAnalyzer:
    """Analyzes Python code for AI-generated patterns."""

    def __init__(self, code: str):
        self.code = code
        self.lines = code.splitlines()
        self.tree = None

    def extract_features(self) -> Dict[str, Union[bool, float, int]]:
        features = {}
        try:
            self.tree = ast.parse(self.code)
        except Exception:
            return self._defaults()

        features.update(self._basic_metrics())
        features.update(self._structural_patterns())
        features.update(self._naming_patterns())
        features.update(self._consistency_metrics())
        features.update(self._code_smells())
        features.update(self._ai_patterns())
        return features

    # ── basic metrics ─────────────────────────

    def _basic_metrics(self) -> Dict:
        f = {
            "function_count": 0,
            "loop_count": 0,
            "try_except_count": 0,
            "max_ast_depth": 0,
            "token_entropy": 0.0,
            "comment_ratio": 0.0,
            "total_lines": len(self.lines),
        }
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                f["function_count"] += 1
            elif isinstance(node, (ast.For, ast.While, ast.AsyncFor)):
                f["loop_count"] += 1
            elif isinstance(node, ast.Try):
                f["try_except_count"] += 1
        f["max_ast_depth"] = self._max_depth(self.tree)

        tokens = self._extract_tokens()
        if tokens:
            f["token_entropy"] = _entropy(tokens)

        comment_lines = sum(1 for l in self.lines if l.strip().startswith("#"))
        if self.lines:
            f["comment_ratio"] = comment_lines / len(self.lines)
        return f

    # ── structural ────────────────────────────

    def _structural_patterns(self) -> Dict:
        f = {
            "has_main_guard": False,
            "has_docstrings": False,
            "function_length_variance": 0.0,
            "uses_comprehensions": False,
            "uses_f_strings": False,
            "import_organization_score": 0.0,
        }
        for node in ast.walk(self.tree):
            if isinstance(node, ast.If) and self._is_main_guard(node):
                f["has_main_guard"] = True
        funcs = [n for n in ast.walk(self.tree) if isinstance(n, ast.FunctionDef)]
        if funcs:
            for fn in funcs:
                if ast.get_docstring(fn):
                    f["has_docstrings"] = True
                    break
            lengths = [len(fn.body) for fn in funcs]
            if len(lengths) > 1:
                f["function_length_variance"] = _std_dev([float(x) for x in lengths])
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.ListComp, ast.DictComp, ast.SetComp, ast.GeneratorExp)):
                f["uses_comprehensions"] = True
            if isinstance(node, ast.JoinedStr):
                f["uses_f_strings"] = True
        f["import_organization_score"] = self._import_org_score()
        return f

    # ── naming ────────────────────────────────

    def _naming_patterns(self) -> Dict:
        f = {
            "uses_snake_case_ratio": 0.0,
            "meaningful_name_ratio": 0.0,
            "single_letter_var_ratio": 0.0,
            "avg_name_length": 0.0,
        }
        names = []
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Name):
                names.append(node.id)
            elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                names.append(node.name)
        if not names:
            return f
        sc = sum(1 for n in names if re.match(r"^[a-z_][a-z0-9_]*$", n))
        f["uses_snake_case_ratio"] = sc / len(names)
        sl = [n for n in names if len(n) == 1 and n not in "ijkxyz"]
        f["single_letter_var_ratio"] = len(sl) / len(names)
        f["avg_name_length"] = sum(len(n) for n in names) / len(names)
        meaningless = {"tmp", "temp", "var", "val", "res", "ret", "obj", "item"}
        meaningful = [n for n in names if len(n) > 3 and n.lower() not in meaningless]
        f["meaningful_name_ratio"] = len(meaningful) / len(names)
        return f

    # ── consistency ───────────────────────────

    def _consistency_metrics(self) -> Dict:
        f = {
            "indentation_consistency": 0.0,
            "quote_consistency": 0.0,
            "pattern_repetition_score": 0.0,
        }
        indents = [len(l) - len(l.lstrip()) for l in self.lines if l.strip() and (len(l) - len(l.lstrip())) > 0]
        if indents:
            base = min(indents)
            f["indentation_consistency"] = 1.0 if all(i % base == 0 for i in indents) else 0.5
        sq = self.code.count("'")
        dq = self.code.count('"')
        total_q = sq + dq
        if total_q > 0:
            f["quote_consistency"] = max(sq, dq) / total_q
        f["pattern_repetition_score"] = self._pattern_rep()
        return f

    # ── code smells ───────────────────────────

    def _code_smells(self) -> Dict:
        f = {
            "has_todo_comments": bool(re.search(r"#\s*(TODO|FIXME|HACK|XXX|BUG)", self.code, re.I)),
            "has_debug_prints": bool(re.search(r'print\s*\(["\']debug', self.code)),
            "has_commented_code": bool(re.search(r"#\s*(if|for|while|def|class|import|return)\s", self.code)),
            "has_magic_numbers": False,
            "has_long_lines": any(len(l) > 100 for l in self.lines),
            "has_trailing_whitespace": any(l.rstrip() != l for l in self.lines),
        }
        if self.tree:
            for node in ast.walk(self.tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                    if node.value not in (0, 1, 2, -1, 10, 100, 1000):
                        f["has_magic_numbers"] = True
                        break
        return f

    # ── AI-specific ───────────────────────────

    def _ai_patterns(self) -> Dict:
        f: Dict[str, float] = {}
        generic = len(re.findall(r"\b(foo|bar|baz|example|test|sample|demo)\b", self.code, re.I))
        f["generic_example_score"] = min(generic / max(len(self.lines), 1), 1.0)
        comment_lines = [l for l in self.lines if l.strip().startswith("#")]
        avg_clen = sum(len(c) for c in comment_lines) / max(len(comment_lines), 1)
        f["over_explanation_score"] = min(avg_clen / 80, 1.0)
        ph = len(re.findall(r"(Your|TODO:|FIXME:|INSERT|REPLACE|your_|my_|some_)", self.code, re.I))
        f["placeholder_score"] = min(ph / 10, 1.0)
        return f

    # ── helpers ────────────────────────────────

    def _max_depth(self, node, depth=0):
        md = depth
        for ch in ast.iter_child_nodes(node):
            md = max(md, self._max_depth(ch, depth + 1))
        return md

    def _extract_tokens(self):
        import tokenize, io
        tokens = []
        try:
            for tok in tokenize.generate_tokens(io.StringIO(self.code).readline):
                if tok.type not in (tokenize.INDENT, tokenize.DEDENT, tokenize.NEWLINE,
                                    tokenize.NL, tokenize.COMMENT, tokenize.ENCODING):
                    tokens.append(tok.string)
        except Exception:
            pass
        return tokens

    @staticmethod
    def _is_main_guard(node):
        if not isinstance(node.test, ast.Compare):
            return False
        if not isinstance(node.test.left, ast.Name) or node.test.left.id != "__name__":
            return False
        return any(isinstance(c, ast.Constant) and c.value == "__main__" for c in node.test.comparators)

    def _import_org_score(self):
        imp_lines = [(i, l.strip()) for i, l in enumerate(self.lines) if l.strip().startswith(("import ", "from "))]
        if len(imp_lines) < 2:
            return 0.0
        groups, cur = [], [imp_lines[0]]
        for j in range(1, len(imp_lines)):
            if imp_lines[j][0] - imp_lines[j - 1][0] == 1:
                cur.append(imp_lines[j])
            else:
                groups.append(cur)
                cur = [imp_lines[j]]
        groups.append(cur)
        sc = sum(1 for g in groups if [l for _, l in g] == sorted(l for _, l in g))
        return sc / len(groups)

    def _pattern_rep(self):
        if not self.tree:
            return 0.0
        pats = [type(n).__name__ for n in ast.walk(self.tree) if isinstance(n, ast.stmt)]
        if len(pats) < 5:
            return 0.0
        cnts = Counter(tuple(pats[i : i + 3]) for i in range(len(pats) - 2))
        return min(max(cnts.values()) / len(pats), 1.0) if cnts else 0.0

    @staticmethod
    def _defaults():
        return {
            "has_main_guard": False, "has_docstrings": False, "function_length_variance": 0.0,
            "uses_comprehensions": False, "uses_f_strings": False, "import_organization_score": 0.0,
            "uses_snake_case_ratio": 0.0, "meaningful_name_ratio": 0.0, "single_letter_var_ratio": 0.0,
            "avg_name_length": 0.0, "indentation_consistency": 0.0, "quote_consistency": 0.0,
            "pattern_repetition_score": 0.0, "has_todo_comments": False, "has_debug_prints": False,
            "has_commented_code": False, "has_magic_numbers": False, "has_long_lines": False,
            "has_trailing_whitespace": False, "generic_example_score": 0.0,
            "over_explanation_score": 0.0, "placeholder_score": 0.0,
            "function_count": 0, "loop_count": 0, "try_except_count": 0,
            "max_ast_depth": 0, "token_entropy": 0.0, "comment_ratio": 0.0, "total_lines": 0,
        }


# ─────────────────────────────────────────────
# JavaScript Analyzer
# ─────────────────────────────────────────────

class JavaScriptAnalyzer:
    """Analyzes JavaScript code for AI-generated patterns."""

    def __init__(self, code: str):
        self.code = code
        self.lines = code.splitlines()

    def extract_features(self) -> Dict[str, Union[bool, float, int]]:
        f: Dict = {}
        f.update(self._structural())
        f.update(self._naming())
        f.update(self._consistency())
        f.update(self._smells())
        f.update(self._ai_patterns())
        return f

    def _structural(self) -> Dict:
        return {
            "uses_arrow_functions": bool(re.search(r"=>", self.code)),
            "uses_async_await": bool(re.search(r"\basync\s+|await\s+", self.code)),
            "uses_destructuring": bool(re.search(r"const\s*\{[^}]+\}\s*=|const\s*\[[^\]]+\]\s*=", self.code)),
            "uses_template_literals": bool(re.search(r"`[^`]*\$\{[^}]+\}[^`]*`", self.code)),
            "uses_optional_chaining": bool(re.search(r"\?\.", self.code)),
            "import_export_usage": bool(re.search(r"^\s*(import|export)\s+", self.code, re.M)),
            "function_style_consistency": self._func_consistency(),
        }

    def _naming(self) -> Dict:
        names = re.findall(r"(?:var|let|const|function)\s+([a-zA-Z_$][a-zA-Z0-9_$]*)", self.code)
        if not names:
            return {"uses_camelCase_ratio": 0.0, "single_letter_var_ratio": 0.0, "avg_name_length": 0.0, "meaningful_name_ratio": 0.0}
        camel = sum(1 for n in names if re.match(r"^[a-z][a-zA-Z0-9]*$", n))
        sl = [n for n in names if len(n) == 1 and n not in "ijkxy"]
        meaningless = {"tmp", "temp", "var", "val", "res", "ret", "obj", "item", "data", "arr"}
        meaningful = [n for n in names if len(n) > 3 and n.lower() not in meaningless]
        return {
            "uses_camelCase_ratio": camel / len(names),
            "single_letter_var_ratio": len(sl) / len(names),
            "avg_name_length": sum(len(n) for n in names) / len(names),
            "meaningful_name_ratio": len(meaningful) / len(names),
        }

    def _consistency(self) -> Dict:
        f: Dict[str, float] = {"semicolon_consistency": 0.0, "quote_consistency": 0.0,
                                "indentation_consistency": 0.0, "pattern_repetition_score": 0.0}
        # semicolons
        need_semi = [l.strip() for l in self.lines if l.strip() and not l.strip().endswith(("{", "}", ";", ",", "//", "/*", "*/"))]
        if need_semi:
            with_s = sum(1 for l in need_semi if l.endswith(";"))
            f["semicolon_consistency"] = max(with_s, len(need_semi) - with_s) / len(need_semi)
        sq = len(re.findall(r"'[^']*'", self.code))
        dq = len(re.findall(r'"[^"]*"', self.code))
        total_q = sq + dq
        if total_q > 0:
            f["quote_consistency"] = max(sq, dq) / total_q
        indents = [len(l) - len(l.lstrip()) for l in self.lines if l.strip() and (len(l) - len(l.lstrip())) > 0]
        if indents:
            base = 2 if any(i % 2 == 0 and i % 4 != 0 for i in indents) else 4
            f["indentation_consistency"] = 1.0 if all(i % base == 0 for i in indents) else 0.5
        # pattern repetition
        kw = re.compile(r"\b(if|for|while|function|const|let|var|return|class)\b")
        pats = []
        for l in self.lines:
            pats.extend(kw.findall(l))
        if len(pats) >= 5:
            cnts = Counter(tuple(pats[i : i + 3]) for i in range(len(pats) - 2))
            f["pattern_repetition_score"] = min(max(cnts.values()) / len(pats), 1.0) if cnts else 0.0
        return f

    def _smells(self) -> Dict:
        return {
            "has_console_log": bool(re.search(r"console\.(log|debug|warn|error)", self.code)),
            "has_debugger": bool(re.search(r"\bdebugger\s*;", self.code)),
            "has_todo_comments": bool(re.search(r"//\s*(TODO|FIXME|HACK|XXX|BUG)", self.code, re.I)),
            "has_commented_code": bool(re.search(r"//\s*(if|for|while|function|const|let|var|return)\s", self.code)),
            "has_var_declarations": bool(re.search(r"\bvar\s+", self.code)),
            "has_long_lines": any(len(l) > 100 for l in self.lines),
            "has_callback_hell": bool(re.search(r"function\s*\([^)]*\)\s*\{[^}]*function\s*\([^)]*\)\s*\{", self.code)),
        }

    def _ai_patterns(self) -> Dict:
        generic = len(re.findall(r"\b(foo|bar|baz|example|test|sample|demo|myFunction|myVariable)\b", self.code, re.I))
        has_example = bool(re.search(r"(John Doe|jane@example\.com|Lorem ipsum|example\.com|123 Main St)", self.code))
        ph = len(re.findall(r"(Your|TODO:|FIXME:|INSERT|REPLACE|your-|my-)", self.code, re.I))
        comment_lines = sum(1 for l in self.lines if l.strip().startswith("//"))
        return {
            "generic_example_score": min(generic / max(len(self.lines), 1), 1.0),
            "has_example_data": has_example,
            "placeholder_score": min(ph / 10, 1.0),
            "excessive_comments_ratio": (comment_lines / len(self.lines)) if self.lines else 0.0,
        }

    def _func_consistency(self):
        trad = len(re.findall(r"function\s+\w+\s*\(", self.code))
        arrow = len(re.findall(r"=>", self.code))
        total = trad + arrow
        return (max(trad, arrow) / total) if total else 0.0


# ─────────────────────────────────────────────
# Classifiers
# ─────────────────────────────────────────────

_PYTHON_WEIGHTS = {
    # Strong AI indicators
    "import_organization_score": 3.0, "indentation_consistency": 2.5,
    "quote_consistency": 2.0, "pattern_repetition_score": 3.5,
    "generic_example_score": 4.0, "over_explanation_score": 2.0,
    "comment_ratio": 2.0,  # AI tends to over-comment
    "has_docstrings": 1.5,  # AI nearly always adds docstrings
    # Strong human indicators
    "has_todo_comments": -4.0, "has_debug_prints": -3.5,
    "has_commented_code": -3.0, "has_magic_numbers": -2.0,
    "has_long_lines": -1.5, "has_trailing_whitespace": -2.5,
    "single_letter_var_ratio": -1.5, "function_length_variance": -2.0,
    "has_main_guard": -0.5, "uses_comprehensions": -0.5,
    "meaningful_name_ratio": -0.3, "placeholder_score": 2.5,
}

_JS_WEIGHTS = {
    # Strong AI indicators
    "function_style_consistency": 2.5, "semicolon_consistency": 2.0,
    "quote_consistency": 2.0, "indentation_consistency": 2.5,
    "pattern_repetition_score": 3.5, "generic_example_score": 4.0,
    "placeholder_score": 3.5, "has_example_data": 3.0,
    "excessive_comments_ratio": 2.5,
    # Strong human indicators
    "has_console_log": -3.0, "has_debugger": -4.0,
    "has_todo_comments": -4.0, "has_commented_code": -3.0,
    "has_var_declarations": -1.5, "has_long_lines": -1.5,
    "has_callback_hell": -2.0, "single_letter_var_ratio": -1.5,
    # Mild indicators
    "uses_arrow_functions": 0.3, "uses_async_await": 0.3,
    "meaningful_name_ratio": -0.5,
}


def _classify(features: Dict, weights: Dict) -> Tuple[str, float]:
    score = 0.0
    for feat, val in features.items():
        if feat in weights:
            if isinstance(val, bool):
                nv = 1.0 if val else 0.0
            elif isinstance(val, (int, float)):
                nv = float(val)
            else:
                continue
            score += weights[feat] * nv

    # Sigmoid with divisor=6 (was 10) — much better spread.
    # score=-6 → prob≈0.27, score=0 → 0.50, score=6 → 0.73, score=12 → 0.88
    prob = 1 / (1 + math.exp(-score / 6))
    prob = min(prob, 0.99)  # cap at 99%

    if prob > 0.65:
        label = "AI-Generated Code"
    elif prob < 0.35:
        label = "Human-Written Code"
    else:
        label = "Uncertain (Mixed Signals)"
    return label, round(prob, 4)


# ─────────────────────────────────────────────
# Utilities
# ─────────────────────────────────────────────

def _entropy(tokens: List[str]) -> float:
    if not tokens:
        return 0.0
    c = Counter(tokens)
    total = len(tokens)
    return -sum((cnt / total) * math.log2(cnt / total) for cnt in c.values() if cnt > 0)


def _std_dev(vals: List[float]) -> float:
    if len(vals) < 2:
        return 0.0
    mean = sum(vals) / len(vals)
    return math.sqrt(sum((x - mean) ** 2 for x in vals) / len(vals))


# ─────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────

def analyze_code(code: str, language: str) -> Dict:
    """Analyze a single code string. Returns dict with features, classification, confidence."""
    lang = language.lower()
    if lang in ("python", "py"):
        feats = PythonAnalyzer(code).extract_features()
        label, conf = _classify(feats, _PYTHON_WEIGHTS)
    elif lang in ("javascript", "js", "jsx"):
        feats = JavaScriptAnalyzer(code).extract_features()
        label, conf = _classify(feats, _JS_WEIGHTS)
    else:
        return {"error": f"Unsupported language: {language}"}

    return {
        "classification": label,
        "confidence": conf,
        "language": lang,
        "features": feats,
    }
