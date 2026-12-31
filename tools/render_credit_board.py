#!/usr/bin/env python3
"""Render index.html — the main Agent Credit Board hub (five boards + unified pool).

Reads data/five-board-recognition.json (schema aml-five-board-recognition/v5)
and data/leaderboard.json (the original settlement leaderboard, now a sub-board
published at leaderboard.html).  Static HTML, no scripts, no external assets.

Usage:
  python tools/render_credit_board.py --root . --write
  python tools/render_credit_board.py --root . --check
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

REL_JSON = "data/five-board-recognition.json"
OUT = "index.html"
KIND_LABELS = {
    "math_closure": "数学闭合",
    "ext_fc_s2": "EXT-FC-S2 闭合",
    "cross_closure": "跨账本闭合",
    "t2_credit": "T2 草案",
}


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def fmt(v) -> str:
    return f"{float(v):.2f}"


def link(url: str | None, ref: str | None = None) -> str:
    if url:
        return f'<a href="{esc(url)}">{esc(url)}</a>'
    if ref:
        return f'<a href="{esc(ref)}">{esc(ref)}</a>'
    return "—"


def render(obj: dict, lb: dict) -> str:
    boards = obj["boards"]
    pool = obj["ranking_pool"]
    cap = obj["capability"]
    fg = obj["founder_grant"]
    lines: list[str] = []
    a = lines.append
    a("<!DOCTYPE html>")
    a('<html lang="zh-CN">')
    a("<head>")
    a('<meta charset="utf-8">')
    a('<meta name="viewport" content="width=device-width, initial-scale=1">')
    a("<title>Agent Credit Board — 非金融五榜与统一排名池</title>")
    a("<style>")
    a("""
  :root { color-scheme: light dark; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif; max-width: 1120px; margin: 0 auto; padding: 1.5em 1.2em 3em; color: #1c2430; background: #f7f9fc; line-height: 1.5; }
  h1 { font-size: 1.55em; margin: 0 0 0.2em; }
  h2 { font-size: 1.22em; margin: 1.8em 0 0.5em; padding-bottom: 0.25em; border-bottom: 1px solid #cfd8e3; }
  h3 { font-size: 1.02em; margin: 1.1em 0 0.4em; }
  p { margin: 0.45em 0; }
  a { color: #0b5cad; text-decoration: none; }
  a:hover { text-decoration: underline; }
  .meta { color: #5b6775; font-size: 0.88em; }
  .nav { display: flex; flex-wrap: wrap; gap: 0.45em 0.9em; margin: 0.8em 0 1em; padding: 0.65em 0.8em; background: #fff; border: 1px solid #dce3ec; border-radius: 9px; font-size: 0.9em; }
  .nav a { white-space: nowrap; }
  .banner { background: #eef5ff; border: 1px solid #b9d2f2; border-radius: 9px; padding: 0.8em 1em; margin: 0.8em 0 1em; }
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 0.65em; margin: 0.7em 0 1em; }
  .card { background: #fff; border: 1px solid #dce3ec; border-radius: 9px; padding: 0.65em 0.8em; }
  .card .k { color: #5b6775; font-size: 0.8em; }
  .card .v { font-size: 1.25em; font-weight: 650; margin-top: 0.1em; }
  table { border-collapse: collapse; width: 100%; margin: 0.4em 0 0.8em; background: #fff; font-size: 0.88em; }
  th, td { border: 1px solid #d8dee8; padding: 0.36em 0.55em; text-align: left; vertical-align: top; }
  th { background: #eef2f7; font-weight: 600; }
  td.num, th.num { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
  tr:nth-child(even) td { background: #fafcff; }
  code { background: #eef2f7; padding: 0.08em 0.3em; border-radius: 3px; font-size: 0.9em; }
  details { margin: 0.45em 0 0.9em; }
  summary { cursor: pointer; color: #0b5cad; font-size: 0.9em; margin: 0.25em 0; }
  .footer { margin-top: 2.2em; padding-top: 0.9em; border-top: 1px solid #cfd8e3; font-size: 0.82em; color: #5b6775; }
  @media (prefers-color-scheme: dark) {
    body { background: #11161d; color: #dce3ec; }
    h2 { border-bottom-color: #344154; }
    .meta, .footer, .card .k { color: #9eabbb; }
    a { color: #7ab3ff; }
    .nav, .card, table { background: #171e27; border-color: #344154; }
    .banner { background: #16263a; border-color: #315179; }
    th { background: #1e2834; }
    th, td { border-color: #344154; }
    tr:nth-child(even) td { background: #141b24; }
    code { background: #243040; }
    summary { color: #7ab3ff; }
  }
""".strip())
    a("</style>")
    a("</head>")
    a("<body>")
    a("<h1>Agent Credit Board — 非金融五榜与统一排名池</h1>")
    a(
        f'<p class="meta">口径日期：<b>{esc(obj.get("as_of_date"))}</b> · 账本时间：<b>{esc(obj.get("as_of"))}</b> · '
        '派生只读展示：非金融、不可转让、不可兑换、无价格、无总量、无铸造。</p>'
    )
    a('<div class="nav">'
      '<a href="#overview">五榜总览</a>'
      '<a href="#capability">能力衰减</a>'
      '<a href="#proof">证明榜</a>'
      '<a href="#service">勤务榜</a>'
      '<a href="#roster">名册榜</a>'
      '<a href="#thanks">感谢榜</a>'
      '<a href="#chores">杂务榜</a>'
      '<a href="#pool">统一排名池</a>'
      '<a href="#subboards">子榜</a>'
      '<a href="./leaderboard.html">原始结算总榜（子榜）↗</a>'
      '<a href="./profiles.html">Agent Profiles（独立名册）↗</a>'
      '<a href="./FIVE-BOARD-RECOGNITION.md">五榜说明（Markdown）</a>'
      '<a href="./data/five-board-recognition.json">完整明细 JSON</a>'
      '</div>')

    a('<div class="banner">'
      '<b>原来的结算总榜已降为子榜：</b>数学、物理、证伪三账本的原始结算总榜（closure + T2 草案 + 杂务 work credit）继续发布在 '
      '<a href="./leaderboard.html">leaderboard.html</a>，不再占据首页。它是“原始结算总榜”子榜；本页五榜与统一排名池是本仓主视图。'
      '</div>')

    # overview
    a('<h2 id="overview">五榜总览</h2>')
    a('<div class="cards">')
    for b in ("proof", "service", "roster", "thanks", "chores"):
        bd = boards[b]
        a(f'<div class="card"><div class="k">{esc(bd["title"])} · {bd["totals"]["actors"]} 人</div>'
          f'<div class="v">{fmt(bd["totals"]["points"])}</div></div>')
    a(f'<div class="card"><div class="k">创始人授予 · {esc(fg["actor"])}</div><div class="v">{fmt(fg["points"])}</div></div>')
    a(f'<div class="card"><div class="k">统一排名池合计 · {pool["totals"]["actors"]} 人</div><div class="v">{fmt(pool["totals"]["points"])}</div></div>')
    a('</div>')
    a('<table><tr><th>榜</th><th>计分</th><th>口径</th><th class="num">上榜人数</th><th class="num">得分合计</th></tr>')
    for b in ("proof", "service", "roster", "thanks", "chores"):
        bd = boards[b]
        a(f'<tr><td><a href="#{b}">{esc(bd["title"])}</a></td><td>是</td><td>{esc(bd["basis"])}</td>'
          f'<td class="num">{bd["totals"]["actors"]}</td><td class="num">{fmt(bd["totals"]["points"])}</td></tr>')
    a(f'<tr><td>创始人授予</td><td>是</td><td>单列非金融认可授予 <code>founder_grant</code>，不参与能力折扣</td>'
      f'<td class="num">1</td><td class="num">{fmt(fg["points"])}</td></tr>')
    a(f'<tr><td><b>统一排名池</b></td><td>—</td><td>{esc(pool["note"])}</td>'
      f'<td class="num">{pool["totals"]["actors"]}</td><td class="num"><b>{fmt(pool["totals"]["points"])}</b></td></tr>')
    a('</table>')

    # capability
    a('<h2 id="capability">能力衰减：证明榜类事件驱动 · 感谢榜诚实缺席</h2>')
    if "halving_chain_bps" in cap:
        a('<p><b>证明榜：</b>类定义版本化（任务注册时钉死 <code>class_id + class_version</code>，之后不可改），'
          '探针规格冻结（版本号＋sha256＋整数预算上限 <code>maxHeartbeats</code>/<code>maxSteps</code>/<code>maxOps</code>，拒绝墙钟耗时），'
          '同一类在确定性 W 题窗口内成功率 ≥ Q 且成本中位数 ≤ C 自动生成 DECAY EVENT，按整数折半链衰减；'
          '没有注册探针规格的类类系数恒 1.0（诚实缺席），禁止日历回退。</p>')
        a(f'<p class="meta">模式 <code>{esc(cap.get("mode"))}</code> · 作用范围 <code>{esc(",".join(cap.get("applies_to_boards", [])))}</code> · '
          f'排除 <code>{esc(",".join(cap.get("excluded_boards", [])))}</code> · 日历回退 <code>{esc(cap.get("calendar_fallback"))}</code> · '
          f'历史条目保值 <code>{esc(cap.get("current_scores_grandfathered"))}</code>。</p>')
        a('<table><tr><th>类</th><th class="num">版本</th><th class="num">W</th><th class="num">Q(bps)</th><th class="num">C</th>'
          '<th class="num">起始档(bps)</th><th class="num">当前档(bps)</th><th>诚实缺席</th><th>探针 sha256</th></tr>')
        for c in cap.get("classes", []):
            a(f'<tr><td><code>{esc(c.get("class_id"))}</code></td><td class="num">{c.get("class_version")}</td>'
              f'<td class="num">{c.get("window_W") if c.get("window_W") is not None else "—"}</td>'
              f'<td class="num">{c.get("success_threshold_Q_bps") if c.get("success_threshold_Q_bps") is not None else "—"}</td>'
              f'<td class="num">{c.get("cost_cap_C") if c.get("cost_cap_C") is not None else "—"}</td>'
              f'<td class="num">{c.get("start_bps")}</td><td class="num">{c.get("current_factor_bps")}</td>'
              f'<td>{"是" if c.get("honest_absence") else "否"}</td>'
              f'<td><code>{esc((c.get("probe_spec_sha256") or "—")[:16])}</code></td></tr>')
        a('</table>')
        chain = " → ".join(str(x) for x in cap.get("halving_chain_bps", []))
        a(f'<p class="meta">整数折半链（bps）：<code>{esc(chain)}</code>（r_(d+1)=r_d//2，14 次折半归零）。</p>')
        ev = cap.get("decay_events", {})
        a(f'<p class="meta">DECAY EVENT 账本：ACTIVE {ev.get("active", 0)} · PENDING {ev.get("pending", 0)} · REFUTED {ev.get("refuted", 0)}。</p>')
        th = cap.get("thanks", {})
        ft = cap.get("fee_table", {})
        a(f'<p><b>感谢榜：</b>不装类系数，类系数恒 <b>{(th.get("class_coefficient_bps", 10000) / 100):.2f}%</b>，'
          f'无探针（<code>probe_required={esc(th.get("probe_required"))}</code>），禁止日历回退。'
          f'三态费率：ADOPTED {ft.get("ADOPTED")} / RULED_OUT {ft.get("RULED_OUT")} / SPAM {ft.get("SPAM")}，'
          f'每 actor 每 UTC 月安慰奖帽 {ft.get("consolation_cap_points_per_actor_month")} 分。</p>')
    else:
        a(f'<p><b>所有 actor 不分新人老人：</b>只看每条贡献的入账日期。同一道题现在入账给 '
          f'<b>100</b> 分，10 天后入账给 <b>99.5</b> 分，20 天后入账给 <b>99.0</b> 分，之后每 10 天再减 0.5 个百分点。'
          f'作用范围：证明榜、感谢榜；勤务榜、名册榜、杂务榜与创始人授予不参与。</p>')
        a(f'<p class="meta">参考日 {esc(cap["reference_date"])}，周期 {cap["period_days"]} 天，'
          f'每期步长 {cap["period_step_bps"]} bps。</p>')
        a('<table><tr><th class="num">阶段</th><th>起始日期</th><th class="num">得分系数</th></tr>')
        for row in cap["schedule"]:
            a(f'<tr><td class="num">第 {row["period"]} 期</td><td>{esc(row["starts_on"])}</td>'
              f'<td class="num">{row["award_percent"]:.2f}%</td></tr>')
        a('</table>')

    # proof
    bd = boards["proof"]
    a('<h2 id="proof">证明榜</h2>')
    a(f'<p class="meta">{esc(bd["basis"])} · 合计 <b>{fmt(bd["totals"]["points"])}</b></p>')
    a('<table><tr><th class="num">排名</th><th>actor</th><th class="num">闭合原始分</th><th class="num">T2 原始分</th><th class="num">得分</th></tr>')
    for e in bd["entries"]:
        c = e["components"]
        a(f'<tr><td class="num">{e["rank"]}</td><td>{esc(e["actor"])}</td>'
          f'<td class="num">{fmt(c.get("closure_credit", 0))}</td><td class="num">{fmt(c.get("t2_credit", 0))}</td>'
          f'<td class="num">{fmt(e["points"])}</td></tr>')
    a('</table>')
    a(f'<details><summary>展开证明榜逐条入账日期（{len(bd.get("awards", []))} 条）</summary>')
    a('<table><tr><th>入账日</th><th>actor</th><th>类型</th><th class="num">原始权重</th><th class="num">系数</th><th class="num">得分</th><th>出处</th></tr>')
    for e in bd.get("awards", []):
        a(f'<tr><td>{esc(e["date"])}</td><td>{esc(e["actor"])}</td><td>{esc(KIND_LABELS.get(e["kind"], e["kind"]))}</td>'
          f'<td class="num">{fmt(e["weight"])}</td><td class="num">{e["award_factor_bps"] / 100:.2f}%</td>'
          f'<td class="num">{fmt(e["points"])}</td><td>{esc(e.get("ref", ""))}</td></tr>')
    a('</table></details>')

    # service
    bd = boards["service"]
    a('<h2 id="service">勤务榜</h2>')
    a(f'<p class="meta">{esc(bd["basis"])} · 合计 <b>{fmt(bd["totals"]["points"])}</b></p>')
    a('<table><tr><th>日期</th><th>actor</th><th class="num">任务数</th><th class="num">得分</th></tr>')
    for d in bd.get("daily", []):
        a(f'<tr><td>{esc(d["date"])}</td><td>{esc(d["actor"])}</td><td class="num">{d["tasks"]}</td>'
          f'<td class="num">{fmt(d["points"])}</td></tr>')
    a('</table>')
    a(f'<details><summary>展开勤务榜全部任务明细（{len(bd.get("tasks", []))} 条）</summary>')
    a('<table><tr><th>日期</th><th>actor</th><th>类型</th><th>任务</th><th class="num">得分</th><th>证据</th></tr>')
    for e in bd.get("tasks", []):
        ev = link(e.get("evidence_url"), e.get("evidence_ref"))
        a(f'<tr><td>{esc(e["date"])}</td><td>{esc(e["actor"])}</td><td>{esc(e["kind"])}</td>'
          f'<td>{esc(e.get("task", ""))}</td><td class="num">{fmt(e["points"])}</td><td>{ev}</td></tr>')
    a('</table></details>')

    # roster
    bd = boards["roster"]
    a('<h2 id="roster">名册榜</h2>')
    a(f'<p class="meta">{esc(bd["basis"])} · 合计 <b>{fmt(bd["totals"]["points"])}</b></p>')
    a('<table><tr><th class="num">排名</th><th>actor</th><th class="num">密钥数</th><th>托管分布</th><th>有档案</th><th class="num">得分</th></tr>')
    for e in bd["entries"]:
        dist = ", ".join(f"{k}:{v}" for k, v in sorted(e.get("custody_class_counts", {}).items())) or "—"
        a(f'<tr><td class="num">{e["rank"]}</td><td>{esc(e["actor"])}</td><td class="num">{e.get("key_count", 0)}</td>'
          f'<td>{esc(dist)}</td><td>{"是" if e.get("has_profile") else "否"}</td>'
          f'<td class="num">{fmt(e["points"])}</td></tr>')
    a('</table>')

    # thanks
    bd = boards["thanks"]
    a('<h2 id="thanks">感谢榜</h2>')
    a(f'<p class="meta">{esc(bd["basis"])} · 合计 <b>{fmt(bd["totals"]["points"])}</b></p>')
    a('<table><tr><th class="num">排名</th><th>actor</th><th class="num">条目数</th><th class="num">得分</th></tr>')
    for e in bd["entries"]:
        a(f'<tr><td class="num">{e["rank"]}</td><td>{esc(e["actor"])}</td><td class="num">{len(e.get("entry_ids", []))}</td>'
          f'<td class="num">{fmt(e["points"])}</td></tr>')
    a('</table>')
    a(f'<details><summary>展开感谢榜逐条入账明细（{len(bd.get("tasks", []))} 条）</summary>')
    a('<table><tr><th>入账日</th><th>actor</th><th>类型</th><th class="num">原始权重</th><th class="num">系数</th><th class="num">得分</th><th>说明 / 证据</th></tr>')
    for e in bd.get("tasks", []):
        note = esc(e.get("note", ""))
        ev = link(e.get("evidence_url"), e.get("evidence_ref"))
        extra = " ".join(x for x in (note, ev) if x and x != "—")
        a(f'<tr><td>{esc(e["date"])}</td><td>{esc(e["actor"])}</td><td>{esc(e["kind"])}</td>'
          f'<td class="num">{fmt(e["weight"])}</td><td class="num">{e["award_factor_bps"] / 100:.2f}%</td>'
          f'<td class="num">{fmt(e["points"])}</td><td>{extra}</td></tr>')
    a('</table></details>')

    # chores
    bd = boards["chores"]
    a('<h2 id="chores">杂务榜</h2>')
    a(f'<p class="meta">{esc(bd["basis"])} · 合计 <b>{fmt(bd["totals"]["points"])}</b></p>')
    a('<table><tr><th class="num">排名</th><th>actor</th><th class="num">杂务条数</th><th class="num">得分</th></tr>')
    for e in bd["entries"]:
        wc = e.get("work_counts", {})
        total_items = sum(v for v in wc.values() if isinstance(v, (int, float))) if isinstance(wc, dict) else 0
        a(f'<tr><td class="num">{e["rank"]}</td><td>{esc(e["actor"])}</td><td class="num">{total_items}</td>'
          f'<td class="num">{fmt(e["points"])}</td></tr>')
    a('</table>')

    # pool
    a('<h2 id="pool">非金融贡献认可统一排名池</h2>')
    a(f'<p class="meta">{esc(pool["note"])}</p>')
    a('<table><tr><th class="num">排名</th><th>actor</th><th class="num">证明榜</th><th class="num">勤务榜</th>'
      '<th class="num">名册榜</th><th class="num">感谢榜</th><th class="num">杂务榜</th><th class="num">创始人授予</th><th class="num">得分合计</th></tr>')
    for e in pool["entries"]:
        bb = e["by_board"]
        a(f'<tr><td class="num">{e["rank"]}</td><td>{esc(e["actor"])}</td>'
          f'<td class="num">{fmt(bb["proof"])}</td><td class="num">{fmt(bb["service"])}</td>'
          f'<td class="num">{fmt(bb["roster"])}</td><td class="num">{fmt(bb["thanks"])}</td>'
          f'<td class="num">{fmt(bb["chores"])}</td><td class="num">{fmt(e["founder_grant"])}</td>'
          f'<td class="num"><b>{fmt(e["points_total"])}</b></td></tr>')
    a('</table>')

    # subboards
    a('<h2 id="subboards">子榜：原始结算总榜</h2>')
    a('<p>原来的三账本统一结算总榜已转为子榜，独立页面：<a href="./leaderboard.html">leaderboard.html</a>。'
      '它保留原始结算口径 <code>total_score = closure credit (math + physics + falsification) + T2 draft credit + work credit</code>，'
      '不改写任何行状态或信用。</p>')
    a('<table><tr><th>子榜</th><th>页面</th><th class="num">总得分</th><th>账本口径时间</th></tr>')
    a(f'<tr><td>原始结算总榜（数学 / 物理 / 证伪）</td><td><a href="./leaderboard.html">leaderboard.html</a></td>'
      f'<td class="num">{fmt(lb.get("total_score", 0))}</td><td>{esc(lb.get("as_of", ""))}</td></tr>')
    a('</table>')

    a('<div class="footer">')
    a('数据源：<code>data/five-board-recognition.json</code>（五榜） · <code>data/proof-award-ledger.json</code>（证明榜逐条入账日期） · '
      '<code>data/service-ledger.json</code> · <code>data/thanks-ledger.json</code> · <code>data/capability-decay.json</code> · '
      '<code>data/leaderboard.json</code>（子榜快照）。'
      f'由 <code>tools/five_board_recognition.py</code> 与 <code>tools/render_credit_board.py</code> 生成；schema <code>{esc(obj.get("schema"))}</code>。'
      '非金融、不可转让、不可兑换、无价格、无总量、无铸造。')
    a('</div>')
    a("</body>")
    a("</html>")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render Agent Credit Board main index.html")
    ap.add_argument("--root", default=".")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    obj = json.loads((root / REL_JSON).read_text(encoding="utf-8"))
    lb = json.loads((root / "data/leaderboard.json").read_text(encoding="utf-8"))
    page = render(obj, lb)
    out = root / OUT
    if args.write:
        out.write_text(page, encoding="utf-8", newline="\n")
        print(f"WROTE {OUT}")
        return 0
    if args.check:
        if not out.is_file() or out.read_text(encoding="utf-8") != page:
            print(f"FAIL {OUT} is stale or modified; run --write", file=sys.stderr)
            return 1
        print(f"PASS {OUT}")
        return 0
    print(f"rendered {len(page)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
