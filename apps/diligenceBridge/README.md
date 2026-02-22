# DiligenceBridge

Backend service that generates and streams due-diligence reports with LLMs. It uses FastAPI for the API, Celery + Redis for background jobs, MongoDB for persistence, and OpenAI streaming for report generation.

## Features
- Async job submission with idempotency per `(IpId, userId)`
- Real-time Server-Sent Events (SSE) streaming of job status and final result
- LLM streaming with robust parsing of JSONL output into structured JSON
- Progress updates during long generations (e.g., RESEARCH, ANALYZE_MARKET_DATA)
- Error handling for incomplete LLM responses and worker failures
- Mongo-backed report listing and latest-report retrieval

## Architecture
- API: `FastAPI` (`apps/diligenceBridge/main.py`)
- Worker: `Celery` task (`apps/diligenceBridge/worker/task_queue.py`)
- Queue/Cache: `Redis` (job status/result, idempotency keys)
- DB: `MongoDB` via `shared/db.py`
- LLM: `openai` async streaming in `builder/generate_report.py`

## Prerequisites
- Python 3.11+
- Redis server
- MongoDB server
- OpenAI API key

Optional (future/tooling):
- Web search provider API key if adding tool-calling (e.g., Tavily)

## Environment Variables
Set these in your shell or a `.env` file.

- `OPENAI_API_KEY` (or `OPEN_AI_API`): OpenAI API key
- `CELERY_BROKER_URL`: Redis broker URL, e.g. `redis://localhost:6379/0`
- `CELERY_RESULT_BACKEND`: Redis backend URL, e.g. `redis://localhost:6379/0`
- `REDIS_URL` (if used by `get_redis_client`, default usually `redis://localhost:6379/0`)
- `MONGODB_URI`: Mongo connection string, e.g. `mongodb://localhost:27017`
- `MONGODB_DB`: Database name (if required by `shared/db.py`)

## Install
```bash
# from repo root
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run Services
1) Start Redis
```bash
redis-server
```

2) Start Celery worker (new terminal)
```bash
# from repo root, with venv activated
celery -A apps.diligenceBridge.worker.task_queue.celery_app worker --loglevel=info
```

## API

### Submit a job (idempotent)
POST `/run`

Body:
```json
{ "IpId": "<ip-id>", "userId": "<user-id>" }
```

Example:
```bash
curl -s -X POST http://localhost:8000/run \
  -H 'Content-Type: application/json' \
  -d '{"IpId":"64f1a123abc4567890def012","userId":"user-123"}' | jq
```

Response:
```json
{ "job_id": "<celery-task-id>", "status": "queued|AGENT_IN_PROGRESS|completed|error", "message": "..." }
```

- If a job for the same `(IpId, userId)` is already running or completed, you’ll get the existing job and status (idempotency).

### Stream job status/result (SSE)
GET `/:job_id/stream`

Example:
```bash
curl -N http://localhost:8000/<job_id>/stream
```

Events look like:
```json
{ "status": "AGENT_IN_PROGRESS", "message": "RESEARCH", "result": null }
{ "status": "completed", "message": "Job completed successfully", "result": { ... } }
{ "status": "error", "message": "Error details", "result": null }
```

Notes:
- Final `result` is a JSON object with the last agent output (status `AGENT_DONE`), including `full_text` as a list of section objects.
- The stream will emit a clear error and close if the LLM response is incomplete (e.g., `max_output_tokens`).

### List reports
POST `/reports`

Body:
```json
{ "IpId": "<ip-id>", "userId": "<user-id>" }
```
Response:
```json
{ "reports": [ { /* report doc */ }, ... ] }
```

### Latest report
POST `/reports/latest`

Body:
```json
{ "IpId": "<ip-id>", "userId": "<user-id>" }
```
Response:
```json
{ "report": { /* most recent doc or null */ } }
```

## Job Lifecycle & Redis Keys
- Idempotency key: `job:idempotency:{IpId}:{userId}` -> `<job_id>` (expires ~24h)
- Status: `job:{job_id}:status` -> `{ status, message }`
- Result: `job:{job_id}:result` -> final report object (JSON)

Typical flow:
1) `/run` enqueues Celery task and sets `queued` status
2) Worker streams LLM output, updates status as progress messages
3) Worker stores only the final `AGENT_DONE` object as `job:{job_id}:result`
4) Stream endpoint yields status deltas and final result

### Override idempotency (force re-run)
Simplest (dev) option: flush the Redis cache so a new job will be created on the next `/run`.

```bash
# WARNING: Clears ALL keys in the Redis instance (dev only)
redis-cli flushall

# If using a non-default Redis URL
redis-cli redis-cli flushall

```
.

## Output Schema (final result)
```json
{
  "status": "AGENT_DONE",
  "message": "Report complete",
  "full_text": [ { "report": { ... }, "executiveSummary": "...", /* sections */ } ],
  "usage": { "input_tokens": 0, "output_tokens": 0, "total_tokens": 0 }
}
```

- `full_text` is built by parsing the model’s JSON/JSONL response. The parser strips code block fences and can handle single large JSON objects or JSONL sections.

## Recovering a job after refresh
- Call `/run` again with the same `IpId` and `userId`. The API will return the existing `job_id` and status so you can resume streaming.

## Troubleshooting
- Imports/path issues:
  - If Python can't resolve imports (e.g., ModuleNotFoundError) when running commands, run them from the repo root and set your `PYTHONPATH`:
  ```bash
  export PYTHONPATH=$(pwd)
  ```
- Incomplete LLM response (`response.incomplete`, reason `max_output_tokens`):
  - The stream yields an error and closes. Reduce output size (prompt/sections) or increase `max_output_tokens` if available.
- `full_text` is empty:
  - Check logs for parse warnings. The parser handles code fences and multi-line JSON; ensure the model adhered to the JSON format instruction.
- Celery worker not starting:
  - Verify `CELERY_BROKER_URL`/`CELERY_RESULT_BACKEND` and Redis are reachable.
- Mongo not returning data:
  - Ensure `MONGODB_URI` and DB/collection names are correct and that your `IpId` exists.

## Notes on Tool Calling
- Tool calling (e.g., web search) is not enabled by default. To add it, register tools via the `tools` param in the OpenAI call and implement the execution + `submit_tool_outputs` flow in `generate_report.py`.

## Useful Commands
```bash
# Activate venv
source .venv/bin/activate

# Run API
devport=8000
uvicorn apps.diligenceBridge.main:app --host 0.0.0.0 --port $devport --reload

# Run Celery worker
celery -A apps.diligenceBridge.worker.task_queue.celery_app worker --loglevel=debug

# Test submit
curl -s -X POST http://localhost:$devport/run -H 'Content-Type: application/json' -d '{"IpId":"<ip-id>","userId":"<user-id>"}' | jq

# Test stream (replace <job_id>)
curl -N http://localhost:$devport/<job_id>/stream
```

## Repository Layout (service subset)
```
apps/
  diligenceBridge/
    main.py                # FastAPI endpoints
    worker/task_queue.py   # Celery job + Redis writes
    builder/generate_report.py  # OpenAI streaming + parsing
    ...
```

