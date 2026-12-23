"""The Tender Trap AI agent (Member 1).

Other files should call only one function: run_agent().
"""

import json
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain_core.messages import ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

from prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE


class AgentError(Exception):
    """An error with a message that is safe to show to the user."""


class AgentReport(BaseModel):
    """The shape of the answer that the agent must return."""

    recommendation: str = Field(description="Either GO or NO-GO")
    summary: str = Field(description="Short, simple explanation of the decision")
    met_requirements: list[str] = Field(description="Requirements that passed")
    failed_conditions: list[str] = Field(description="Requirements that failed")
    missing_information: list[str] = Field(description="What is still unknown")
    rejection_risks: list[str] = Field(description="Possible reasons for rejection")
    next_steps: list[str] = Field(description="What the business should do now")


def create_model():
    """Create the Gemini model using settings from the .env file."""
    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY")
    model_name = os.getenv("GEMINI_MODEL")

    if not api_key:
        raise AgentError("GOOGLE_API_KEY is missing. Add it to your .env file.")
    if not model_name:
        raise AgentError("GEMINI_MODEL is missing. Add it to your .env file.")

    return ChatGoogleGenerativeAI(
        model=model_name, api_key=api_key, timeout=60, max_retries=2
    )


def build_agent(tools, model=None):
    """Create the LangChain agent with the given tools."""
    return create_agent(
        model=model or create_model(),
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        response_format=ToolStrategy(AgentReport),
    )


def validate_inputs(tender_requirements, business_profile):
    """Stop early if the input data has the wrong shape."""
    if not isinstance(tender_requirements, dict):
        raise AgentError("Tender requirements must be a dictionary.")
    if not isinstance(business_profile, dict) or not business_profile:
        raise AgentError("Business profile must be a non-empty dictionary.")

    requirements = tender_requirements.get("requirements")
    if not isinstance(requirements, list) or not requirements:
        raise AgentError("No tender requirements found. Check the PDF extraction.")

    seen_ids = set()
    for item in requirements:
        if not isinstance(item, dict) or not item.get("id") or not item.get("description"):
            raise AgentError("Each requirement needs an 'id' and a 'description'.")
        if item["id"] in seen_ids:
            raise AgentError(f"Duplicate requirement id: {item['id']}")
        seen_ids.add(item["id"])


def collect_checks(messages):
    """Read the PASS / FAIL / UNKNOWN results that the tools returned."""
    # If one id appears twice, the worse result wins.
    severity = {"PASS": 0, "UNKNOWN": 1, "FAIL": 2}
    checks = {}

    for message in messages:
        if not isinstance(message, ToolMessage):
            continue
        try:
            data = json.loads(message.content)
            results = data["checks"]
        except (ValueError, TypeError, KeyError):
            continue  # not an eligibility result

        for check in results:
            status = str(check.get("status", "")).upper()
            if status not in severity:
                status = "UNKNOWN"
            check_id = check.get("id")
            old = checks.get(check_id)
            if old is None or severity[status] > severity[old["status"]]:
                checks[check_id] = {"status": status, "reason": check.get("reason", "")}

    return checks


def apply_rules(report, tender_requirements, checks):
    """Decide GO / NO-GO in Python, so the AI cannot get the verdict wrong."""
    passed, failed, missing = [], [], []
    blocked = False

    for item in tender_requirements["requirements"]:
        mandatory = item.get("mandatory", True)
        check = checks.get(item["id"], {"status": "UNKNOWN", "reason": "Not checked."})

        line = f"{item['id']}: {item['description']}"
        if not mandatory:
            line += " (optional)"
        if check["reason"]:
            line += f" - {check['reason']}"

        if check["status"] == "PASS":
            passed.append(line)
        elif check["status"] == "FAIL":
            failed.append(line)
        else:
            missing.append(line)

        if mandatory and check["status"] != "PASS":
            blocked = True

    verdict = "NO-GO" if blocked else "GO"
    result = report.model_dump()

    if result["recommendation"].strip().upper() != verdict:
        result["summary"] = (
            f"The preliminary result is {verdict}, based on the eligibility checks. "
            "See the failed and missing items below."
        )

    result["recommendation"] = verdict
    result["met_requirements"] = passed
    result["failed_conditions"] = failed
    result["missing_information"] = missing
    result["disclaimer"] = (
        "This is a preliminary check. Read the official tender document before bidding."
    )
    return result


def load_member3_tools(tender_requirements, business_profile):
    """Get the real tools from Member 3's tools.py."""
    try:
        from tools import get_tools
    except ImportError as error:
        raise AgentError(f"Could not load get_tools from tools.py: {error}") from error
    return get_tools(tender_requirements, business_profile)


def run_agent(tender_requirements, business_profile, tool_factory=None, model=None):
    """Analyse one tender for one business and return a dictionary.

    tool_factory and model are only needed for testing.
    """
    validate_inputs(tender_requirements, business_profile)
    factory = tool_factory or load_member3_tools
    tools = factory(tender_requirements, business_profile)
    agent = build_agent(tools, model)

    question = USER_PROMPT_TEMPLATE.format(
        tender_requirements=json.dumps(tender_requirements, indent=2, ensure_ascii=False),
        business_profile=json.dumps(business_profile, indent=2, ensure_ascii=False),
    )

    try:
        response = agent.invoke(
            {"messages": [{"role": "user", "content": question}]},
            config={"recursion_limit": 10},  # stops endless tool loops
        )
    except Exception as error:
        raise AgentError(f"The AI agent failed: {error}") from error

    report = response.get("structured_response")
    if report is None:
        raise AgentError("The AI did not return a report. Please try again.")

    checks = collect_checks(response["messages"])
    return apply_rules(report, tender_requirements, checks)
