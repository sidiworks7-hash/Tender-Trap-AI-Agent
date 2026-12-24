"""Tender Trap - AI Government Tender Investigator."""

import html
import json
import os
import tempfile

import streamlit as st

from agent import run_agent, AgentError
from pdf_processor import process_tender_pdf


# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="Tender Trap | AI Government Tender Investigator",
    page_icon="🛡️",
    layout="wide",
)

NAV_OPTIONS = ["Home", "Tender Analysis", "Eligibility Check"]


# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

if "nav_page" not in st.session_state:
    st.session_state["nav_page"] = "Home"

if "analysis_result" not in st.session_state:
    st.session_state["analysis_result"] = None

if "tender_requirements" not in st.session_state:
    st.session_state["tender_requirements"] = None

if "business_profile" not in st.session_state:
    st.session_state["business_profile"] = None

if "tenders_scanned" not in st.session_state:
    st.session_state["tenders_scanned"] = 0


# --------------------------------------------------
# CUSTOM UI STYLING
# --------------------------------------------------

def apply_styles():
    """Apply the Tender Trap blue-and-white theme."""

    st.markdown(
        """
        <style>
        .stApp {
            background-color: #f4f7fc;
            color: #17243b;
        }

        [data-testid="stSidebar"] {
            background-color: #101c32;
        }

        [data-testid="stSidebar"] * {
            color: #e7efff;
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] label {
            color: #e7efff !important;
        }

        .tt-sidebar-brand {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 12px 4px 20px 4px;
        }

        .tt-sidebar-logo {
            background: #2563eb;
            border-radius: 12px;
            padding: 12px;
            font-size: 25px;
        }

        .tt-sidebar-title {
            font-size: 21px;
            font-weight: 800;
            color: white;
        }

        .tt-sidebar-sub {
            color: #a9bddc;
            font-size: 12px;
        }

        .tt-nav-label {
            color: #91a8ca;
            font-size: 11px;
            letter-spacing: 2px;
            font-weight: 700;
            margin-bottom: 12px;
        }

        .tt-sidebar-status {
            background: #1c2c47;
            border: 1px solid #304564;
            border-radius: 12px;
            padding: 14px;
            font-size: 12px;
            color: #b8c9e4;
        }

        .tt-status-dot {
            display: inline-block;
            height: 9px;
            width: 9px;
            background: #22c55e;
            border-radius: 50%;
            margin-right: 8px;
        }

        .tt-hero {
            background: linear-gradient(120deg, #102b52, #1764bd);
            border-radius: 18px;
            padding: 35px;
            color: white;
            margin-bottom: 24px;
        }

        .tt-hero h1 {
            color: white;
            font-size: 34px;
            font-weight: 800;
            margin-top: 14px;
        }

        .tt-hero p {
            color: #dceaff;
            font-size: 15px;
            max-width: 780px;
            line-height: 1.7;
        }

        .tt-hero-badge {
            display: inline-block;
            background: #ffffff20;
            border: 1px solid #ffffff50;
            padding: 7px 13px;
            border-radius: 30px;
            font-size: 11px;
            letter-spacing: 1px;
            text-transform: uppercase;
        }

        .tt-card {
            background: white;
            border: 1px solid #e2eaf5;
            border-radius: 15px;
            padding: 19px;
            min-height: 140px;
            box-shadow: 0 4px 14px #19375c0a;
        }

        .tt-card-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .tt-card-label {
            color: #64748b;
            font-size: 12px;
            font-weight: 600;
        }

        .tt-card-icon {
            font-size: 21px;
        }

        .tt-card-value {
            color: #102b52;
            font-size: 29px;
            font-weight: 800;
            margin-top: 14px;
        }

        .tt-card-hint {
            color: #94a3b8;
            font-size: 11px;
            margin-top: 5px;
        }

        .tt-panel {
            background: white;
            border: 1px solid #e2eaf5;
            border-radius: 15px;
            padding: 22px;
            margin-bottom: 16px;
        }

        .tt-panel-title {
            color: #102b52;
            font-size: 19px;
            font-weight: 750;
        }

        .tt-panel-sub {
            color: #8291a7;
            font-size: 12px;
            margin-top: 5px;
        }

        .tt-empty-state {
            background: #f6f9fe;
            border: 1px dashed #cbd8eb;
            border-radius: 12px;
            padding: 25px;
            margin-top: 18px;
            color: #53657e;
            text-align: center;
        }

        .tt-action-card {
            background: #f5f8fe;
            border: 1px solid #e1eafa;
            border-radius: 12px;
            padding: 16px;
            margin-top: 12px;
            color: #19385f;
        }

        .tt-action-card p {
            color: #74849b;
            font-size: 12px;
            margin-bottom: 0;
        }

        .tt-file-meta {
            display: flex;
            gap: 30px;
            background: white;
            border: 1px solid #dce7f5;
            border-radius: 12px;
            padding: 17px;
            margin: 15px 0;
        }

        .tt-file-meta-item span {
            display: block;
            color: #8291a7;
            font-size: 11px;
        }

        .tt-file-meta-item strong {
            color: #17365d;
            font-size: 14px;
        }

        div.stButton > button[kind="primary"] {
            background: #1764bd;
            border: none;
            border-radius: 9px;
            font-weight: 700;
            color: white;
        }

        div.stButton > button {
            border-radius: 9px;
        }

        h1, h2, h3 {
            color: #102b52;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


apply_styles()


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def format_file_size(num_bytes):
    """Format file size."""

    if num_bytes < 1024:
        return f"{num_bytes} B"

    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"

    return f"{num_bytes / (1024 * 1024):.2f} MB"


def navigate_to(page_name):
    """Navigate between pages using a Streamlit callback."""

    st.session_state["nav_page"] = page_name


def render_metric_card(label, value, icon, hint):
    """Display dashboard metric cards."""

    st.markdown(
        f"""
        <div class="tt-card">
            <div class="tt-card-top">
                <span class="tt-card-label">{label}</span>
                <span class="tt-card-icon">{icon}</span>
            </div>
            <div class="tt-card-value">{value}</div>
            <div class="tt-card-hint">{hint}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_report(report):
    """Display the actual agent eligibility report."""

    recommendation = report.get("recommendation", "UNKNOWN")

    st.markdown("---")
    st.subheader("Eligibility Decision")

    if recommendation == "GO":
        st.success("GO — All checked mandatory requirements passed.")
    else:
        st.error(
            "NO-GO — One or more mandatory requirements failed "
            "or could not be verified."
        )

    st.write(report.get("summary", ""))

    passed = report.get("met_requirements", [])
    failed = report.get("failed_conditions", [])
    missing = report.get("missing_information", [])
    risks = report.get("rejection_risks", [])
    next_steps = report.get("next_steps", [])

    total = len(passed) + len(failed) + len(missing)
    score = round((len(passed) / total) * 100) if total else 0

    col1, col2, col3 = st.columns(3)

    col1.metric("Requirements Passed", len(passed))
    col2.metric("Failed Conditions", len(failed))
    col3.metric("Compliance Score", f"{score}%")

    st.progress(score / 100)

    left, right = st.columns(2)

    with left:
        st.markdown("### Requirements Met")

        if passed:
            for item in passed:
                st.success(item)
        else:
            st.write("No passed requirements yet.")

        st.markdown("### Failed Conditions")

        if failed:
            for item in failed:
                st.error(item)
        else:
            st.write("No failed conditions reported.")

    with right:
        st.markdown("### Missing Information")

        if missing:
            for item in missing:
                st.warning(item)
        else:
            st.write("No missing information reported.")

        st.markdown("### Rejection Risks")

        if risks:
            for item in risks:
                st.write("⚠️", item)
        else:
            st.write("No additional risks reported by the agent.")

    st.markdown("### Recommended Next Steps")

    if next_steps:
        for item in next_steps:
            st.write("•", item)
    else:
        st.write("Review all tender conditions before bidding.")

    st.info(
        report.get(
            "disclaimer",
            "This is a preliminary assessment. Always read the official tender."
        )
    )

    st.download_button(
        "Download Eligibility Report",
        data=json.dumps(report, indent=4),
        file_name="tender_trap_eligibility_report.json",
        mime="application/json",
        use_container_width=True,
    )


# --------------------------------------------------
# HOME DASHBOARD
# --------------------------------------------------

def render_home():
    """Render the Home dashboard."""

    report = st.session_state.get("analysis_result")

    tenders_scanned = st.session_state["tenders_scanned"]

    eligible_tenders = (
        1 if report and report.get("recommendation") == "GO" else 0
    )

    risk_flags = 0
    match_score = "—"

    if report:
        failed = report.get("failed_conditions", [])
        missing = report.get("missing_information", [])

        risk_flags = len(failed) + len(missing)

        total = (
            len(report.get("met_requirements", []))
            + len(failed)
            + len(missing)
        )

        if total:
            match_score = (
                f"{round(len(report.get('met_requirements', [])) / total * 100)}%"
            )

    st.markdown(
        """
        <div class="tt-hero">
            <div class="tt-hero-badge">
                AI Government Tender Investigator
            </div>
            <h1>Welcome to Tender Trap</h1>
            <p>
                Screen government tender documents for hidden compliance traps,
                high-risk clauses and vendor eligibility gaps before
                committing resources to a bid.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        render_metric_card(
            "Tenders Scanned",
            tenders_scanned,
            "📄",
            "Documents analyzed this session",
        )

    with col2:
        render_metric_card(
            "Eligible Tenders",
            eligible_tenders,
            "✅",
            "Passing mandatory checks",
        )

    with col3:
        render_metric_card(
            "Risk Flags",
            risk_flags,
            "⚠️",
            "Failed or unverified conditions",
        )

    with col4:
        render_metric_card(
            "Average Match Score",
            match_score,
            "🎯",
            "Based on the latest analysis",
        )

    st.markdown("<br>", unsafe_allow_html=True)

    left_col, right_col = st.columns([1.45, 1], gap="large")

    with left_col:
        st.markdown(
            """
            <div class="tt-panel">
                <div class="tt-panel-title">Recent Activity</div>
                <p class="tt-panel-sub">
                    Tender scans and eligibility checks
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if report:
            st.success(
                f"Latest analysis: {report.get('recommendation', 'UNKNOWN')}"
            )
            st.write(report.get("summary", "Analysis completed."))
        else:
            st.info("No recent tender activity yet.")

    with right_col:
        st.markdown(
            """
            <div class="tt-panel">
                <div class="tt-panel-title">Quick Actions</div>
                <p class="tt-panel-sub">
                    Jump directly into your core workflows
                </p>
                <div class="tt-action-card">
                    <strong>1. Analyze a Tender PDF</strong>
                    <p>
                        Extract requirements and check tender eligibility.
                    </p>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.button(
            "Upload Tender",
            type="primary",
            use_container_width=True,
            on_click=navigate_to,
            args=("Tender Analysis",),
        )

        st.markdown(
            """
            <div class="tt-action-card">
                <strong>2. View Eligibility Report</strong>
                <p>
                    Review passed conditions, failures and missing information.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.button(
            "Check Eligibility",
            use_container_width=True,
            on_click=navigate_to,
            args=("Eligibility Check",),
        )


# --------------------------------------------------
# TENDER ANALYSIS
# --------------------------------------------------

def render_tender_analysis():
    """Upload a tender PDF and run the real agent."""

    st.markdown(
        """
        <div class="tt-hero">
            <div class="tt-hero-badge">Module · Tender Investigation</div>
            <h1>Tender Analysis</h1>
            <p>
                Upload a government tender PDF, extract its requirements,
                and evaluate your business eligibility using the AI agent.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="tt-panel">
            <div class="tt-panel-title">Upload Tender Document</div>
            <p class="tt-panel-sub">
                Accepted format: PDF (.pdf)
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    uploaded_file = st.file_uploader(
        "Choose a tender PDF file",
        type=["pdf"],
        accept_multiple_files=False,
    )

    if uploaded_file is None:
        return

    file_bytes = uploaded_file.getvalue()

    st.markdown(
        f"""
        <div class="tt-file-meta">
            <div class="tt-file-meta-item">
                <span>Uploaded File</span>
                <strong>{html.escape(uploaded_file.name)}</strong>
            </div>
            <div class="tt-file-meta-item">
                <span>File Size</span>
                <strong>{format_file_size(len(file_bytes))}</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### Business Profile")

    with st.form("business_profile_form"):

        business_name = st.text_input("Business Name")

        annual_turnover = st.number_input(
            "Annual Turnover (₹)",
            min_value=0,
            step=100000,
        )

        years_experience = st.number_input(
            "Years of Experience",
            min_value=0,
            step=1,
        )

        registration = st.text_input("Business Registration")

        certifications = st.text_input(
            "Certifications (separate with commas)"
        )

        submitted = st.form_submit_button(
            "Analyze Tender",
            type="primary",
            use_container_width=True,
        )

    if not submitted:
        return

    if not business_name.strip():
        st.error("Please enter your business name.")
        return

    business_profile = {
        "business_name": business_name.strip(),
        "annual_turnover": annual_turnover,
        "years_experience": years_experience,
        "registration": registration.strip(),
        "certifications": [
            item.strip()
            for item in certifications.split(",")
            if item.strip()
        ],
    }

    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=".pdf",
        ) as temp_file:
            temp_file.write(file_bytes)
            temp_path = temp_file.name

        with st.spinner("Extracting tender requirements using Gemini..."):
            tender_requirements = process_tender_pdf(temp_path)

        requirements = tender_requirements.get("requirements", [])

        if not requirements:
            st.warning(
                "No eligibility requirements were extracted. "
                "Please check the PDF."
            )
            return

        st.success(
            f"Successfully extracted {len(requirements)} requirements."
        )

        with st.expander("View Extracted Tender Requirements"):
            st.json(tender_requirements)

        with st.spinner("Running Tender Trap AI eligibility agent..."):
            report = run_agent(
                tender_requirements,
                business_profile,
            )

        st.session_state["analysis_result"] = report
        st.session_state["tender_requirements"] = tender_requirements
        st.session_state["business_profile"] = business_profile
        st.session_state["tenders_scanned"] += 1

        st.success("Tender analysis completed.")

        render_report(report)

    except (AgentError, ValueError, RuntimeError, OSError) as error:
        st.error(f"Analysis failed: {error}")

    except Exception as error:
        st.error(f"Unexpected error: {error}")

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


# --------------------------------------------------
# ELIGIBILITY CHECK
# --------------------------------------------------

def render_eligibility_check():
    """Display the actual eligibility analysis."""

    st.markdown(
        """
        <div class="tt-hero">
            <div class="tt-hero-badge">Module · Qualification</div>
            <h1>Eligibility Check</h1>
            <p>
                Evaluate your business qualifications against
                mandatory government tender requirements.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    report = st.session_state.get("analysis_result")

    if report:
        render_report(report)

    else:
        st.markdown(
            """
            <div class="tt-panel">
                <div class="tt-panel-title">Eligibility Workspace</div>
                <p class="tt-panel-sub">
                    Your eligibility report will appear here after analysis.
                </p>
                <div class="tt-empty-state">
                    <strong>No eligibility report available</strong>
                    <p>
                        Upload a tender PDF and complete the business profile
                        to generate your first report.
                    </p>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.button(
            "Start Tender Analysis",
            type="primary",
            on_click=navigate_to,
            args=("Tender Analysis",),
        )


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main():

    with st.sidebar:

        st.markdown(
            """
            <div class="tt-sidebar-brand">
                <div class="tt-sidebar-logo">🛡️</div>
                <div>
                    <div class="tt-sidebar-title">Tender Trap</div>
                    <div class="tt-sidebar-sub">
                        AI Tender Investigator
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()

        st.markdown(
            '<div class="tt-nav-label">WORKSPACE</div>',
            unsafe_allow_html=True,
        )

        page = st.radio(
            "Navigation",
            NAV_OPTIONS,
            key="nav_page",
            label_visibility="collapsed",
        )

        st.divider()

        st.markdown(
            """
            <div class="tt-sidebar-status">
                <div>
                    <span class="tt-status-dot"></span>
                    <strong>Application Active</strong>
                </div>
                <div style="margin-top: 7px;">
                    Tender Trap workspace is running.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if page == "Home":
        render_home()

    elif page == "Tender Analysis":
        render_tender_analysis()

    elif page == "Eligibility Check":
        render_eligibility_check()


if __name__ == "__main__":
    main()