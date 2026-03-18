# ScanNex — AI-Assisted Code Detection System

**Design and Implementation of an AI-Assisted Code Detection System through GitHub Repository Analysis**

ScanNex is a web-based tool that analyzes GitHub repositories to determine whether the code was written by a human or with AI assistance (e.g., GitHub Copilot, ChatGPT, Claude). It provides a probability score along with a detailed breakdown across three analysis dimensions.

---

## Table of Contents

- [Problem Statement](#problem-statement)
- [Features](#features)
- [How It Works](#how-it-works)
  - [1. Code Pattern Analysis](#1-code-pattern-analysis)
  - [2. Commit Behavior Analysis](#2-commit-behavior-analysis)
  - [3. Documentation Analysis](#3-documentation-analysis)
  - [Score Aggregation](#score-aggregation)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Usage](#usage)
- [Excluding Repositories](#excluding-repositories)
- [Technology Stack](#technology-stack)
- [Limitations](#limitations)
- [License](#license)

---

## Problem Statement

AI-powered code generation tools have transformed software development, but their adoption raises concerns in:

- **Academic settings** — verifying code originality in student submissions
- **Hiring processes** — assessing authentic programming skills
- **Code review** — understanding if a codebase is genuinely human-authored

Traditional plagiarism tools are ineffective here because AI-generated code is technically original — it just wasn't written by a human. ScanNex addresses this gap by analyzing behavioral and structural signals across an entire repository, not just individual files.

---

## Features

- **Repository-Level Analysis** — clones and analyzes the entire repo, not just snippets
- **Three Independent Dimensions** — code patterns, commit behavior, and documentation
- **Python & JavaScript Support** — analyzes `.py`, `.js`, and `.jsx` files
- **Per-File Breakdown** — see which specific files appear AI-generated
- **Repo-Level Heuristics** — cross-dimension signals like LOC-per-commit ratio
- **Exclusion List** — prevent specific repos from being analyzed
- **Clean Web Interface** — built with Streamlit; enter a URL, get results

---

## How It Works

ScanNex employs a **multi-signal detection approach** that scores repositories across three dimensions. Each dimension produces an independent probability score (0.0–1.0), which are then aggregated into a final AI-assistance probability.

### 1. Code Pattern Analysis

> **Weight: 45% of final score**

Each `.py` and `.js` file is individually analyzed for features that differ between human-written and AI-generated code.

#### Features Extracted

| Feature | What it measures | AI signal |
|---|---|---|
| **Token Entropy** | Shannon entropy of code tokens | AI code tends to have more uniform entropy |
| **Comment Ratio** | Lines starting with `#` or `//` vs total lines | AI over-comments; humans leave sparse comments |
| **Function Length Variance** | Standard deviation of function body sizes | AI produces uniform function lengths; humans vary |
| **Indentation Consistency** | Whether all indents are multiples of a base unit | AI is perfectly consistent |
| **Quote Consistency** | Ratio of dominant quote style to total | AI picks one style and sticks to it |
| **Import Organization** | Whether imports are grouped and sorted | AI organizes imports perfectly |
| **Pattern Repetition** | Frequency of repeated statement trigrams in AST | AI code is structurally repetitive |
| **Naming Conventions** | Snake_case ratio, average name length, single-letter vars | AI uses descriptive, consistent naming |
| **TODO/FIXME Comments** | Presence of TODO, FIXME, HACK, XXX | Humans leave these; AI almost never does |
| **Debug Prints** | `print("debug...")` or `console.log` left in code | Human habit; AI produces clean code |
| **Commented-Out Code** | `# if`, `// for`, etc. | Humans comment out code; AI doesn't |
| **Magic Numbers** | Hardcoded numbers other than 0, 1, 2 | Humans use magic numbers more often |
| **Trailing Whitespace** | Lines ending with spaces | Messy human formatting |
| **Generic Examples** | Words like `foo`, `bar`, `example`, `sample`, `demo` | AI uses placeholder names |
| **Docstrings** | Presence of function/class docstrings | AI nearly always generates docstrings |

#### Classification

Features are multiplied by learned weights (positive = AI indicator, negative = human indicator) and summed into a raw score. A sigmoid function maps this to a probability:

```
probability = 1 / (1 + e^(-score/6))
```

The divisor of 6 ensures good spread — scores don't cluster around 50%.

**For Python**, strong AI indicators include: `import_organization_score` (+3.0), `pattern_repetition_score` (+3.5), `generic_example_score` (+4.0). Strong human indicators include: `has_todo_comments` (−4.0), `has_debug_prints` (−3.5), `has_commented_code` (−3.0).

**For JavaScript**, additional features include: `function_style_consistency` (arrow vs traditional), `semicolon_consistency`, `has_callback_hell` (human indicator), `has_var_declarations` (older human code).

---

### 2. Commit Behavior Analysis

> **Weight: 30% of final score**

Git commit history reveals how code was written over time. AI-assisted projects exhibit distinct patterns.

#### Features Extracted

| Feature | What it measures | AI signal |
|---|---|---|
| **Total Commits** | Number of commits in history | Very few commits for lots of code → AI |
| **LOC per Commit** | Total lines changed / number of commits | >500 LOC/commit is suspicious |
| **Conventional Commits** | Ratio of `feat:`, `fix:`, `docs:` prefixed messages | AI tools produce perfectly structured messages |
| **Message Length** | Average commit message character count | AI messages fall in a 30–80 char sweet spot |
| **Large Commit Ratio** | Fraction of commits with >200 lines changed | AI generates entire features in one shot |
| **Burst Ratio** | Commits within 5 minutes of each other | Rapid-fire pastes of AI output |
| **Odd Hour Ratio** | Commits between midnight and 6 AM | Less meaningful alone, mild signal |

#### Key Scoring Rules

The commit analyzer applies **tiered penalties** based on the LOC-to-commit relationship:

- **1–2 commits with >500 LOC** → +6.0 raw score (very strong AI signal)
- **1–2 commits with >200 LOC** → +4.0
- **≤5 commits with >500 LOC/commit** → +3.5
- **>1000 LOC/commit in general** → +3.0

Counter-signals (human behavior):
- **>20 commits with <50 LOC/commit** → −3.0 (many small incremental commits)
- **>10 commits with <100 LOC/commit** → −1.5

The sigmoid divisor is 5:

```
probability = 1 / (1 + e^(-score/5))
```

**Example**: A repo with 1 commit and 8,000 lines of code scores ~91% on this dimension — because no human writes 8k lines and commits them all at once.

---

### 3. Documentation Analysis

> **Weight: 25% of final score**

AI tends to produce highly standardized, template-like documentation.

#### Features Extracted

| Feature | What it measures | AI signal |
|---|---|---|
| **Has README** | Whether README.md exists | No README → slightly human (WIP projects) |
| **README Sections** | Number of markdown headings | ≥6 sections → AI (comprehensive templates) |
| **Standard Section Ratio** | How many of 15 standard sections appear (Install, Usage, License, etc.) | High ratio → AI follows templates |
| **Badges** | `[![badge](url)](url)` patterns | AI-generated READMEs often include badges |
| **Table of Contents** | Presence of "Table of Contents" heading | AI includes this; humans often skip it |
| **Code Blocks** | Presence of ` ``` ` fenced code blocks | Both use these; mildly AI |
| **Docstring Coverage** | Ratio of Python functions with docstrings | >80% → strong AI signal; humans rarely document every function |

---

### Score Aggregation

The three dimension scores are combined using weighted averaging with two additional mechanisms:

#### 1. Weighted Base Score

```
base = code_score × 0.45 + commit_score × 0.30 + doc_score × 0.25
```

#### 2. Strong Signal Boost

If any single dimension scores ≥80%, the final score is pulled toward it to prevent averaging from drowning out a strong signal:

```
if strongest_dimension ≥ 0.80:
    base = base × 0.70 + strongest × 0.30
```

#### 3. Repo-Level Bonus/Penalty

Cross-dimension heuristics adjust the score:

| Condition | Adjustment |
|---|---|
| ≤2 commits AND >1000 LOC | +20% |
| ≤2 commits AND >300 LOC | +12% |
| ≤5 commits AND >500 LOC/commit | +10% |
| >10 files AND ≤3 commits | +8% |
| >30 commits AND <50 LOC/commit | −10% |
| >15 commits AND <80 LOC/commit | −5% |

#### Final Verdict

| Score | Verdict |
|---|---|
| >60% | Likely AI-Assisted |
| <35% | Likely Human-Written |
| 35–60% | Uncertain / Mixed Signals |

---

## Project Structure

```
ScanNex/
├── app.py                    # Streamlit web interface
├── analyzers/
│   ├── __init__.py
│   ├── code_analyzer.py      # Code pattern analysis (Python & JS)
│   ├── commit_analyzer.py    # Git commit behavior analysis
│   ├── doc_analyzer.py       # README & docstring analysis
│   └── repo_analyzer.py      # Orchestrator — clones, analyzes, aggregates
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Installation

### Prerequisites

- Python 3.10+
- Git (must be on PATH)

### Setup

```bash
git clone <your-repo-url>
cd ScanNex
pip install -r requirements.txt
```

---

## Usage

```bash
streamlit run app.py
```

Open **http://localhost:8501** in your browser, paste a GitHub repository URL, and click **Analyze**.

The results page shows:
- **Overall AI probability** with verdict
- **Dimension breakdown** (code, commits, documentation) with individual scores
- **Expandable details** for each dimension
- **Per-file analysis** showing which files appear AI-generated

---

## Excluding Repositories

To prevent specific repositories from being analyzed (for example, your own project), edit the `_EXCLUDED_REPOS` set in `analyzers/repo_analyzer.py`:

```python
_EXCLUDED_REPOS: set[str] = {
    "yourusername/scannex",
}
```

When an excluded repo URL is entered, the app will show an info message instead of running the analysis.

---

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.10+ |
| Web Framework | Streamlit |
| Git Operations | GitPython |
| Code Parsing | Python `ast`, `tokenize`, `re` (stdlib) |
| Classification | Weighted heuristic scoring with sigmoid normalization |
| NLP (Commit Messages) | Regex-based conventional commit detection |

No external ML libraries (sklearn, etc.) are needed — the classifier uses a hand-tuned weighted scoring system with sigmoid normalization.

---

## Limitations

- Only analyzes **Python** and **JavaScript** files (other languages are skipped)
- Heuristic-based — not a trained ML model, so accuracy is approximate
- Shallow clone (depth=100) means very old commit history may be truncated
- Large repositories (>500 commits, thousands of files) may take longer to analyze
- Cannot detect AI assistance at the line level — only at the file/repo level
- Results are probabilistic estimates, not definitive verdicts

---

## License

MIT
