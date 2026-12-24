import json
from langchain_core.tools import tool
from eligibility import analyze_eligibility


@tool
def check_tender_eligibility(tender_json: str, business_json: str) -> str:
    """Compare tender requirements with a business profile and return an eligibility report."""

    try:
        tender_data = json.loads(tender_json)
        business_profile = json.loads(business_json)

        result = analyze_eligibility(tender_data, business_profile)

        return json.dumps(result, indent=2)

    except json.JSONDecodeError:
        return json.dumps({
            "error": "Invalid JSON input."
        })

    except Exception as error:
        return json.dumps({
            "error": str(error)
        })


def get_tools(tender_requirements, business_profile):
    """Return the tools required by the Tender Trap AI agent."""

    return [check_tender_eligibility]