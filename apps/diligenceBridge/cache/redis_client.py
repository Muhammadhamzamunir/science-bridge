import os
import redis

def get_redis_client():
    return redis.Redis(
        host=os.getenv('REDIS_HOST', 'localhost'),
        port=int(os.getenv('REDIS_PORT', 6379)),
        db=0,
        password=os.getenv('REDIS_PASSWORD', None)
    )

def set_job_status(redis_client, job_id, status, message=None):
    redis_client.set(f"job:{job_id}:status", status)
    if message is not None:
        redis_client.set(f"job:{job_id}:message", message)

def get_job_status(redis_client, job_id):
    status = redis_client.get(f"job:{job_id}:status")
    message = redis_client.get(f"job:{job_id}:message")
    return {
        "status": status.decode() if status else None,
        "message": message.decode() if message else None
    }
