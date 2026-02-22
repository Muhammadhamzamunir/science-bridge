
import os
import time
import logging
import json
from datetime import datetime
from celery import Celery
from apps.diligenceBridge.cache.redis_client import get_redis_client, set_job_status
from apps.diligenceBridge.builder.generate_report import async_generate_report
from apps.diligenceBridge.db_helpers import upsert_diligence_report

# Celery and Redis setup
celery_app = Celery('diligencebridge', broker=os.getenv('CELERY_BROKER_URL'), backend=os.getenv('CELERY_RESULT_BACKEND'))

@celery_app.task(bind=True, name="apps.diligenceBridge.worker.task_queue.run_diligence_report")
def run_diligence_report(self, context, ip_id, user_id):
    job_id = self.request.id
    redis_client = get_redis_client()
    logging.info(f"[Worker] Starting job {job_id} for ip_id={ip_id}, user_id={user_id}")
    set_job_status(redis_client, job_id, "AGENT_IN_PROGRESS", "Starting report generation")
    idempotency_key = f"job:idempotency:{ip_id}:{user_id}"
    try:
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        output = []
        async def consume_report():
            async for chunk in async_generate_report(context, ip_id, user_id):
                logging.info(f"[Worker] Streaming chunk for job {job_id}: {chunk.strip()}")
                output.append(chunk)
                # Try to parse the chunk and update job status with the section name
                try:
                    data = json.loads(chunk)
                    print(f"Parsed chunk data: {data}")
                    section = data.get("message")
                    if section:
                        set_job_status(redis_client, job_id, "AGENT_IN_PROGRESS", section)
                except Exception:
                    logging.warning(f"[Worker] Could not parse chunk as JSON for status update: {chunk}")
        loop.run_until_complete(consume_report())
        # Try to parse each chunk as JSON and aggregate
        json_results = []
        for chunk in output:
            try:
                json_results.append(json.loads(chunk))
            except Exception:
                logging.warning(f"[Worker] Could not parse chunk as JSON: {chunk}")

        # Find the final AGENT_DONE chunk
        final_report = None
        for item in reversed(json_results):
            if isinstance(item, dict) and item.get("status") == "AGENT_DONE":
                final_report = item
                break
        if final_report is None and json_results:
            final_report = json_results[-1]  # fallback to last chunk

        # Store only the final report object in Redis
        redis_client.set(f"job:{job_id}:result", json.dumps(final_report))
        # If parse_error or missing full_text, ensure raw_text is persisted for debugging
        try:
            if final_report and isinstance(final_report, dict):
                if final_report.get('parse_error') or not final_report.get('full_text'):
                    logging.warning(f"[Worker] Parse error detected for job {job_id}; raw_text will be persisted in Redis and Mongo.")
                    # raw_text should already be present in final_report from the agent
                    # ensure the Redis key contains raw_text and parse_error explicitly
                    redis_client.set(f"job:{job_id}:raw_text", json.dumps({
                        "raw_text": final_report.get('raw_text'),
                        "parse_error": bool(final_report.get('parse_error')),
                        "sources_markdown": final_report.get('sources_markdown')
                    }))
        except Exception as e:
            logging.error(f"[Worker] Failed to persist raw_text for job {job_id}: {e}")
        # Upsert into MongoDB via helper (one document per (IpId, userId))
        try:
            upsert_diligence_report(
                job_id=job_id,
                ip_id=ip_id,
                user_id=user_id,
                final_report=final_report,
                status="completed",
                message="Job completed successfully",
            )
            logging.info(f"[Worker] Upserted report for ip_id={ip_id}, user_id={user_id} into MongoDB.")
        except Exception as db_err:
            logging.error(f"[Worker] Failed to upsert report into MongoDB: {db_err}")
        set_job_status(redis_client, job_id, "completed", "Job completed successfully")
        # Set idempotency key to expire in 1 hour (3600 seconds)
        redis_client.expire(idempotency_key, 3600)
        logging.info(f"[Worker] Job {job_id} completed and final report stored in Redis. Idempotency key set to expire in 1 hour.")
    except Exception as e:
        set_job_status(redis_client, job_id, "error", str(e))
        # Set idempotency key to expire in 1 hour on error as well
        redis_client.delete(idempotency_key)
        logging.error(f"[Worker] Job {job_id} failed: {e}. Idempotency key removed.")
