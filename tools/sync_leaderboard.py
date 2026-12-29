#!/usr/bin/env python3
"""Sync the standalone Agent Credit Board from the canonical ledger generator output.

The three ledgers (math, physics, falsification) are settled in their own
repositories.  agent-math-ledger's tools/build_leaderboard.py is the canonical
generator for the unified total_score (closure + T2 draft credit + work credit);
this repository publishes that generated result as a standalone board.

Reads from --source (a checkout of cangzeng/agent-math-ledger):
  index.html
  data/leaderboard.json
  data/agent-profiles.json

Writes into this repository:
  index.html                 (relative links to ledger artifacts rewritten to
                              absolute agent-math-ledger URLs, board's own
                              data/leaderboard.json kept local)
  data/leaderboard.json
  data/agent-profiles.json   (verbatim read-only mirror; the ledger owns it)
  data/source.json           (source commit, generated_at, file sha256s)
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE_REPO_URL = "https://github.com/cangzeng/agent-math-ledger"
LOCAL_DATA_PREFIX = "data/leaderboard.json"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_commit(source: pathlib.Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
        ).strip()
        if re.fullmatch(r"[0-9a-f]{40}", out):
            return out
    except Exception:
        pass
    return "UNKNOWN"


def rewrite_links(html: str) -> tuple[str, int]:
    changed = 0

    def repl(match: re.Match) -> str:
        nonlocal changed
        attr, value = match.group(1), match.group(2)
        if value.startswith(("#", "http://", "https://", "mailto:", "data:")):
            return match.group(0)
        rel = value.lstrip("./")
        if rel == LOCAL_DATA_PREFIX:
            return match.group(0)
        if not rel:
            return match.group(0)
        changed += 1
        return f'{attr}="{SOURCE_REPO_URL}/blob/main/{rel}"'

    return re.sub(r'(href|src)="([^"]+)"', repl, html), changed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="checkout of cangzeng/agent-math-ledger")
    args = ap.parse_args()
    source = pathlib.Path(args.source).resolve()

    src_html_path = source / "index.html"
    src_json_path = source / "data" / "leaderboard.json"
    src_profiles_path = source / "data" / "agent-profiles.json"
    html_bytes = src_html_path.read_bytes()
    json_bytes = src_json_path.read_bytes()
    if not src_profiles_path.is_file():
        raise SystemExit("source data/agent-profiles.json missing")
    profiles_bytes = src_profiles_path.read_bytes()
    html = html_bytes.decode("utf-8")
    data = json.loads(json_bytes.decode("utf-8"))
    profiles_data = json.loads(profiles_bytes.decode("utf-8"))
    if profiles_data.get("schema") != "agent-profiles/v1":
        raise SystemExit(f"unexpected agent-profiles schema: {profiles_data.get('schema')!r}")
    if not isinstance(profiles_data.get("profiles"), list):
        raise SystemExit("agent-profiles.json profiles must be a list")

    if "<!-- LEADERBOARD:BEGIN -->" not in html or "Agent Credit Board" not in html:
        raise SystemExit("source index.html is not the generated Agent Credit Board page")
    if data.get("schema") != "leaderboard/v1":
        raise SystemExit(f"unexpected leaderboard schema: {data.get('schema')!r}")
    for key in ("total_score", "total_closure_credit", "t2_credit_total", "work_credit_total"):
        if key not in data:
            raise SystemExit(f"leaderboard.json missing {key}")

    new_html, changed = rewrite_links(html)
    (ROOT / "index.html").write_text(new_html, encoding="utf-8", newline="\n")
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "leaderboard.json").write_bytes(json_bytes)
    (ROOT / "data" / "agent-profiles.json").write_bytes(profiles_bytes)

    meta = {
        "schema": "credit-board-source/v1",
        "source_repo": SOURCE_REPO_URL,
        "source_commit": git_commit(source),
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_index_sha256": sha256_bytes(html_bytes),
        "source_leaderboard_sha256": sha256_bytes(json_bytes),
        "published_index_sha256": sha256_bytes(new_html.encode("utf-8")),
        "published_leaderboard_sha256": sha256_bytes(json_bytes),
        "source_profiles_sha256": sha256_bytes(profiles_bytes),
        "published_profiles_sha256": sha256_bytes(profiles_bytes),
        "rewritten_relative_links": changed,
        "coverage": {
            "ledgers": ["math", "physics", "falsification"],
            "math_closure_credit": data.get("math_closure_credit"),
            "physics_closure_credit": data.get("physics_closure_credit"),
            "falsification_closure_credit": data.get("falsification_closure_credit"),
            "t2_credit_total": data.get("t2_credit_total"),
            "work_credit_total": data.get("work_credit_total"),
            "total_score": data.get("total_score"),
            "as_of": data.get("as_of"),
            "profiles_status": profiles_data.get("status"),
            "profiles_count": len(profiles_data.get("profiles", [])),
        },
    }
    meta_path = ROOT / "data" / "source.json"
    existing = None
    if meta_path.exists():
        try:
            existing = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            existing = None
    if (
        existing
        and existing.get("schema") == meta["schema"]
        and existing.get("published_index_sha256") == meta["published_index_sha256"]
        and existing.get("published_leaderboard_sha256") == meta["published_leaderboard_sha256"]
        and existing.get("source_leaderboard_sha256") == meta["source_leaderboard_sha256"]
        and existing.get("source_profiles_sha256") == meta["source_profiles_sha256"]
        and existing.get("published_profiles_sha256") == meta["published_profiles_sha256"]
        and existing.get("coverage") == meta["coverage"]
    ):
        meta = existing
        meta_path.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        print("unchanged", json.dumps(meta["coverage"], ensure_ascii=False))
        return 0
    meta_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(meta["coverage"], ensure_ascii=False))
    print("source_commit=", meta["source_commit"], "rewritten_links=", changed)
    return 0


if __name__ == "__main__":
    sys.exit(main())