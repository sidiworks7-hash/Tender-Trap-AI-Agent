"""Eligibility analysis for the Tender Trap AI agent."""

from numbers import Number


def analyze_eligibility(tender_data, business_profile):
    """
    Compare structured tender requirements with business information.

    Returns the checks format expected by agent.py:
    {"checks": [{"id": ..., "status": ..., "reason": ...}]}
    """

    requirements = tender_data.get("requirements", [])
    checks = []

    for requirement in requirements:
        requirement_id = requirement.get("id")
        description = requirement.get("description", "Unnamed requirement")

        field = (
            requirement.get("business_field")
            or requirement.get("profile_field")
            or requirement.get("field")
        )

        operator = str(requirement.get("operator", "min")).lower()

        expected = requirement.get(
            "required_value",
            requirement.get("value", requirement.get("minimum"))
        )

        if not field or expected is None:
            checks.append({
                "id": requirement_id,
                "status": "UNKNOWN",
                "reason": (
                    f"Cannot automatically verify '{description}'. "
                    "A structured business field and required value are needed."
                )
            })
            continue

        actual = business_profile.get(field)

        if actual is None:
            checks.append({
                "id": requirement_id,
                "status": "UNKNOWN",
                "reason": f"Business profile does not contain '{field}'."
            })
            continue

        status = "UNKNOWN"
        reason = "The requirement could not be verified."

        try:
            if operator in ("min", ">=", "greater_than_or_equal"):
                if not isinstance(actual, Number) or not isinstance(expected, Number):
                    raise ValueError("Numeric values are required.")
                passed = actual >= expected
                reason = f"{field} is {actual}; minimum required is {expected}."

            elif operator in ("max", "<=", "less_than_or_equal"):
                if not isinstance(actual, Number) or not isinstance(expected, Number):
                    raise ValueError("Numeric values are required.")
                passed = actual <= expected
                reason = f"{field} is {actual}; maximum allowed is {expected}."

            elif operator in ("eq", "==", "equals"):
                passed = str(actual).strip().lower() == str(expected).strip().lower()
                reason = f"{field} is '{actual}'; required value is '{expected}'."

            elif operator in ("contains",):
                passed = str(expected).strip().lower() in str(actual).lower()
                reason = f"Checked whether {field} contains '{expected}'."

            elif operator in ("in",):
                if not isinstance(expected, list):
                    raise ValueError("Expected value must be a list.")
                passed = actual in expected
                reason = f"Checked whether {field} is one of the allowed values."

            else:
                raise ValueError(f"Unsupported operator: {operator}")

            status = "PASS" if passed else "FAIL"

        except (TypeError, ValueError) as error:
            reason = str(error)

        checks.append({
            "id": requirement_id,
            "status": status,
            "reason": reason
        })

    return {"checks": checks}