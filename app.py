"""
ScanNex — AI-Assisted Code Detection System
Streamlit Web Application
"""

import streamlit as st
import time
from analyzers.repo_analyzer import RepoAnalyzer

# ─────────────────────────────────────────────
# Page config
# ─────────────────────────────────────────────

st.set_page_config(
    page_title="ScanNex — AI Code Detector",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ─────────────────────────────────────────────
# Custom CSS
# ─────────────────────────────────────────────

st.markdown("""
<style>
    /* ── Global ────────────────────────────── */
    .block-container { max-width: 900px; padding-top: 2rem; }

    /* ── Header ────────────────────────────── */
    .hero {
        text-align: center;
        padding: 2rem 0 1rem;
    }
    .hero h1 {
        font-size: 2.8rem;
        font-weight: 800;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.3rem;
    }
    .hero p {
        color: #888;
        font-size: 1.1rem;
    }

    /* ── Score card ─────────────────────────── */
    .score-card {
        text-align: center;
        padding: 2rem;
        border-radius: 16px;
        margin: 1.5rem 0;
    }
    .score-card.ai     { background: linear-gradient(135deg, #ff6b6b22, #ee5a2422); border: 2px solid #ff6b6b; }
    .score-card.human   { background: linear-gradient(135deg, #51cf6622, #2ecc7122); border: 2px solid #51cf66; }
    .score-card.mixed   { background: linear-gradient(135deg, #ffd43b22, #fab00522); border: 2px solid #ffd43b; }
    .score-number {
        font-size: 3.5rem;
        font-weight: 800;
        margin: 0.5rem 0;
    }
    .score-label {
        font-size: 1.3rem;
        font-weight: 600;
    }

    /* ── Dimension bars ────────────────────── */
    .dim-bar-bg {
        background: #e0e0e0;
        border-radius: 8px;
        height: 14px;
        overflow: hidden;
    }
    .dim-bar-fill {
        height: 100%;
        border-radius: 8px;
        transition: width 0.6s ease;
    }

    /* ── File table ─────────────────────────── */
    .file-row {
        display: flex;
        justify-content: space-between;
        padding: 0.5rem 0.75rem;
        border-bottom: 1px solid #eee;
        font-size: 0.9rem;
    }
    .file-row:hover { background: #f8f8f8; }

    /* hide streamlit branding */
    #MainMenu, footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
# Header
# ─────────────────────────────────────────────

st.markdown("""
<div class="hero">
    <h1>Scannex</h1>
    <p>AI-Assisted Code Detection through GitHub Repository Analysis</p>
</div>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
# Input
# ─────────────────────────────────────────────

col1, col2 = st.columns([4, 1])
with col1:
    repo_url = st.text_input(
        "GitHub Repository URL",
        placeholder="https://github.com/username/repo",
        label_visibility="collapsed",
    )
with col2:
    analyze_btn = st.button("Analyze", type="primary", use_container_width=True)

# ─────────────────────────────────────────────
# Analysis
# ─────────────────────────────────────────────

if analyze_btn and repo_url:
    # Basic URL validation
    if not repo_url.startswith("https://github.com/"):
        st.error("Please enter a valid GitHub repository URL (https://github.com/...)")
        st.stop()

    # Ensure URL ends with .git for cloning
    clone_url = repo_url if repo_url.endswith(".git") else repo_url + ".git"

    status = st.empty()
    progress_bar = st.progress(0)
    step_count = {"n": 0}

    def _progress(kind, msg):
        step_count["n"] += 1
        pct = min(step_count["n"] / 5, 1.0)
        progress_bar.progress(pct)
        status.info(f"⏳ {msg}")

    try:
        analyzer = RepoAnalyzer(clone_url, progress_callback=_progress)
        results = analyzer.run()
    except Exception as e:
        progress_bar.empty()
        status.empty()
        st.error(f"Analysis failed: {e}")
        st.stop()

    progress_bar.empty()
    status.empty()

    # ── Check if excluded ─────────────────────

    if results.get("excluded"):
        st.info(f"ℹ️ {results.get('message', 'This repository has been excluded from analysis.')}")
        st.stop()

    # ── Results ───────────────────────────────

    final = results["final_score"]
    verdict = results["verdict"]
    pct = int(final * 100)

    # Score card
    if final > 0.60:
        card_cls = "ai"
        color = "#ff6b6b"
    elif final < 0.35:
        card_cls = "human"
        color = "#51cf66"
    else:
        card_cls = "mixed"
        color = "#ffd43b"

    st.markdown(f"""
    <div class="score-card {card_cls}">
        <div class="score-label">{verdict}</div>
        <div class="score-number" style="color:{color}">{pct}%</div>
        <div style="color:#888">AI-Assistance Probability</div>
    </div>
    """, unsafe_allow_html=True)

    # ── Dimension breakdown ───────────────────

    st.subheader("Analysis Breakdown")

    dims = results["dimensions"]
    dim_labels = {
        "code_patterns": ("💻 Code Patterns", "Analyzes comment density, naming conventions, complexity, and structural consistency"),
        "commit_behavior": ("📝 Commit Behavior", "Evaluates commit message quality, size patterns, and timing"),
        "documentation": ("📖 Documentation", "Examines README structure and docstring coverage"),
    }

    for key, (label, desc) in dim_labels.items():
        dim = dims[key]
        score = dim["score"]
        weight = int(dim["weight"] * 100)
        score_pct = int(score * 100)

        if score > 0.60:
            bar_color = "#ff6b6b"
        elif score < 0.35:
            bar_color = "#51cf66"
        else:
            bar_color = "#ffd43b"

        col_a, col_b = st.columns([3, 1])
        with col_a:
            st.markdown(f"**{label}** — _{desc}_")
            st.markdown(f"""
            <div class="dim-bar-bg">
                <div class="dim-bar-fill" style="width:{score_pct}%; background:{bar_color};"></div>
            </div>
            """, unsafe_allow_html=True)
        with col_b:
            st.metric("Score", f"{score_pct}%", label_visibility="collapsed")

        st.caption(f"Weight: {weight}%")
        st.divider()

    # ── Detailed metrics (expandable) ─────────

    with st.expander("📊 Commit Behavior Details"):
        commit_details = dims["commit_behavior"].get("details", {})
        if commit_details:
            c1, c2, c3 = st.columns(3)
            c1.metric("Total Commits", commit_details.get("total_commits", 0))
            c2.metric("Total LOC Changed", f"{commit_details.get('total_loc', 0):,}")
            c3.metric("LOC / Commit", f"{commit_details.get('loc_per_commit', 0):,.0f}")

            c4, c5, c6 = st.columns(3)
            c4.metric("Conventional Msg %", f"{commit_details.get('msg_conventional_ratio', 0) * 100:.0f}%")
            c5.metric("Avg Commit Size", f"{commit_details.get('size_avg', 0):.0f} lines")
            c6.metric("Avg Message Length", f"{commit_details.get('msg_avg_length', 0):.0f} chars")

            c7, c8, c9 = st.columns(3)
            c7.metric("Large Commit %", f"{commit_details.get('large_commit_ratio', 0) * 100:.0f}%")
            c8.metric("Burst Commit %", f"{commit_details.get('burst_ratio', 0) * 100:.0f}%")
            c9.metric("Odd Hour %", f"{commit_details.get('odd_hour_ratio', 0) * 100:.0f}%")
            c5.metric("Large Commit %", f"{commit_details.get('large_commit_ratio', 0) * 100:.0f}%")
            c6.metric("Burst Commit %", f"{commit_details.get('burst_ratio', 0) * 100:.0f}%")

    with st.expander("📖 Documentation Details"):
        doc_details = dims["documentation"].get("details", {})
        if doc_details:
            c1, c2, c3 = st.columns(3)
            c1.metric("Has README", "✅" if doc_details.get("has_readme") else "❌")
            c2.metric("README Sections", doc_details.get("readme_sections", 0))
            c3.metric("Docstring Coverage", f"{doc_details.get('docstring_coverage', 0) * 100:.0f}%")

            c4, c5, c6 = st.columns(3)
            c4.metric("Python Files", doc_details.get("py_files_count", 0))
            c5.metric("Total Functions", doc_details.get("functions_total", 0))
            c6.metric("With Docstrings", doc_details.get("functions_with_docstring", 0))

    with st.expander("💻 Per-File Code Analysis"):
        per_file = dims["code_patterns"].get("per_file", [])
        if per_file:
            st.caption(f"{len(per_file)} files analyzed")
            for pf in sorted(per_file, key=lambda x: x.get("confidence", 0), reverse=True):
                conf = pf.get("confidence", 0.5)
                cls = pf.get("classification", "Unknown")
                fname = pf.get("file", "?")
                conf_pct = int(conf * 100)

                if conf > 0.60:
                    icon = "🔴"
                elif conf < 0.35:
                    icon = "🟢"
                else:
                    icon = "🟡"

                st.markdown(f"{icon} **{fname}** — {cls} ({conf_pct}%)")
        else:
            st.info("No supported code files found.")

    # Repo-level signals
    repo_signals = results.get("repo_signals", {})
    if repo_signals:
        with st.expander("🔗 Repo-Level Signals"):
            c1, c2, c3 = st.columns(3)
            c1.metric("LOC / Commit", f"{repo_signals.get('loc_per_commit', 0):,.0f}")
            c2.metric("Avg File Size", f"{repo_signals.get('avg_file_loc', 0):,.0f} LOC")
            bonus = repo_signals.get("repo_bonus", 0)
            c3.metric("Score Adjustment", f"{'+' if bonus >= 0 else ''}{bonus * 100:.1f}%")

elif analyze_btn and not repo_url:
    st.warning("Please enter a GitHub repository URL.")

# ─────────────────────────────────────────────
# Footer
# ─────────────────────────────────────────────

st.markdown("---")
st.caption("ScanNex • AI-Assisted Code Detection System • Built with Streamlit")
