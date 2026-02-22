import logging, os, json, re, asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from openai import AsyncOpenAI
from dotenv import load_dotenv
from apps.diligenceBridge.builder.build_context import build_context
from apps.diligenceBridge.builder.validator import OUTPUT_JSON_SCHEMA

load_dotenv()
# Prefer a dedicated key for the diligence service, with fallbacks for compatibility
client = AsyncOpenAI(
    api_key=(
        os.getenv("DILIGENCE_OPENAI_API_KEY")
    )
)

logging.basicConfig(level=logging.INFO)

SYSTEM_PROMPT = """
You are a rigorous life-sciences diligence analyst. Follow instructions exactly. Do not invent data.
For each required section, output a single-line JSON object with the section name as the only key, and the section data as a single string value (not an object).
The string should be a paragraph (or multiple paragraphs) in professional prose. Use \\n for newlines.
Every factual claim must have a numbered citation [1], [2], … and include a bibliography at the end.
If a fact cannot be supported by a high-quality source, write "Insufficient evidence".
Example:
{"executive_summary": "This technology...\\nSecond paragraph..."}
{"unmet_need_and_market_overview": "..."}
""".strip()

def jsonable(x):
    if hasattr(x, "model_dump"):
        return x.model_dump()
    if isinstance(x, dict):
        return {k: jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(i) for i in x]
    return x

def extract_text_from_response(final: dict) -> str:
    out = []
    for item in final.get("output", []):
        if item.get("type") == "message":
            for c in item.get("content", []):
                if c.get("type") in ("output_text", "text"):
                    out.append(c.get("text", ""))
    return "\n".join(out).strip()



async def async_generate_report(context: dict, ip_id: str, user_id: str):
    logging.info("[Agent] start ip_id=%s user_id=%s", ip_id, user_id)
    yield json.dumps({"status":"AGENT_IN_PROGRESS","message":"Starting report generation"})
    prompt = build_context(ip_id)
    if not prompt:
        yield json.dumps({"status":"AGENT_ERROR","message":f"No IPTechnology found for id: {ip_id}"})
        return

    required_fields = OUTPUT_JSON_SCHEMA["required"]
    yielded, buffer = set(), ""

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt.strip()},
        {"role": "user", "content": (
            "After you finish (at most 10 searches), you MUST stop calling tools and output the JSONL sections in this same response.\n"
            "If generating the complete report would require more than 25,000 output tokens, STOP and return the incomplete report: emit the JSONL objects you have generated so far (one JSON object per line), followed by a final JSON object with {\"status\": \"INCOMPLETE\", \"message\": \"Output token limit reached\"}.\n"
            "After the JSONL block, you may output the Sources fenced Markdown block if space permits."
        )},
    ]

    rotating_messages = [
        "RESEARCH",
        "ANALYZE_MARKET_DATA",
        "EVALUATE_INTELLECTUAL_PROPERTY",
        "COMPILE_EVIDENCE_AND_DEVELOPMENT_STAGE",
        "FORMULATE_COMMERCIALIZATION_STRATEGY",
        "FINALIZE_REPORT",
    ]

    try:
        async with client.responses.stream(
            model="gpt-5",
            input=messages,
            tools=[{"type": "web_search"}],  # hosted tool; model decides when to call it
            tool_choice="auto",
            max_output_tokens=30000,   # increase ceiling so model can produce larger outputs; we still treat >20k as partial
            reasoning={"effort":"medium"},
        ) as stream:
            logging.info("[Agent] Streaming response started")

            # Heartbeat: rotate messages every 15 seconds regardless of stream events
            queue: asyncio.Queue[str] = asyncio.Queue()
            done = asyncio.Event()
            flags = {"incomplete": False}

            async def heartbeat_task():
                i = 0
                while not done.is_set():
                    msg = rotating_messages[i % len(rotating_messages)]
                    heartbeat = json.dumps({
                        "status": "AGENT_IN_PROGRESS",
                        "message": msg,
                        "ts": datetime.now(timezone.utc).isoformat()
                    })
                    await queue.put(heartbeat)
                    i += 1
                    try:
                        await asyncio.wait_for(done.wait(), timeout=15)
                    except asyncio.TimeoutError:
                        # timeout means continue and send next heartbeat
                        pass

            async def stream_consumer():
                async for event in stream:
                    if getattr(event, 'type', None) == 'response.incomplete':
                        reason = getattr(event, 'incomplete_details', None)
                        if reason and hasattr(reason, 'reason'):
                            reason_str = reason.reason
                        else:
                            reason_str = 'max_output_tokens or unknown'
                        logging.error(f"[Agent] Incomplete response detected: {reason_str}")
                        await queue.put(json.dumps({
                            "status": "AGENT_ERROR",
                            "message": f"The LLM response was incomplete (reason: {reason_str}). The report may be truncated. Please try again with fewer sections or a shorter prompt."
                        }))
                        flags["incomplete"] = True
                        break
                    if event.type == 'response.completed':
                        break
                done.set()

            hb = asyncio.create_task(heartbeat_task())
            consumer = asyncio.create_task(stream_consumer())

            # Drain queue until stream finishes
            while not consumer.done() or not queue.empty():
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=1)
                    yield item
                except asyncio.TimeoutError:
                    if consumer.done() and queue.empty():
                        break

            # Ensure heartbeat stops
            done.set()
            hb.cancel()
            try:
                await hb
            except asyncio.CancelledError:
                pass

            # If incomplete, we've already emitted an error and should stop
            if flags["incomplete"]:
                return

            # Get final response and emit AGENT_DONE
            final = await stream.get_final_response()
            final_dict = jsonable(final)               # fully JSON-able

            # Robust text extraction
            full_text = (final_dict.get("output") or "")

            # Include usage to confirm the model actually produced output tokens
            usage = final_dict.get("usage") or {}
            # Parse the full_text (JSONL or single JSON) into a list of dicts
            raw_text = extract_text_from_response(final_dict)
            # Remove code block markers and join lines
            lines = [line.strip() for line in raw_text.splitlines() if line.strip() and not line.strip().startswith('```')]
            joined = '\n'.join(lines)
            json_lines = []
            try:
                # Try parsing the whole thing as a single JSON object
                obj = json.loads(joined)
                if isinstance(obj, dict):
                    json_lines.append(obj)
                elif isinstance(obj, list):
                    json_lines.extend(obj)
            except Exception:
                # Fallback: try to parse buffered multi-line objects as before
                buffer = []
                inside_json = False
                for line in lines:
                    if line.startswith('{'):
                        inside_json = True
                        buffer = [line]
                    elif inside_json:
                        buffer.append(line)
                        if line.endswith('}'):  # crude but works for flat objects
                            try:
                                json_obj = json.loads('\n'.join(buffer))
                                json_lines.append(json_obj)
                            except Exception:
                                logging.warning(f"[Agent] Could not parse buffered JSON: {' '.join(buffer)}")
                            inside_json = False
                            buffer = []
                    else:
                        # Try to parse single-line JSON
                        try:
                            json_lines.append(json.loads(line))
                        except Exception:
                            logging.warning(f"[Agent] Could not parse line as JSON: {line}")
            # If the model produced >20k output tokens, mark the report as partial/incomplete
            try:
                output_tokens = int(usage.get('output_tokens', 0) or 0)
            except Exception:
                output_tokens = 0

            partial = output_tokens > 20000
            if partial:
                logging.warning("[Agent] Output tokens (%s) exceeded 20000; returning incomplete report", output_tokens)

            yield json.dumps({
                "status": "AGENT_DONE",
                "message": "Report complete" + (" (partial - output token limit exceeded)" if partial else ""),
                "full_text": json_lines,
                "usage": usage,
                "partial": partial,
            })

    except Exception as e:
        logging.exception("[Agent] streaming error")
        yield json.dumps({"status":"AGENT_ERROR","message":str(e)})


