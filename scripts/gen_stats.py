#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
色彩工坊 · 开发统计生成脚本

从 ColorStudio 仓库的 git 历史和本机开发会话记录计算统计数据，写入：
  - dev_stats.json     统计 JSON（供外部页面 / App 拉取）
  - CHANGELOG.md       逐版本开发记录
  - README.md          STATS 标记之间的统计卡片（自动更新）
  - index.html         独立数据页（数字内联，可直接打开）
  - history.json       每次同步的历史快照（追加）

用法：
  python3 scripts/gen_stats.py --repo ../ColorStudio [--session <会话.jsonl>] [--out .]

无第三方依赖，只用 Python 3 标准库。
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys

STARTED_AT = "2026-12-20 17:13"   # 首次 ColorStudio 需求沟通时间
FIX_ROUNDS_FROM = "1.4"           # 「集中打磨」统计起点版本


def sh(args, cwd):
    return subprocess.check_output(args, cwd=cwd, text=True, errors="replace",
                                   stderr=subprocess.DEVNULL)


def git_commits(repo):
    sep = "\x1f"
    rec = "\x1e"
    out = sh(["git", "log", "--reverse", "--date=format:%Y-%m-%d %H:%M",
              f"--format=%H{sep}%h{sep}%ad{sep}%s{sep}%b{rec}"], repo)
    commits = []
    for chunk in out.split(rec):
        chunk = chunk.strip("\n")
        if not chunk.strip():
            continue
        parts = chunk.split(sep)
        if len(parts) < 4:
            continue
        h, short, date, subject = parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3].strip()
        body = parts[4].strip() if len(parts) > 4 else ""
        ver = ""
        code = ""
        try:
            manifest = sh(["git", "show", f"{h}:AndroidManifest.xml"], repo)
            m = re.search(r'versionCode="(\d+)"', manifest)
            code = m.group(1) if m else ""
            m = re.search(r'versionName="([^"]+)"', manifest)
            ver = m.group(1) if m else ""
        except Exception:
            pass
        commits.append({
            "hash": short, "full": h, "date": date, "subject": subject,
            "body": body, "version": ver, "version_code": code,
        })
    return commits


def code_lines(repo):
    total = 0
    files = 0
    for root, _dirs, names in os.walk(os.path.join(repo, "src")):
        for n in names:
            if n.endswith(".java"):
                files += 1
                with open(os.path.join(root, n), "r", encoding="utf-8", errors="replace") as f:
                    total += f.read().count("\n")
    return total, files


def parse_session(path, start_epoch):
    """统计项目期间的真实用户发言数、工具调用次数、交流字数。"""
    feedback = 0
    tool_calls = 0
    chars = 0
    days = set()
    seen = set()
    if not path or not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            ts = d.get("timestamp", 0) or 0
            if ts / 1000.0 < start_epoch:
                continue
            t = d.get("type")
            if t == "function_call":
                tool_calls += 1
                continue
            if t != "message":
                continue
            role = d.get("role")
            text = ""
            for c in d.get("content", []) or []:
                if isinstance(c, dict) and c.get("type") in ("input_text", "output_text"):
                    text += c.get("text", "") or ""
            if not text.strip():
                continue
            if role == "user":
                clean = re.sub(r"<system-reminder.*?</system-reminder>", "", text, flags=re.S).strip()
                clean = re.sub(r'^\{"providerData".*?"text":"', "", clean, flags=re.S).strip()
                if not clean or clean.startswith("<task-notification") or clean.startswith("<cb_summary"):
                    continue
                key = clean[:120]
                if key in seen:
                    continue
                seen.add(key)
                feedback += 1
                dt = datetime.datetime.fromtimestamp(ts / 1000.0)
                days.add(dt.strftime("%Y-%m-%d"))
                chars += len(clean)
            elif role == "assistant":
                chars += len(text)
    return {"feedback": feedback, "tool_calls": tool_calls, "chars": chars, "days": sorted(days)}


def build_stats(repo, session_path, now, prev=None, no_session=False):
    commits = git_commits(repo)
    if not commits:
        raise SystemExit("仓库没有提交记录")
    start = datetime.datetime.strptime(STARTED_AT, "%Y-%m-%d %H:%M")
    start_epoch = start.timestamp()
    days = round((now - start).total_seconds() / 86400.0, 1)

    sess = None if no_session else parse_session(session_path, start_epoch)
    if sess and sess["feedback"] > 0:
        feedback = sess["feedback"]
        tool_calls = sess["tool_calls"]
        active_days = len(sess["days"])
        active_list = sess["days"]
        chars = sess["chars"]
        have_session = True
    else:
        prev = prev or {}
        feedback = int(str(prev.get("feedback", "0")).replace(",", "") or 0)
        tool_calls = int(str(prev.get("tool_calls", "0")).replace(",", "") or 0)
        chars = int(str(prev.get("chars", "0")).replace(",", "") or 0)
        active_list = sorted(set(prev.get("caliber", {}).get("active_dates", []))) if prev.get("caliber", {}).get("active_dates") else sorted({c["date"][:10] for c in commits})
        active_days = int(prev.get("active_days", len(active_list)) or len(active_list))
        have_session = False

    loc, files = code_lines(repo)
    versions = []
    for c in commits:
        if c["version"] and c["version"] not in versions:
            versions.append(c["version"])
    # 「集中打磨」：v1.4 起的全部迭代提交轮数
    fix_from_idx = None
    for i, c in enumerate(commits):
        if c["version"] == FIX_ROUNDS_FROM:
            fix_from_idx = i
            break
    # 只数带版本号递增的迭代提交（排除 docs/chore 等非版本提交）
    if fix_from_idx is not None:
        seen_v = set()
        fix_rounds = 0
        for c in commits[fix_from_idx:]:
            if c["version"] and c["version"] not in seen_v:
                seen_v.add(c["version"])
                fix_rounds += 1
    else:
        fix_rounds = 0
    fix_first_ver = commits[fix_from_idx]["version"] if fix_from_idx is not None else "-"
    last_ver = versions[-1] if versions else "-"

    extra = [
        {"label": "次代码提交", "value": f"{len(commits):,}"},
        {"label": "次工具调用", "value": f"{tool_calls:,}"},
        {"label": "个源文件", "value": f"{files}"},
    ]
    if chars > 0:
        extra.append({"label": "万字交流", "value": f"{chars / 10000:.1f}"})

    stats = {
        "version": 1,
        "updated": now.strftime("%Y-%m-%d %H:%M"),
        "source": "ColorStudio 仓库 git 历史 + 本机开发会话记录（由 scripts/gen_stats.py 生成，可复现）",
        "project": "色彩工坊 ColorStudio",
        "repo": "https://github.com/ODDSTEP/ColorStudio",
        "started_at": STARTED_AT,
        "last_version": last_ver,
        "days": days,
        "active_days": active_days,
        "code_lines": f"{loc:,}",
        "versions": len(versions),
        "fix_rounds": str(fix_rounds),
        "feedback": str(feedback),
        "tool_calls": f"{tool_calls:,}",
        "extra": extra,
        "caliber": {
            "days": f"首次需求沟通 {STARTED_AT} 至本文件 updated 时刻",
            "active_days": "有用户真实发言的自然日数（" + " / ".join(a[5:] for a in active_list) + "）",
            "code_lines": f"src/ 下 .java 源文件实测行数（wc -l 口径，不含资源与脚本；当前 {files} 个文件 {loc:,} 行）",
            "versions": f"git 提交中出现过的 versionName 数量（v1.1 → v{last_ver}，共 {len(versions)} 个；对应 versionCode 2–{commits[-1]['version_code'] or '?'}）",
            "fix_rounds": f"v{FIX_ROUNDS_FROM} 起带版本号递增的集中打磨/迭代提交数（v{fix_first_ver} → v{last_ver}，{fix_rounds} 轮）",
            "feedback": "开发会话中项目期间用户真实发言条数（已剔除系统注入、任务通知、会话摘要，按前 120 字去重）",
            "tool_calls": "开发会话中项目开始后的工具调用（function_call）次数",
            "commits": f"ColorStudio 仓库全部提交数（{len(commits)} 次）",
            "note": "数字来自可复现静态统计，不估算、不冒充真机验证；更新数据时重新运行 scripts/gen_stats.py 即可。",
        },
    }
    return stats, commits, versions


def write_changelog(commits, versions, out_dir):
    lines = []
    lines.append("# 色彩工坊 · 开发记录")
    lines.append("")
    lines.append("> 本文件由 `scripts/gen_stats.py` 根据 ColorStudio 仓库的 git 历史自动生成，"
                 "每次同步统计仓库时更新。")
    lines.append("")
    lines.append("## 版本时间线")
    lines.append("")
    lines.append("| 版本 | versionCode | 时间 | 提交 | 摘要 |")
    lines.append("| --- | :---: | --- | :---: | --- |")
    for c in commits:
        if c["version"]:
            lines.append(f"| v{c['version']} | {c['version_code']} | {c['date']} | `{c['hash']}` | {c['subject']} |")
    lines.append("")
    lines.append("## 逐次提交明细")
    lines.append("")
    for c in commits:
        head = f"### {c['date']} · {('v' + c['version']) if c['version'] else '初始化'} · `{c['hash']}`"
        lines.append(head)
        lines.append("")
        lines.append(c["subject"])
        lines.append("")
        body = c["body"].strip()
        if body:
            for b in body.splitlines():
                b = b.strip()
                if not b:
                    continue
                if b.startswith("- "):
                    lines.append(b)
                else:
                    lines.append("- " + b)
            lines.append("")
    with open(os.path.join(out_dir, "CHANGELOG.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")


def fmt_num(v):
    s = str(v)
    try:
        return f"{int(s.replace(',', '')):,}"
    except Exception:
        return s


def stats_table(stats):
    lines = []
    lines.append("| 指标 | 数值 | 口径 |")
    lines.append("| --- | ---: | --- |")
    lines.append(f"| 跨度天数 | {stats['days']} 天 | 首次需求沟通至本次同步 |")
    lines.append(f"| 实际开发天数 | {stats['active_days']} 天 | 有真实用户发言的日期数 |")
    lines.append(f"| 代码行数 | {stats['code_lines']} 行 | src/ 下 .java 源文件 wc -l |")
    lines.append(f"| 版本迭代 | {stats['versions']} 个 | v1.1 → v{stats['last_version']} |")
    lines.append(f"| 集中打磨轮次 | {stats['fix_rounds']} 轮 | v{FIX_ROUNDS_FROM} 起的迭代提交数 |")
    lines.append(f"| 需求沟通 | {stats['feedback']} 条 | 会话中真实用户发言（去重） |")
    lines.append(f"| 工具调用 | {fmt_num(stats['tool_calls'])} 次 | 会话中 function_call 次数 |")
    lines.append("")
    lines.append("数据同步时间：**" + stats["updated"] + "**")
    return "\n".join(lines)


def update_readme(stats, out_dir):
    path = os.path.join(out_dir, "README.md")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    block = "<!-- STATS:START -->\n" + stats_table(stats) + "\n<!-- STATS:END -->"
    if "<!-- STATS:START -->" in text and "<!-- STATS:END -->" in text:
        text = re.sub(r"<!-- STATS:START -->.*?<!-- STATS:END -->", block, text, flags=re.S)
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def write_index(stats, out_dir):
    cards = [
        (str(stats["days"]).replace(".0", ""), "跨度天数"),
        (str(stats["active_days"]), "实际开发天数"),
        (stats["code_lines"], "行代码"),
        (str(stats["versions"]), "个版本迭代"),
        (str(stats["fix_rounds"]), "轮集中打磨（近期）"),
        (str(stats["feedback"]), "条需求沟通"),
    ]
    card_html = "\n".join(
        f'      <div class="card"><div class="num" id="n{i}">{v}</div><div class="label" id="l{i}">{label}</div></div>'
        for i, (v, label) in enumerate(cards)
    )
    html = (PAGE_TEMPLATE.replace("{{CARDS}}", card_html)
            .replace("{{UPDATED}}", stats["updated"])
            .replace("__STATS_JSON__", json.dumps(stats, ensure_ascii=False)))
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)


def append_history(stats, out_dir):
    path = os.path.join(out_dir, "history.json")
    hist = []
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                hist = json.load(f)
        except Exception:
            hist = []
    entry = {
        "updated": stats["updated"],
        "days": stats["days"],
        "active_days": stats["active_days"],
        "code_lines": stats["code_lines"],
        "versions": stats["versions"],
        "fix_rounds": stats["fix_rounds"],
        "feedback": stats["feedback"],
        "tool_calls": stats["tool_calls"],
    }
    if hist and hist[-1].get("updated") == entry["updated"]:
        hist[-1] = entry
    else:
        hist.append(entry)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=2)
        f.write("\n")


PAGE_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>色彩工坊 · 开发数据</title>
<style>
  :root { --bg:#f2f2f3; --card:#ffffff; --blue:#1a73e8; --label:#6b6b6b; --text:#222; }
  * { box-sizing: border-box; }
  body {
    margin: 0; background:
      repeating-linear-gradient(90deg, #f4f4f5 0 7px, #ececee 7px 8px);
    font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
    color: var(--text);
  }
  .wrap { max-width: 860px; margin: 0 auto; padding: 28px 16px 40px; }
  h1 { margin: 0 0 6px; font-size: 26px; color: var(--blue); letter-spacing: 1px; }
  .sub { color: var(--label); font-size: 14px; margin-bottom: 22px; }
  .grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
  .card {
    background: var(--card); border-radius: 16px; padding: 22px 18px 18px;
    box-shadow: 0 2px 10px rgba(0,0,0,.06);
  }
  .num { color: var(--blue); font-size: 42px; font-weight: 700; line-height: 1.1; }
  .label { color: var(--label); font-size: 15px; margin-top: 10px; }
  .extra { margin-top: 22px; display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }
  .mini { background: var(--card); border-radius: 12px; padding: 14px 16px; box-shadow: 0 1px 6px rgba(0,0,0,.05); }
  .mini b { display: block; color: var(--blue); font-size: 22px; }
  .mini span { color: var(--label); font-size: 13px; }
  .foot { display: flex; justify-content: space-between; align-items: center; margin-top: 26px; color: var(--label); font-size: 14px; }
  .refresh { color: var(--blue); background: none; border: none; font-size: 15px; cursor: pointer; padding: 6px 8px; }
  .refresh:hover { text-decoration: underline; }
  details { margin-top: 26px; background: var(--card); border-radius: 12px; padding: 14px 18px; box-shadow: 0 1px 6px rgba(0,0,0,.05); }
  summary { cursor: pointer; color: var(--blue); font-size: 15px; }
  pre { white-space: pre-wrap; color: #444; font-size: 13px; line-height: 1.7; }
  @media (max-width: 520px) { .num { font-size: 34px; } }
</style>
</head>
<body>
<div class="wrap">
  <h1>这些数字背后的努力</h1>
  <div class="sub">色彩工坊 ColorStudio · 开发数据</div>
  <div class="grid">
{{CARDS}}
  </div>
  <div class="extra" id="extra"></div>
  <div class="foot">
    <span>数据已同步至 <span id="updated">{{UPDATED}}</span></span>
    <button class="refresh" onclick="load()">↻ 刷新数据</button>
  </div>
  <details>
    <summary>统计口径</summary>
    <pre id="caliber"></pre>
  </details>
</div>
<script>
const DEFAULT_STATS = __STATS_JSON__;
function render(s) {
  const cards = [
    [String(s.days).replace(/\\.0$/, ''), '跨度天数'],
    [s.active_days, '实际开发天数'],
    [s.code_lines, '行代码'],
    [s.versions, '个版本迭代'],
    [s.fix_rounds, '轮集中打磨（近期）'],
    [s.feedback, '条需求沟通']
  ];
  document.querySelectorAll('.grid .card').forEach((el, i) => {
    el.querySelector('.num').textContent = cards[i][0];
    el.querySelector('.label').textContent = cards[i][1];
  });
  const extra = document.getElementById('extra');
  extra.innerHTML = '';
  (s.extra || []).forEach(e => {
    const d = document.createElement('div');
    d.className = 'mini';
    d.innerHTML = '<b></b><span></span>';
    d.querySelector('b').textContent = e.value;
    d.querySelector('span').textContent = e.label;
    extra.appendChild(d);
  });
  document.getElementById('updated').textContent = s.updated;
  document.getElementById('caliber').textContent = Object.values(s.caliber || {}).join('\\n');
}
function load() {
  fetch('dev_stats.json?t=' + Date.now())
    .then(r => r.json())
    .then(render)
    .catch(() => render(DEFAULT_STATS));
}
render(DEFAULT_STATS);
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default="../ColorStudio", help="ColorStudio 仓库路径")
    ap.add_argument("--session", default=None, help="开发会话 jsonl 路径（可选，用于统计需求沟通/工具调用）")
    ap.add_argument("--no-session", action="store_true", help="忽略会话，会话类指标沿用上次快照")
    ap.add_argument("--out", default=".", help="统计仓库输出目录")
    args = ap.parse_args()

    repo = os.path.abspath(args.repo)
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    now = datetime.datetime.now()
    stats_path = os.path.join(out_dir, "dev_stats.json")
    old = {}
    if os.path.exists(stats_path):
        try:
            with open(stats_path, "r", encoding="utf-8") as f:
                old = json.load(f)
        except Exception:
            old = {}
    stats, commits, versions = build_stats(repo, args.session, now, prev=old,
                                           no_session=args.no_session)
    if old:
        stats["version"] = int(old.get("version", 1)) + 1
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
        f.write("\n")

    write_changelog(commits, versions, out_dir)
    update_readme(stats, out_dir)
    append_history(stats, out_dir)
    # 页面由 scripts/gen_page.py 统一渲染，避免两套页面模板并存

    print("统计已生成：")
    print(f"  跨度天数 {stats['days']} | 实际开发天数 {stats['active_days']} | 代码行数 {stats['code_lines']} | "
          f"版本迭代 {stats['versions']} | 打磨轮次 {stats['fix_rounds']} | 需求沟通 {stats['feedback']} | "
          f"工具调用 {stats['tool_calls']}")
    print(f"  -> {stats_path}")


if __name__ == "__main__":
    main()
