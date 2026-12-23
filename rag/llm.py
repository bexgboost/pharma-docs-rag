"""One OpenRouter client, plus a direct Anthropic call for the models in DIRECT. `call()` and `embed()` turn every failure, including the silent ones, into an exception."""
import json
import os
import time

import httpx2
import openai
from dotenv import load_dotenv

load_dotenv()
EMBED_MODEL = "openai/text-embedding-3-small"
RERANK_MODEL = "cohere/rerank-4-fast"
# Called on the Anthropic API with ANTHROPIC_API_KEY, not through OpenRouter: evals only (decisions.md, Models 1)
DIRECT = {"anthropic/claude-sonnet-5.6": "claude-sonnet-5-6"}
PRICES = {"claude-sonnet-5-6": (2, 10)}  # $ per million input and output tokens; the API does not send the cost
# With no key (tests, CI) the client still builds; any real call then fails with HTTP 401
client = openai.OpenAI(
    base_url="https://openrouter.ai/api/v1", api_key=os.environ.get("OPENROUTER_API_KEY") or "no-key", timeout=180, max_retries=2,
    # The default closes an idle connection after 5 s, so each chat question had to open a new one
    http_client=openai.DefaultHttpxClient(limits=httpx2.Limits(max_connections=1000, max_keepalive_connections=100, keepalive_expiry=300)),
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


def _to_anthropic(messages):
    """OpenAI-style messages → (system, messages) for the Anthropic API."""
    def block(b):
        if b["type"] == "text":
            return b
        head, data = b["image_url"]["url"].split(";base64,", 1)
        return {"type": "image", "source": {"type": "base64", "media_type": head.removeprefix("data:"), "data": data}}

    rest = [m if isinstance(m["content"], str) else {**m, "content": [block(b) for b in m["content"]]}
            for m in messages if m["role"] != "system"]
    return messages[0]["content"], rest


def _from_anthropic(stop, text, tokens_in, tokens_out, model):
    """An Anthropic reply in the shape of an OpenRouter one, so check() reads both. Any other stop reason counts as an error."""
    finish = {"end_turn": "stop", "max_tokens": "length", "refusal": "content_filter"}.get(stop, "error")
    price_in, price_out = PRICES[model]
    return {"choices": [{"finish_reason": finish, "message": {"content": text}}],
            "usage": {"total_tokens": tokens_in + tokens_out, "cost": (tokens_in * price_in + tokens_out * price_out) / 1e6}}


def _call_direct(model, messages, schema, effort, max_tokens):
    """No refusal fallback to another model: the evals must score the model they name."""
    import anthropic  # a dev dependency: the deployed app never gets here

    system, messages = _to_anthropic(messages)
    # an explicit URL: a shell can hold an empty ANTHROPIC_BASE_URL, which breaks the client
    direct = anthropic.Anthropic(base_url="https://api.anthropic.com", max_retries=5)
    try:
        with direct.messages.stream(model=model, max_tokens=max_tokens, system=system, messages=messages,
                                    output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}}) as stream:
            m = stream.get_final_message()
    except anthropic.APIStatusError as e:
        if "credit balance is too low" in str(e.message):
            raise BudgetExhausted(e.message) from e
        raise CallError(f"HTTP {e.status_code}: {e.message}") from e
    except (anthropic.APIError, ValueError) as e:  # ValueError: the reply does not match the schema
        raise CallError(f"{type(e).__name__}: {e}") from e
    text = "".join(b.text for b in m.content if b.type == "text")
    return _from_anthropic(m.stop_reason, text, m.usage.input_tokens, m.usage.output_tokens, model)


def call(model, messages, *, schema=None, effort=None, max_tokens=32000, on_text=None, **extra_body):
    """One streamed chat call. Returns (reply, meta, raw). Never sends temperature or seed: luna and haiku reject them.

    A failure inside the stream raises CallError like any other; the evals re-run failed items on resume.
    """
    if model in DIRECT:
        start = time.time()
        raw = _call_direct(DIRECT[model], messages, schema, effort, max_tokens)
        return check(raw, want_json=True), {"tokens": raw["usage"]["total_tokens"], "reasoning_tokens": None, "cost": raw["usage"]["cost"],
                                            "seconds": round(time.time() - start, 2)}, raw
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
