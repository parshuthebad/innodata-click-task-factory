"""Thin Anthropic wrapper. Every call is logged to logs/llm_calls.jsonl (model/tool declaration)."""
import json, os, re, time
from . import config

_backend = None   # tests can inject a fake backend: callable(system, user) -> str


def set_backend(fn):
    global _backend
    _backend = fn


def _log(entry):
    config.LOGS_DIR.mkdir(exist_ok=True)
    with open(config.LOGS_DIR / "llm_calls.jsonl", "a") as f:
        f.write(json.dumps(entry) + "\n")


def ask(system: str, user: str, max_tokens: int = 16000) -> str:
    if _backend:
        return _backend(system, user)
    import anthropic
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY (kept in env vars, never committed).")
    client = anthropic.Anthropic()
    t0 = time.time()
    with client.messages.stream(model=config.MODEL, max_tokens=max_tokens, system=system,
                                messages=[{"role": "user", "content": user}]) as s:
        msg = s.get_final_message()
    text = "".join(b.text for b in msg.content if b.type == "text")
    _log({"model": config.MODEL, "seconds": round(time.time() - t0, 1),
          "input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens})
    return text


def ask_json(system: str, user: str, max_tokens: int = 16000):
    text = ask(system + "\nReply with ONE JSON object only. No prose, no markdown fences.", user, max_tokens)
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])
