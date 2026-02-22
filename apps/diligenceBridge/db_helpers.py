from typing import Any, Dict, Optional
from datetime import datetime
from shared.db.mongo import get_mongo_collection


def upsert_diligence_report(
    *,
    job_id: str,
    ip_id: str,
    user_id: str,
    final_report: Dict[str, Any],
    status: str = "completed",
    message: str = "Job completed successfully",
) -> None:
    """
    Upsert the final diligence report for a given (IpId, userId) pair.

    Persists into the `diligence_reports` collection using a single document per
    (IpId, userId). On first insert, sets `created_at`; on subsequent runs, updates
    the existing document and refreshes `updated_at`.

    Parameters:
        job_id: Celery job identifier associated with this run.
        ip_id: The IP identifier (stored as `IpId`).
        user_id: The user identifier.
        final_report: The final report payload (typically the AGENT_DONE object).
        status: Persisted job status (default: "completed").
        message: Human-readable status message.
    """
    collection = get_mongo_collection("diligence_reports")
    now = datetime.utcnow()

    update_doc: Dict[str, Any] = {
        "job_id": job_id,
        "IpId": ip_id,
        "userId": user_id,
        "status": status,
        "message": message,
        "result": final_report,
        "updated_at": now,
    }

    collection.update_one(
        {"IpId": ip_id, "userId": user_id},
        {"$set": update_doc, "$setOnInsert": {"created_at": now}},
        upsert=True,
    )
