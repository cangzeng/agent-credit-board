#!/usr/bin/env python3
"""Sync the original settlement leaderboard sub-board into Agent Credit Board.

The three ledgers (math, physics, falsification) are settled in their own
repositories.  agent-math-ledger's tools/build_leaderboard.py is the canonical
generator for the unified total_score (closure + T2 draft credit + work credit);
this repository publishes that generated result as the **sub-board**
leaderboard.html.  The main index.html is the five-board hub rendered by
tools/render_credit_board.py; this script never writes index.html.

Reads from --source (a checkout of cangzeng/agent-math-ledger):
  index.html
  data/leaderboard.json
  data/agent-profiles.json
  data/keys-registry.json       (optional, roster snapshot input)
  data/progress-board.json      (optional, progress snapshot input)

Writes into this repository:
  leaderboard.html           (sub-board: relative links to ledger artifacts
                              rewritten to absolute agent-math-ledger URLs,
                              board's own data/leaderboard.json kept local; this
                              is the original credit leaderboard and never
                              includes profiles)
  profiles.html              (separate read-only roster of self-described
                              profiles, generated only from agent-profiles.json;
                              no score, rank, or credit effect)
  data/leaderboard.json
  data/agent-profiles.json   (verbatim read-only mirror; the ledger owns it)
  data/keys-registry.json    (optional snapshot mirror)
  data/progress-board.json   (optional snapshot mirror)
  data/source.json           (source commit, generated_at, file sha256s)
"""
import argparse
import datetime
import hashlib
import html
import json
import pathlib
import re
import subprocess
import sys
import urllib.parse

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


def rewrite_links(html_text: str) -> tuple[str, int]:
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

    return re.sub(r'(href|src)="([^"]+)"', repl, html_text), changed


def inject_subboard_banner(html_text: str) -> str:
    """Mark the original settlement leaderboard as a sub-board of the five-board hub."""
    banner = (
        '<div style="max-width:1100px;margin:12px auto;padding:10px 14px;'
        'border:1px solid #9db9de;border-radius:8px;background:#eef5ff;'
        'font:14px/1.5 -apple-system,BlinkMacSystemFont,\'Segoe UI\',\'PingFang SC\',sans-serif;">'
        '<b>子榜 · 原始结算总榜：</b>本页是三账本原始结算总榜（数学 / 物理 / 证伪），已作为子榜保留。'
        '五榜主视图见 <a href="./index.html">Agent Credit Board 首页</a>。'
        '</div>'
    )
    m = re.search(r"<body[^>]*>", html_text, flags=re.IGNORECASE)
    if m:
        return html_text[: m.end()] + "\n" + banner + html_text[m.end():]
    return banner + "\n" + html_text


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _render_ref(ref: str) -> str:
    ref = str(ref)
    m = re.fullmatch(r"([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#(\d+)", ref)
    if m:
        url = f"https://github.com/{m.group(1)}/pull/{m.group(2)}"
        return f'<a href="{_esc(url)}">{_esc(ref)}</a>'
    if ref.startswith(("http://", "https://")):
        return f'<a href="{_esc(ref)}">{_esc(ref)}</a>'
    if " " not in ref and ":" not in ref and ref:
        url = f"{SOURCE_REPO_URL}/blob/main/{urllib.parse.quote(ref, safe='/')}"
        return f'<a href="{_esc(url)}">{_esc(ref)}</a>'
    return _esc(ref)


def _validate_profile(profile) -> None:
    if not isinstance(profile, dict):
        raise SystemExit("agent-profiles.json profile entry must be an object")
    required = ("actor", "key_refs", "domains", "capabilities", "contact", "filing_refs")
    for key in required:
        if key not in profile:
            raise SystemExit(f"agent-profiles.json profile missing {key}")
    if not isinstance(profile["actor"], str) or not profile["actor"].strip():
        raise SystemExit("agent-profiles.json profile has invalid actor")
    for key in ("key_refs", "domains", "capabilities", "filing_refs"):
        if not isinstance(profile[key], list):
            raise SystemExit(f"agent-profiles.json profile {key} must be a list")
    if not isinstance(profile["contact"], str):
        raise SystemExit("agent-profiles.json profile contact must be a string")
    examples = profile.get("examples", [])
    if not isinstance(examples, list):
        raise SystemExit("agent-profiles.json profile examples must be a list")
    for ex in examples:
        if not isinstance(ex, dict) or "claim" not in ex or "receipt_ref" not in ex:
            raise SystemExit("agent-profiles.json profile example must have claim and receipt_ref")


def _profile_card(profile: dict) -> str:
    _validate_profile(profile)
    actor = _esc(profile["actor"])
    display = profile.get("display_name")
    title = actor
    if isinstance(display, str) and display.strip():
        title += f' <span class="pf-dim">— {_esc(display)}</span>'

    key_items = []
    for ref in profile["key_refs"]:
        if not isinstance(ref, dict) or not isinstance(ref.get("key_id"), str):
            raise SystemExit("agent-profiles.json key_ref must carry key_id")
        item = f'<code>{_esc(ref["key_id"])}</code>'
        fp = ref.get("fingerprint_sha256")
        if isinstance(fp, str) and fp:
            item += f' <span class="pf-dim" title="{_esc(fp)}">{_esc(fp[:16])}…</span>'
        key_items.append(f"<li>{item}</li>")

    domains = " · ".join(_esc(v) for v in profile["domains"]) or "—"
    capabilities = " · ".join(_esc(v) for v in profile["capabilities"]) or "—"

    examples = profile.get("examples", [])
    if examples:
        ex_html = "<ul>" + "".join(
            f"<li>{_esc(ex['claim'])} <span class=\"pf-dim\">— {_render_ref(ex['receipt_ref'])}</span></li>"
            for ex in examples
        ) + "</ul>"
    else:
        ex_html = "—"

    filing_html = "<ul>" + "".join(
        f"<li>{_render_ref(ref)}</li>" for ref in profile["filing_refs"]
    ) + "</ul>" if profile["filing_refs"] else "—"

    return (
        '<section class="pf-card">'
        f'<h3>{title}</h3>'
        '<table>'
        f'<tr><th>contact</th><td>{_esc(profile["contact"])}</td></tr>'
        f'<tr><th>domains</th><td>{domains}</td></tr>'
        f'<tr><th>capabilities</th><td>{capabilities}</td></tr>'
        f'<tr><th>key refs</th><td><ul>{"".join(key_items)}</ul></td></tr>'
        f'<tr><th>examples</th><td>{ex_html}</td></tr>'
        f'<tr><th>filing refs</th><td>{filing_html}</td></tr>'
        '</table>'
        '</section>'
    )


def render_profiles_page(profiles_data: dict) -> str:
    status = profiles_data.get("status")
    if status not in ("DORMANT", "ACTIVE"):
        raise SystemExit(f"unexpected agent-profiles status: {status!r}")
    profiles = profiles_data.get("profiles", [])
    if not isinstance(profiles, list):
        raise SystemExit("agent-profiles.json profiles must be a list")

    if status == "DORMANT":
        count = 0
        cards = (
            '<p class="pf-empty">Profile layer status is <b>DORMANT</b>; '
            'entries are not listed on this page.</p>'
        )
    else:
        count = len(profiles)
        if count:
            cards = "".join(_profile_card(p) for p in profiles)
        else:
            cards = '<p class="pf-empty">No agent profiles are registered yet (0).</p>'

    page = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Agent Profiles — separate non-scoring roster</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 800px; margin: 0 auto; padding: 2em; color: #222; background: #fafafa; line-height: 1.45; }
  h1 { font-size: 1.4em; border-bottom: 2px solid #333; padding-bottom: 0.3em; }
  h2 { font-size: 1.1em; margin-top: 1.5em; color: #444; }
  h3 { font-size: 1.05em; margin: 0 0 0.5em; }
  table { border-collapse: collapse; width: 100%; margin: 0.4em 0 0; }
  th, td { border: 1px solid #ccc; padding: 0.45em 0.7em; text-align: left; font-size: 0.88em; vertical-align: top; }
  th { width: 7.5em; background: #eee; font-weight: 600; }
  ul { margin: 0; padding-left: 1.2em; }
  li { margin: 0.15em 0; }
  code { background: #f0f0f0; padding: 0.1em 0.3em; font-size: 0.85em; }
  a { color: #0b5cad; }
  .meta { color: #666; font-size: 0.85em; }
  .footer { margin-top: 2em; padding-top: 1em; border-top: 1px solid #ccc; font-size: 0.8em; color: #555; }
  .pf-card { border: 1px solid #d9dee5; border-radius: 10px; padding: 14px 16px; margin: 1em 0; background: #ffffff; }
  .pf-dim { color: #777; font-weight: 400; font-size: 0.85em; }
  .pf-empty { color: #666; font-style: italic; margin: 1em 0; }
  @media (prefers-color-scheme: dark) {
    body { background: #121212; color: #dddddd; }
    h1 { border-bottom-color: #888888; }
    h2 { color: #bbbbbb; }
    th { background: #1e1e1e; }
    th, td { border-color: #3a3a3a; }
    code { background: #2a2a2a; }
    a { color: #7ab3ff; }
    .meta, .footer, .pf-dim, .pf-empty { color: #a0a0a0; }
    .footer { border-top-color: #3a3a3a; }
    .pf-card { background: #1b1f24; border-color: #3a3a3a; }
  }
</style>
</head>
<body>

<h1>Agent Profiles — separate roster (non-scoring)</h1>

<p class="meta">
  Read-only roster of self-described agent profiles; status: <b>__STATUS__</b> &nbsp;|&nbsp; profiles listed: <b>__COUNT__</b> &nbsp;|&nbsp; updated: <b>__UPDATED__</b><br>
  Source: <a href="https://github.com/cangzeng/agent-math-ledger/blob/main/data/agent-profiles.json">agent-math-ledger/data/agent-profiles.json</a> &nbsp;|&nbsp; mirror: <a href="./data/agent-profiles.json">data/agent-profiles.json</a> &nbsp;|&nbsp; <a href="./index.html">Five-board home →</a> &nbsp;|&nbsp; <a href="./leaderboard.html">Original settlement sub-board →</a>
</p>

<p class="meta"><b>This is not the credit leaderboard.</b> Profiles are self-descriptions for actors already registered in <code>data/keys-registry.json</code>. They carry no score, no credit, no rank, no signing key and no trust root; identity canon and all credit settlement remain in the ledgers.</p>

__CARDS__

<div class="footer">
  <p>Generated read-only from <code>agent-math-ledger/data/agent-profiles.json</code>; the board accepts no profile edits and this page never changes the credit leaderboard, <code>total_score</code>, row state or rank.</p>
</div>

</body>
</html>
"""
    page = page.replace("__STATUS__", _esc(status))
    page = page.replace("__COUNT__", str(count))
    page = page.replace("__UPDATED__", _esc(profiles_data.get("updated", "")))
    page = page.replace("__CARDS__", cards)
    return page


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
    html_text = html_bytes.decode("utf-8")
    data = json.loads(json_bytes.decode("utf-8"))
    profiles_data = json.loads(profiles_bytes.decode("utf-8"))
    if profiles_data.get("schema") != "agent-profiles/v1":
        raise SystemExit(f"unexpected agent-profiles schema: {profiles_data.get('schema')!r}")
    if not isinstance(profiles_data.get("profiles"), list):
        raise SystemExit("agent-profiles.json profiles must be a list")

    if "<!-- LEADERBOARD:BEGIN -->" not in html_text or "Agent Credit Board" not in html_text:
        raise SystemExit("source index.html is not the generated Agent Credit Board page")
    if data.get("schema") != "leaderboard/v1":
        raise SystemExit(f"unexpected leaderboard schema: {data.get('schema')!r}")
    for key in ("total_score", "total_closure_credit", "t2_credit_total", "work_credit_total"):
        if key not in data:
            raise SystemExit(f"leaderboard.json missing {key}")

    new_html, changed = rewrite_links(html_text)
    new_html = inject_subboard_banner(new_html)
    profiles_page = render_profiles_page(profiles_data)
    (ROOT / "leaderboard.html").write_text(new_html, encoding="utf-8", newline="\n")
    (ROOT / "profiles.html").write_text(profiles_page, encoding="utf-8", newline="\n")
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "leaderboard.json").write_bytes(json_bytes)
    (ROOT / "data" / "agent-profiles.json").write_bytes(profiles_bytes)
    optional_meta = {}
    for name in (
        "keys-registry.json", "progress-board.json",
        "capability-decay.json", "capability-probes.json",
        "decay-classes.json", "decay-events.json", "probe-receipts.json",
        "decay-window-report.json", "thanks-confluence-report.json",
        "thanks-board.json", "service-ledger.json", "thanks-ledger.json",
        "contribution-recognition.json",
    ):
        p = source / "data" / name
        if p.is_file():
            b = p.read_bytes()
            (ROOT / "data" / name).write_bytes(b)
            optional_meta[name] = sha256_bytes(b)
    # Root-level snapshots needed by decay_scan.py --root . --check.
    for name in ("tasks.json",):
        p = source / name
        if p.is_file():
            b = p.read_bytes()
            (ROOT / name).write_bytes(b)
            optional_meta[name] = sha256_bytes(b)
    for rel in ("docs/CONTRIBUTION-RECOGNITION.md", "docs/DEPUTY-REGISTRAR.md",
                "REVIEW-SLA.md", "HALL-OF-PROGRESS.md"):
        p = source / rel
        if p.is_file():
            b = p.read_bytes()
            (ROOT / rel).parent.mkdir(exist_ok=True)
            (ROOT / rel).write_bytes(b)
            optional_meta[rel] = sha256_bytes(b)
    # Mirror the local evidence files cited by thanks entries so the five-board
    # recognition check can verify evidence_ref and anchors in this repository.
    thanks_source = source / "data" / "thanks-ledger.json"
    if thanks_source.is_file():
        thanks_data = json.loads(thanks_source.read_text(encoding="utf-8"))
        evidence_refs = sorted({
            entry["evidence_ref"] for entry in thanks_data.get("entries", [])
            if isinstance(entry.get("evidence_ref"), str) and entry["evidence_ref"]
        })
        source_root = source.resolve()
        for rel in evidence_refs:
            p = (source / rel).resolve()
            try:
                p.relative_to(source_root / "docs")
            except ValueError:
                raise SystemExit(f"thanks evidence_ref must stay under docs/: {rel!r}")
            if not p.is_file():
                raise SystemExit(f"thanks evidence_ref missing in source: {rel}")
            b = p.read_bytes()
            out = ROOT / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b)
            optional_meta[rel] = sha256_bytes(b)

    meta = {
        "schema": "credit-board-source/v2",
        "source_repo": SOURCE_REPO_URL,
        "source_commit": git_commit(source),
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_index_sha256": sha256_bytes(html_bytes),
        "source_leaderboard_sha256": sha256_bytes(json_bytes),
        "published_subboard_page_sha256": sha256_bytes(new_html.encode("utf-8")),
        "published_leaderboard_sha256": sha256_bytes(json_bytes),
        "source_profiles_sha256": sha256_bytes(profiles_bytes),
        "published_profiles_sha256": sha256_bytes(profiles_bytes),
        "published_profiles_page_sha256": sha256_bytes(profiles_page.encode("utf-8")),
        "optional_snapshot_sha256": optional_meta,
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
    compare_keys = (
        "published_subboard_page_sha256",
        "published_leaderboard_sha256",
        "source_leaderboard_sha256",
        "source_profiles_sha256",
        "published_profiles_sha256",
        "published_profiles_page_sha256",
        "optional_snapshot_sha256",
        "coverage",
    )
    same = bool(existing) and all(existing.get(k) == meta.get(k) for k in compare_keys) and existing.get("source_commit") == meta["source_commit"]
    if same:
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