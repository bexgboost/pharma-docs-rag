"""One OpenRouter client. `call()` and `embed()` turn every failure, including the silent ones, into an exception."""
import json
import os
import time

import openai
from dotenv import load_dotenv

load_dotenv()
EMBED_MODEL = "openai/text-embedding-3-small"
RERANK_MODEL = "cohere/rerank-4-fast"
# With no key (tests, CI) the client still builds; any real call then fails with HTTP 401
client = openai.OpenAI(
    base_url="https://openrouter.ai/api/v1", api_key=os.environ.get("OPENROUTER_API_KEY") or "no-key", timeout=180, max_retries=2
)


class CallError(Exception):
    """A failed call. The evals record it as `error`, never as a pass or a fail."""


class BudgetExhausted(Exception):
    """The key's spending limit is used up (HTTP 403). Do not retry."""


def check(raw: dict, want_json: bool):
    """Return the reply (a dict for JSON calls), or raise CallError for each failure a 200 can hide."""
    if raw.get("error"):
        raise CallError(f"error in 200 reply: {raw['error']}")
    if not raw.get("choices"):
        raise CallError("reply has no choices")
    choice = raw["choices"][0]
    message = choice.get("message") or {}
    if choice.get("finish_reason") == "length":
        raise CallError("finish_reason length: the token budget ran out")
    if choice.get("finish_reason") in (None, "error"):
        raise CallError(f"stream ended without a normal finish: {choice.get('finish_reason')}")
    if choice.get("finish_reason") == "content_filter" or message.get("refusal"):
        raise CallError(f"content filter: {message.get('refusal')}")
    text = message.get("content") or ""
    if not text.strip():
        raise CallError("empty content")
    if not want_json:
        return text
    try:
        reply = json.loads(text)
    except json.JSONDecodeError:
        raise CallError(f"reply is not JSON: {text[:200]}") from None
    if not isinstance(reply, dict):  # a model can wrap the object in a list, which the schema does not allow
        raise CallError(f"reply is not a JSON object: {text[:200]}")
    return reply


def _status_error(e: openai.APIStatusError):
    body = e.body if isinstance(e.body, dict) else {}
    if e.status_code == 403 and "limit" in str(body.get("message", "")).lower():
        raise BudgetExhausted(body.get("message")) from e
    raise CallError(f"HTTP {e.status_code}: {body}") from e


def _in_flight(e: openai.APIStatusError) -> bool:
    """A 402 from OpenRouter's in-flight budget is temporary; any other 402 is not."""
    body = e.body if isinstance(e.body, dict) else {}
    return e.status_code == 402 and (body.get("metadata") or {}).get("limit_source") == "openrouter_in_flight_budget"


def _collect(stream, on_text=None) -> dict:
    """Join a streamed reply into the shape of a whole one, so check() reads both. `on_text` gets the text so far."""
    text, notes, finish, refusal, usage, error = "", [], None, None, {}, None
    for chunk in stream:
        d = chunk.model_dump()
        error = d.get("error") or error  # a failure inside the stream arrives as an HTTP 200 chunk with `error`
        usage = d.get("usage") or usage  # OpenRouter sends usage and cost in the last chunk
        for c in d.get("choices") or []:
            delta = c.get("delta") or {}
            if delta.get("content"):
                text += delta["content"]
                if on_text:
                    on_text(text)
            refusal = delta.get("refusal") or refusal
            notes += delta.get("annotations") or []
            finish = c.get("finish_reason") or finish
    return {"error": error, "usage": usage,
            "choices": [{"finish_reason": finish, "message": {"content": text, "refusal": refusal, "annotations": notes}}]}


def call(model, messages, *, schema=None, effort=None, max_tokens=32000, on_text=None, **extra_body):
    """One streamed chat call. Returns (reply, meta, raw). Never sends temperature or seed: luna and haiku reject them.

    A failure inside the stream raises CallError like any other; the evals re-run failed items on resume.
    """
    body = {"model": model, "messages": messages, "max_tokens": max_tokens}
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": schema}}
        extra_body["provider"] = {"require_parameters": True}  # else haiku can land on an endpoint without structured outputs
    if effort:
        extra_body["reasoning"] = {"effort": effort}
    for n in range(5):
        start = time.time()
        try:
            raw = _collect(client.chat.completions.create(**body, stream=True, extra_body=extra_body), on_text)
        except openai.APIStatusError as e:
            if _in_flight(e) or e.status_code == 429:
                time.sleep(float(e.response.headers.get("retry-after", 5 * 2**n)))
                continue
            _status_error(e)
        except openai.APIError as e:  # also a broken connection or an `error` chunk mid-stream; the body names the provider
            if isinstance(e.body, dict) and e.body.get("code") == 429:  # the provider's rate limit, sent inside the stream
                time.sleep(5 * 2**n)
                continue
            raise CallError(f"{type(e).__name__}: {e} {e.body or ''}".strip()) from e
        reply = check(raw, want_json=schema is not None)
        usage = raw.get("usage") or {}
        meta = {
            "tokens": usage.get("total_tokens"),
            "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "cost": usage.get("cost"),  # missing, not 0, when OpenRouter leaves it out
            "seconds": round(time.time() - start, 2),
        }
        return reply, meta, raw
    raise CallError("rate limit or in-flight budget: still busy after 5 tries")


def embed(texts: list[str]) -> list[list[float]]:
    try:
        resp = client.embeddings.create(model=EMBED_MODEL, input=texts, encoding_format="float")
    except openai.APIStatusError as e:
        _status_error(e)
    except openai.APIError as e:
        raise CallError(f"{type(e).__name__}: {e}") from e
    return [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]


def rerank(question: str, texts: list[str]) -> tuple[list[float], float | None]:
    """One relevance score per text, in the order of `texts`, and the cost. The scores are not calibrated: use them only to sort."""
    try:
        raw = client.post("/rerank", body={"model": RERANK_MODEL, "query": question, "documents": texts, "top_n": len(texts)}, cast_to=object)
    except openai.APIStatusError as e:
        _status_error(e)
    except openai.APIError as e:
        raise CallError(f"{type(e).__name__}: {e}") from e
    if raw.get("error"):
        raise CallError(f"error in 200 reply: {raw['error']}")
    scores = {r["index"]: r["relevance_score"] for r in raw.get("results") or []}
    if len(scores) != len(texts):
        raise CallError(f"the re-ranker scored {len(scores)} of {len(texts)} texts")
    return [scores[i] for i in range(len(texts))], (raw.get("usage") or {}).get("cost")
