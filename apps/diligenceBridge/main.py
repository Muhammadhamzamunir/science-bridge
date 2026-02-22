import time
from apps.diligenceBridge.worker.task_queue import run_diligence_report
from apps.diligenceBridge.cache.redis_client import get_redis_client, set_job_status, get_job_status
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
from shared.db import get_mongo_collection

from fastapi import FastAPI, Request, Depends, Query, HTTPException, Security
from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from datetime import datetime, timedelta
from typing import Any
import json
from apps.diligenceBridge.builder.build_context import build_context
import logging

app = FastAPI()

# Optional CORS (disabled by default)
import os as _os
_enable_cors = _os.getenv("ENABLE_CORS", "false").lower() == "true"
if _enable_cors:
    _cors_origins = _os.getenv("CORS_ORIGINS", "*")
    origins = [o.strip() for o in _cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

class RunRequest(BaseModel):
    IpId: str
    userId: str

@app.get("/health")
def health():
    return {"status": "ok"}

import hashlib

# API key security (enabled when DILIGENCE_API_KEY is set)
_configured_api_key = os.getenv("DILIGENCE_API_KEY")
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

async def require_api_key(api_key: str = Security(_api_key_header)):
    if not _configured_api_key:
        return api_key
    if api_key == _configured_api_key:
        return api_key
    raise HTTPException(status_code=401, detail="Invalid or missing API key")

# Rate limiting removed per request; API key auth remains

@app.post("/run")
async def run_endpoint(body: RunRequest, _auth: Any = Depends(require_api_key)):
    logging.info(f"[API] /run called with IpId={body.IpId}, userId={body.userId}")
    if not body.IpId or not body.userId:
        logging.warning("[API] Missing required fields: IpId and/or userId.")
        raise HTTPException(status_code=400, detail="Missing required fields: IpId and userId are required.")
    context = build_context(body.IpId)
    logging.info(f"[API] Context built for IpId={body.IpId}")
    redis_client = get_redis_client()
    # If context is an error dict, set job status to error and return immediately
    if isinstance(context, dict) and context.get("error"):
        job_id = None
        set_job_status(redis_client, job_id, "error", context["error"])
        return {"job_id": job_id, "status": "error", "message": context["error"]}
    # Generate deterministic job key based on IpId and userId
    idempotency_key = f"job:idempotency:{body.IpId}:{body.userId}"
    job_id = redis_client.get(idempotency_key)
    if job_id:
        job_id = job_id.decode()
        status_info = get_job_status(redis_client, job_id)
        logging.info(f"[API] Found existing job for IpId={body.IpId}, userId={body.userId}, job_id={job_id}, status={status_info['status']}")
        return {"job_id": job_id, "status": status_info["status"], "message": status_info["message"]}
    # No existing job, enqueue Celery job
    task = run_diligence_report.apply_async(args=[context, body.IpId, body.userId])
    logging.info(f"[API] Celery job enqueued with job_id={task.id}")
    # Set idempotency key in Redis (expire in 24h)
    redis_client.set(idempotency_key, task.id, ex=60*60*24)
    # Set initial status in Redis (if not already set by worker)
    set_job_status(redis_client, task.id, "queued", "Job queued")
    logging.info(f"[API] Initial job status set in Redis for job_id={task.id}")
    return {"job_id": task.id, "status": "queued", "message": "Job queued"}

# Streaming endpoint for job status/result
@app.get("/{job_id}/stream")
async def stream_job(job_id: str, _: Any = Depends(require_api_key)):
    logging.info(f"[API] /stream called for job_id={job_id}")
    redis_client = get_redis_client()
    import time
    def event_stream():
        last_status = None
        last_message = None
        while True:
            status_info = get_job_status(redis_client, job_id)
            status = status_info["status"]
            message = status_info["message"]
            logging.info(f"[API] Streaming job_id={job_id}, status={status}, message={message}")
            # Only yield if status or message changed
            if (status, message) != (last_status, last_message):
                if status == "completed":
                    result = redis_client.get(f"job:{job_id}:result")
                    logging.info(f"[API] Job completed for job_id={job_id}, sending result.")
                    # Ensure result is a valid JSON string
                    if result is not None:
                        try:
                            logging.info(f"[API] Raw result data: {result}")
                            # If already a stringified JSON, parse and re-dump for safety
                            result_obj = json.loads(result.decode())
                            result_str = json.dumps(result_obj)
                        except Exception:
                            # If not valid JSON, just send as string
                            result_str = json.dumps(result.decode())
                    else:
                        result_str = 'null'
                    yield f"data: {{\"status\": \"{status}\", \"message\": \"{message}\", \"result\": {result_str} }}\n\n"
                    break
                elif status == "error":
                    logging.error(f"[API] Job error for job_id={job_id}, message={message}")
                    yield f"data: {{\"status\": \"{status}\", \"message\": \"{message}\", \"result\": null}}\n\n"
                    break
                else:
                    yield f"data: {{\"status\": \"{status or 'queued'}\", \"message\": \"{message}\", \"result\": null}}\n\n"
                last_status, last_message = status, message
            # Use a very short sleep to avoid busy-waiting
            time.sleep(0.5)
    return StreamingResponse(event_stream(), media_type="text/event-stream")

class ReportsRequest(BaseModel):
    IpId: str
    userId: str

@app.post("/reports")
async def list_diligence_reports(body: ReportsRequest, _auth: Any = Depends(require_api_key)):
    collection = get_mongo_collection("diligence_reports")
    query = {"userId": body.userId, "IpId": body.IpId}
    reports = list(collection.find(query, {'_id': 0}))
    return {"reports": reports}

@app.post("/reports/latest")
async def get_latest_diligence_report(body: ReportsRequest, _auth: Any = Depends(require_api_key)):
    collection = get_mongo_collection("diligence_reports")
    query = {"userId": body.userId, "IpId": body.IpId}
    latest = collection.find(query, {'_id': 0}).sort("created_at", -1).limit(1)
    report = next(latest, None)
    return {"report": report}
