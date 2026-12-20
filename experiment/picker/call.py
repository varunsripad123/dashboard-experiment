"""One model call per request, with the answer forced into the pick format, and the time of each call recorded.

  python3 picker/call.py NAME RUNS [--model haiku] [--notes FILE] [--workers 6]

Writes picker/runs/NAME/run-N/answers.jsonl (the picks) and picker/runs/NAME/calls.jsonl (time, tokens and cost per call).
Calls already in calls.jsonl are not made again, so a stopped run can be continued.

Uses the Claude command-line tool in print mode: no tools, no project files, a system prompt made of
pack/INSTRUCTIONS.md and pack/CATALOG.md (plus the notes file, if given), and a JSON schema whose lists are the catalog's.
"""
import argparse, concurrent.futures, json, os, subprocess, sys, tempfile, threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pick as P, score as S


def system_prompt(notes):
    text = open(os.path.join(HERE, "pack", "INSTRUCTIONS.md")).read()
    text = text.split("## How to hand it in")[0]          # the batch runs wrote a file; here there is one request per call
    text = text.replace("Read `CATALOG.md` (in this folder) first. Then answer every request in the questions file you were given.",
                        "The catalog is below. You are given one request. Answer it through the structured output, and write nothing else. "
                        "The `id` is added for you.")
    text += "\n" + open(os.path.join(HERE, "pack", "CATALOG.md")).read()
    if notes:
        text += "\n## Notes added to the catalog\n\n" + open(notes).read()
    return text


def schema(cat):
    filterable = [f for f, v in cat["fields"].items() if v["values"]]
    values = sorted({x for v in cat["fields"].values() if v["values"] for x in v["values"]})
    return {
        "type": "object", "additionalProperties": False, "required": ["status"],
        "properties": {
            "status": {"type": "string", "enum": ["ok", "cannot_answer", "unclear"]},
            "measures": {"type": "array", "items": {"type": "string", "enum": list(cat["measures"])}},
            "group_by": {"type": "array", "items": {"type": "string", "enum": list(cat["fields"])}},
            "filters": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["field", "op", "values"],
                "properties": {"field": {"type": "string", "enum": filterable}, "op": {"type": "string", "enum": ["is", "is_not"]},
                               "values": {"type": "array", "items": {"type": "string", "enum": values}}}}},
            "period": {"type": "object", "additionalProperties": False, "required": ["kind"], "properties": {
                "kind": {"type": "string", "enum": ["all", "calendar_years", "fiscal_years", "months", "last_n"]},
                "from": {"anyOf": [{"type": "integer"}, {"type": "string"}]}, "to": {"anyOf": [{"type": "integer"}, {"type": "string"}]},
                "unit": {"type": "string", "enum": ["days", "months", "years"]}, "n": {"type": "integer"}}},
            "top": {"anyOf": [{"type": "null"}, {"type": "object", "additionalProperties": False, "required": ["n", "order"], "properties": {
                "n": {"type": "integer"}, "order": {"type": "string", "enum": ["highest", "lowest"]}}}]},
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("runs", type=int)
    ap.add_argument("--model", default="haiku"); ap.add_argument("--notes"); ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--only", help="comma-separated request ids, for a trial")
    a = ap.parse_args()
    cat = P.load_catalog(); qs = S.questions()
    if a.only:
        qs = [q for q in qs if q["id"] in a.only.split(",")]
    base = os.path.join(HERE, "runs", a.name); os.makedirs(base, exist_ok=True)
    work = tempfile.mkdtemp(prefix="picker-call-")          # an empty folder, so the tool finds no project files
    sys_file = os.path.join(work, "system.md"); open(sys_file, "w").write(system_prompt(a.notes))
    sch = json.dumps(schema(cat))
    calls_file = os.path.join(base, "calls.jsonl")
    done = set()
    if os.path.exists(calls_file):
        done = {(c["run"], c["id"]) for c in map(json.loads, open(calls_file)) if not c.get("error")}
    todo = [(run, q) for run in range(1, a.runs + 1) for q in qs if (run, q["id"]) not in done]
    lock = threading.Lock()

    def one(job):
        run, q = job
        out = subprocess.run(["claude", "-p", "--model", a.model, "--system-prompt-file", sys_file, "--json-schema", sch,
                              "--output-format", "json", "--no-session-persistence", "--strict-mcp-config", "--tools", "",
                              "--disable-slash-commands"],
                             input="Request: " + q["text"], capture_output=True, text=True, cwd=work, timeout=300)
        rec = {"run": run, "id": q["id"]}
        try:
            d = json.loads(out.stdout)
            pick = d.get("structured_output")
            if d.get("is_error") or not isinstance(pick, dict):
                rec["error"] = str(d.get("result"))[:300]
            else:
                u = d.get("usage", {})
                rec.update(api_ms=d.get("duration_api_ms"), total_ms=d.get("duration_ms"), cost_usd=d.get("total_cost_usd"),
                           model=",".join(d.get("modelUsage", {})), input_tokens=u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                           + u.get("cache_read_input_tokens", 0), output_tokens=u.get("output_tokens"))
        except ValueError:
            rec["error"] = (out.stdout or out.stderr)[:300]; pick = None
        with lock:
            open(calls_file, "a").write(json.dumps(rec) + "\n")
            if "error" not in rec:
                d = os.path.join(base, "run-%d" % run); os.makedirs(d, exist_ok=True)
                open(os.path.join(d, "answers.jsonl"), "a").write(json.dumps({"id": q["id"], **pick}) + "\n")
        return rec

    errors = 0
    with concurrent.futures.ThreadPoolExecutor(a.workers) as pool:
        for i, rec in enumerate(pool.map(one, todo), 1):
            errors += "error" in rec
            if i % 50 == 0 or i == len(todo):
                print("%d of %d calls, %d errors" % (i, len(todo), errors), flush=True)
    calls = [c for c in map(json.loads, open(calls_file)) if not c.get("error")]
    ms = sorted(c["api_ms"] for c in calls)
    if ms:
        print("%d calls recorded. time per call: median %.2f s, 90th percentile %.2f s, slowest %.2f s. cost: $%.2f in all, $%.2f per 1,000. "
              "tokens per call: about %d in, %d out. model: %s" % (
                  len(calls), ms[len(ms) // 2] / 1000, ms[int(len(ms) * 0.9)] / 1000, ms[-1] / 1000, sum(c["cost_usd"] for c in calls),
                  1000 * sum(c["cost_usd"] for c in calls) / len(calls), sum(c["input_tokens"] for c in calls) / len(calls),
                  sum(c["output_tokens"] for c in calls) / len(calls), ", ".join(sorted({c["model"] for c in calls}))))


if __name__ == "__main__":
    main()
