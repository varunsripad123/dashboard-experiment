"""Build time only: a model drafts the picks for each rule from the rule's plain-English sentence, and this compares
the draft with the picks a person put in rules.json. Nothing here runs when the board is built or opened.

  python3 board/draft.py [--model haiku] [--times 3]

Uses the same instructions, catalog and answer format as the picker (picker/call.py). Writes board/drafts.json.
"""
import argparse, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "picker"))
import pick as P, call as C


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--model", default="haiku"); ap.add_argument("--times", type=int, default=3)
    a = ap.parse_args()
    cat = P.load_catalog()
    rules = json.load(open(os.path.join(HERE, "rules.json")))["rules"]
    work = tempfile.mkdtemp(prefix="board-draft-")
    sys_file = os.path.join(work, "system.md"); open(sys_file, "w").write(C.system_prompt(os.path.join(HERE, "..", "picker", "pack", "NOTES-v2.md")))
    sch = json.dumps(C.schema(cat))
    out, same_all = [], 0
    for r in rules:
        want = P.db(P.assemble(r["pick"], cat))
        row = {"rule": r["id"], "ask": r["ask"], "drafts": []}
        for _ in range(a.times):
            res = subprocess.run(["claude", "-p", "--model", a.model, "--system-prompt-file", sys_file, "--json-schema", sch, "--output-format", "json",
                                  "--no-session-persistence", "--strict-mcp-config", "--tools", "", "--disable-slash-commands"],
                                 input="Request: " + r["ask"], capture_output=True, text=True, cwd=work, timeout=300)
            try:
                pick = json.loads(res.stdout).get("structured_output")
            except ValueError:
                pick = None
            bad = P.check(pick, cat) if isinstance(pick, dict) else ["no answer"]
            if bad:
                verdict = "refused by the check"
            elif pick["status"] != "ok":
                verdict = "model said " + pick["status"]
            elif P.canonical(pick) == P.canonical(r["pick"]):
                verdict = "same picks"
            elif P.db(P.assemble(pick, cat)) == want:
                verdict = "different picks, same rows"
            else:
                verdict = "different rows"
            row["drafts"].append({"verdict": verdict, "pick": pick})
        ok = all(d["verdict"] in ("same picks", "different picks, same rows") for d in row["drafts"])
        same_all += ok
        print("%-34s %s" % (r["id"], " | ".join(d["verdict"] for d in row["drafts"])))
        out.append(row)
    json.dump({"model": a.model, "times": a.times, "rules": out}, open(os.path.join(HERE, "drafts.json"), "w"), indent=1)
    print("%d of %d rules drafted to the same rows every time" % (same_all, len(rules)))


if __name__ == "__main__":
    main()
