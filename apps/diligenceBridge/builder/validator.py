# -----------------------------------------------------------------------------
# JSON SCHEMA for validation (Draft 2020-12-ish minimal checks)
#   Keep it lightweight: ensures types and required keys.
# -----------------------------------------------------------------------------
from typing import Any, Dict


OUTPUT_JSON_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": [
        "report", "executiveSummary", "unmetNeed", "moaAndScience", "indications",
        "market", "competitiveLandscape", "ipStatus", "evidenceAndStage",
        "commercialization", "cas", "risks", "conclusion", "sources"
    ],
    "properties": {
        "report": {
            "type": "object",
            "required": ["title", "institution", "dateGenerated"],
            "properties": {
                "title": {"type": "string"},
                "institution": {"type": "string"},
                "dateGenerated": {"type": "string"}
            }
        },
        "executiveSummary": {"type": "string"},
        "unmetNeed": {"type": "string"},
        "mechanismOfActionAndScientificDifferentiation": {"type": "string"},
        "indications": {"type": "string"},
        "market": {"type": "string"},
        "competitiveLandscape": {"type": "string"},
        "ipStatus": {"type": "string"},
        "evidenceAndStage": {"type": "string"},
        "commercialization": {"type": "string"},
        "cas": {"type": "string"},
        "risks": {"type": "string"},
        "conclusion": {"type": "string"},
        "sources": {"type": "string"}
    },
    "additionalProperties": False
}