"""qwen3.5 benchmark against prod Tadly. Stdlib only. Key from env TADLY_API_KEY (never printed).

Measures, sequentially (one request at a time, warm endpoint):
  A. streaming latency: TTFT and output tokens/s
  B. single-shot tool-call success
  C. multi-step agent task success + tokens per task
Writes raw JSON to argv[1].
"""
import json, os, sys, time, urllib.request, statistics, datetime

BASE = "https://api.tadly.dev/v1"
KEY = os.environ["TADLY_API_KEY"]
MODEL = "qwen3.5"
OUT = sys.argv[1]
N_LAT = int(os.environ.get("N_LAT", 20))
N_TOOL_REPEAT = int(os.environ.get("N_TOOL_REPEAT", 5))
N_AGENT = int(os.environ.get("N_AGENT", 10))


def post(body, stream=False, timeout=180):
    req = urllib.request.Request(
        BASE + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"},
    )
    return urllib.request.urlopen(req, timeout=timeout)


# ---------- A. latency ----------
LAT_PROMPTS = [
    "Write a Python function that parses an ISO-8601 date string and returns the weekday name. Include a docstring and three pytest tests.",
    "Explain, in about 200 words, what a race condition is and give a short Go example that has one.",
    "Write a bash script that finds the 10 largest files under a directory given as the first argument.",
    "Refactor this JavaScript to use async/await: function load(u, cb){ fetch(u).then(r=>r.json()).then(d=>cb(null,d)).catch(e=>cb(e)) }",
]


def latency_run(prompt):
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "max_tokens": 400,
            "stream": True, "stream_options": {"include_usage": True}}
    t0 = time.perf_counter(); t_first = None; usage = None; served = None
    with post(body, stream=True) as r:
        for raw in r:
            line = raw.decode().strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            ev = json.loads(data)
            served = ev.get("model", served)
            if ev.get("usage"):
                usage = ev["usage"]
            for ch in ev.get("choices", []):
                d = ch.get("delta", {})
                if t_first is None and (d.get("content") or d.get("reasoning_content") or d.get("reasoning")):
                    t_first = time.perf_counter()
    t_end = time.perf_counter()
    ct = (usage or {}).get("completion_tokens")
    gen = (t_end - t_first) if t_first else None
    return {"ttft_s": (t_first - t0) if t_first else None, "total_s": t_end - t0,
            "completion_tokens": ct, "prompt_tokens": (usage or {}).get("prompt_tokens"),
            "tok_per_s": (ct / gen) if (ct and gen and gen > 0) else None, "served_model": served}


# ---------- B. single-shot tool calls ----------
TOOLS = [
    {"type": "function", "function": {"name": "get_weather", "description": "Current weather for a city",
     "parameters": {"type": "object", "properties": {"city": {"type": "string"}, "unit": {"type": "string", "enum": ["c", "f"]}}, "required": ["city"]}}},
    {"type": "function", "function": {"name": "read_file", "description": "Read a file from the repository",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "run_shell", "description": "Run a shell command and return stdout",
     "parameters": {"type": "object", "properties": {"command": {"type": "string"}, "timeout_s": {"type": "integer"}}, "required": ["command"]}}},
    {"type": "function", "function": {"name": "create_issue", "description": "Open an issue in the tracker",
     "parameters": {"type": "object", "properties": {"title": {"type": "string"}, "labels": {"type": "array", "items": {"type": "string"}}, "priority": {"type": "integer"}}, "required": ["title", "labels"]}}},
]
TOOL_CASES = [
    ("What's the weather in Pune right now, in celsius?", "get_weather", {"city": str}),
    ("Show me what's in src/main.go", "read_file", {"path": str}),
    ("List the files in the current directory, including hidden ones.", "run_shell", {"command": str}),
    ("File a bug titled 'Login button unresponsive on Safari' with labels bug and frontend, priority 2.", "create_issue", {"title": str, "labels": list}),
    ("Open package.json and tell me the version.", "read_file", {"path": str}),
    ("Run the test suite with `go test ./...`.", "run_shell", {"command": str}),
]


def tool_run(prompt, want, required):
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "tools": TOOLS,
            "tool_choice": "auto", "max_tokens": 512}
    t0 = time.perf_counter()
    with post(body) as r:
        resp = json.load(r)
    dt = time.perf_counter() - t0
    msg = resp["choices"][0]["message"]; calls = msg.get("tool_calls") or []
    ok = False; reason = "no tool call"
    if calls:
        fn = calls[0]["function"]
        if fn["name"] != want:
            reason = "wrong tool " + fn["name"]
        else:
            try:
                args = json.loads(fn["arguments"])
                bad = [k for k, t in required.items() if not isinstance(args.get(k), t)]
                ok = not bad; reason = "ok" if ok else "bad args " + ",".join(bad)
            except Exception:
                reason = "args not JSON"
    return {"want": want, "ok": ok, "reason": reason, "latency_s": dt, "usage": resp.get("usage"), "served_model": resp.get("model")}


# ---------- C. multi-step agent task ----------
FAKE_FS = {
    "src/calc.py": "def add(a, b):\n    return a - b\n",
    "tests/test_calc.py": "from src.calc import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
}
AGENT_TOOLS = [
    TOOLS[1],
    {"type": "function", "function": {"name": "write_file", "description": "Overwrite a file with new content",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {"name": "run_tests", "description": "Run the test suite; returns pass/fail output",
     "parameters": {"type": "object", "properties": {}}}},
]


def agent_run(max_steps=8):
    fs = dict(FAKE_FS)
    msgs = [{"role": "system", "content": "You are a coding agent. Use the tools to inspect and change files. When the tests pass, reply with a one-line summary and no tool call."},
            {"role": "user", "content": "The test in tests/test_calc.py fails. Find the bug in src/calc.py, fix it, and confirm the tests pass."}]
    tokens = 0; steps = 0; t0 = time.perf_counter(); tests_passed = False; tool_errors = 0
    for _ in range(max_steps):
        with post({"model": MODEL, "messages": msgs, "tools": AGENT_TOOLS, "max_tokens": 1024}) as r:
            resp = json.load(r)
        u = resp.get("usage") or {}; tokens += u.get("total_tokens", 0); steps += 1
        msg = resp["choices"][0]["message"]
        calls = msg.get("tool_calls") or []
        msgs.append({k: v for k, v in msg.items() if k in ("role", "content", "tool_calls")})
        if not calls:
            break
        for c in calls:
            name = c["function"]["name"]
            try:
                a = json.loads(c["function"]["arguments"] or "{}")
            except Exception:
                a = None; tool_errors += 1
            if a is None:
                out = "error: arguments were not valid JSON"
            elif name == "read_file":
                out = fs.get(a.get("path", ""), "error: no such file")
            elif name == "write_file":
                fs[a.get("path", "")] = a.get("content", ""); out = "written"
            elif name == "run_tests":
                src = fs.get("src/calc.py", "")
                tests_passed = "a + b" in src.replace("a+b", "a + b") and "a - b" not in src
                out = "1 passed" if tests_passed else "FAILED test_add: assert add(2, 3) == 5"
            else:
                out = "error: unknown tool"; tool_errors += 1
            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": out})
    return {"success": tests_passed, "steps": steps, "total_tokens": tokens, "tool_errors": tool_errors,
            "seconds": time.perf_counter() - t0}


def safe(fn, *a):
    try:
        return fn(*a)
    except Exception as e:  # record, don't hide
        return {"error": type(e).__name__ + ": " + str(e)[:200]}


def main():
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    lat = [safe(latency_run, LAT_PROMPTS[i % len(LAT_PROMPTS)]) for i in range(N_LAT)]
    print("latency done", flush=True)
    tool = [safe(tool_run, *c) for c in TOOL_CASES for _ in range(N_TOOL_REPEAT)]
    print("tools done", flush=True)
    agent = [safe(agent_run) for _ in range(N_AGENT)]
    print("agent done", flush=True)
    json.dump({"started_utc": started, "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
               "model": MODEL, "base": BASE, "latency": lat, "tool": tool, "agent": agent}, open(OUT, "w"), indent=1)

    def med(xs):
        xs = [x for x in xs if x is not None]
        return round(statistics.median(xs), 3) if xs else None
    def p90(xs):
        xs = sorted(x for x in xs if x is not None)
        return round(xs[int(0.9 * (len(xs) - 1))], 3) if xs else None
    lo = [r for r in lat if "error" not in r]
    to = [r for r in tool if "error" not in r]
    ag = [r for r in agent if "error" not in r]
    print(json.dumps({
        "latency_runs": len(lat), "latency_errors": len(lat) - len(lo),
        "ttft_median_s": med([r["ttft_s"] for r in lo]), "ttft_p90_s": p90([r["ttft_s"] for r in lo]),
        "tok_per_s_median": med([r["tok_per_s"] for r in lo]),
        "served_models": sorted({str(r.get("served_model")) for r in lo + to}),
        "tool_runs": len(tool), "tool_ok": sum(r["ok"] for r in to), "tool_errors": len(tool) - len(to),
        "tool_fail_reasons": sorted({r["reason"] for r in to if not r["ok"]}),
        "agent_runs": len(agent), "agent_ok": sum(r["success"] for r in ag), "agent_errors": len(agent) - len(ag),
        "agent_tokens_median": med([r["total_tokens"] for r in ag]),
        "agent_steps_median": med([r["steps"] for r in ag]),
        "agent_seconds_median": med([r["seconds"] for r in ag]),
    }, indent=1))


if __name__ == "__main__":
    main()
