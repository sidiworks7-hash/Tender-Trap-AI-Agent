"""Test for agent.py.

python test_agent.py --offline   (no API key or internet needed)
python test_agent.py             (real Gemini call)

The tool below is a TEMPORARY MOCK. It is used only by this test.
Member 3's real tools.py replaces it in the actual app.
"""

import json
import sys

from langchain.tools import tool

from agent import AgentError, AgentReport, apply_rules, run_agent

TENDER = {
    "tender_title": "Supply of office computers (sample)",
    "requirements": [
        {"id": "R1", "description": "Annual turnover at least Rs 50 lakh", "mandatory": True},
        {"id": "R2", "description": "Valid GST registration", "mandatory": True},
        {"id": "R3", "description": "At least 3 years of experience", "mandatory": True},
    ],
}

PROFILE = {"business_name": "Sample Traders", "turnover_lakh": 30, "gst_registered": True}


def get_mock_tools(tender_requirements, business_profile):
    """TEMPORARY MOCK of Member 3's get_tools(). Results are hard-coded."""

    @tool
    def check_eligibility() -> dict:
        """Compare the business profile with every tender requirement."""
        return {
            "checks": [
                {"id": "R1", "status": "FAIL", "reason": "Turnover is Rs 30 lakh."},
                {"id": "R2", "status": "PASS", "reason": "GST registered."},
                {"id": "R3", "status": "UNKNOWN", "reason": "Experience not given."},
            ]
        }

    return [check_eligibility]


def test_offline():
    """Check that the Python rules override a wrong AI verdict."""
    wrong_report = AgentReport(
        recommendation="GO", summary="All fine", met_requirements=[],
        failed_conditions=[], missing_information=[], rejection_risks=[], next_steps=[],
    )
    all_pass = {i: {"status": "PASS", "reason": ""} for i in ("R1", "R2", "R3")}

    assert apply_rules(wrong_report, TENDER, all_pass)["recommendation"] == "GO"
    assert apply_rules(wrong_report, TENDER, {})["recommendation"] == "NO-GO"
    print("Offline tests passed.")


def test_live():
    """Run the real agent with Gemini and the mock tool."""
    try:
        result = run_agent(TENDER, PROFILE, tool_factory=get_mock_tools)
    except AgentError as error:
        print("ERROR:", error)
        sys.exit(1)

    print(json.dumps(result, indent=2, ensure_ascii=False))
    assert result["recommendation"] == "NO-GO"
    assert len(result["failed_conditions"]) == 1
    assert len(result["missing_information"]) == 1
    print("\nLive test passed.")


if __name__ == "__main__":
    if "--offline" in sys.argv:
        test_offline()
    else:
        test_live()
