
import datetime
from typing import Optional
from apps.diligenceBridge.prompts.template import PROMPT_TEMPLATE
from apps.diligenceBridge.prompts.output_template import JSON_OUTPUT_TEMPLATE

from shared.db import get_mongo_collection
import json
from bson import ObjectId

def build_context(ip_id: str) -> Optional[str]:
    # Retrieve the IPTechnology document for the given ip_id (original logic)
    collection = get_mongo_collection("ip_technologies_v2")
    # Try ObjectId first if valid, then fall back to string _id
    doc = None
    if ObjectId.is_valid(ip_id):
        doc = collection.find_one({"_id": ObjectId(ip_id)})
        if not doc:
            doc = collection.find_one({"_id": ip_id})
    else:
        doc = collection.find_one({"_id": ip_id})
    if not doc:
        return None
    technology_data = json.dumps(doc, indent=2, default=str)
    today = datetime.datetime.now().strftime("%B %d, %Y")
    prompt_template = PROMPT_TEMPLATE.replace("{TODAY}", today)
    prompt = prompt_template.format(ASSET_CONTEXT=technology_data, JSON_OUTPUT=JSON_OUTPUT_TEMPLATE)
    return prompt
