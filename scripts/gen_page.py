#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把已有 dev_stats.json / history.json / CHANGELOG.md 渲染成统一风格的开发数据展示页。

页面样式与 LyricForge-dev-stats 完全一致；项目差异全部由 stats_config.json 驱动，
不改动任何统计数字，也不重新计算统计口径。

用法：python3 scripts/gen_page.py [--config stats_config.json] [--out .]
"""
import argparse
import json
import os
import re

PAGE_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · 开发数据</title>
<style>
  :root {
    --paper:#f8f7f3; --ink:#353539; --muted:#8b8d91; --line:#e9e9e9;
    --card:#ffffff; --red:#c14352; --red2:#e64040; --blue:#4a69b3;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; color: var(--ink);
    background:
      repeating-linear-gradient(90deg, rgba(0,0,0,.012) 0 14px, rgba(0,0,0,.025) 14px 15px),
      var(--paper);
    font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
  }
  .wrap { max-width: 900px; margin: 0 auto; padding: 34px 18px 46px; }
  header { display: flex; align-items: center; gap: 16px; margin-bottom: 26px; }
  header img { width: 64px; height: 64px; object-fit: contain; }
  h1 { margin: 0 0 5px; font-size: 26px; letter-spacing: .5px; }
  .sub { color: var(--muted); font-size: 14px; }
  .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
  .card {
    background: var(--card); border-radius: 10px; padding: 20px 18px 17px;
    border: 1px solid rgba(0,0,0,.08);
    box-shadow: 0 2px 10px rgba(0,0,0,.05);
    position: relative; overflow: hidden;
  }
  .card::before {
    content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px;
    background: var(--red2);
  }
  .num { color: var(--ink); font-size: 38px; font-weight: 700; line-height: 1.1; }
  .label { color: var(--muted); font-size: 14px; margin-top: 9px; }
  .extra { margin-top: 16px; display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; }
  .mini {
    background: var(--card); border-radius: 10px; padding: 13px 15px;
    border: 1px solid rgba(0,0,0,.07); box-shadow: 0 1px 5px rgba(0,0,0,.04);
  }
  .mini b { display: block; color: var(--blue); font-size: 21px; }
  .mini span { color: var(--muted); font-size: 13px; }
  h2 { font-size: 16px; margin: 30px 0 10px; color: var(--ink); font-weight: 700; }
  section.box {
    background: var(--card); border-radius: 10px; border: 1px solid rgba(0,0,0,.08);
    box-shadow: 0 2px 10px rgba(0,0,0,.05); padding: 6px 18px 8px;
  }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 10px 4px; border-bottom: 0.67px solid var(--line); }
  tr:last-child td { border-bottom: none; }
  th { color: var(--muted); font-weight: 500; font-size: 12px; }
  td b { font-weight: 600; }
  .tag { display: inline-block; font-size: 11px; color: var(--red); background: #fbecec; padding: 1px 6px; border-radius: 3px; }
  .foot {
    display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; align-items: center;
    margin-top: 26px; color: var(--muted); font-size: 13px;
  }
  a { color: var(--blue); text-decoration: none; }
  a:hover { text-decoration: underline; }
  .refresh { color: var(--blue); background: none; border: none; font-size: 14px; cursor: pointer; padding: 4px 6px; }
  details { margin-top: 22px; background: var(--card); border-radius: 10px; padding: 12px 18px; border: 1px solid rgba(0,0,0,.08); }
  summary { cursor: pointer; color: var(--blue); font-size: 14px; }
  pre { white-space: pre-wrap; color: #555; font-size: 12.5px; line-height: 1.75; margin: 10px 0 4px; }
  .links { margin-top: 14px; font-size: 13px; color: var(--muted); }
  .links a { margin-right: 14px; }
  @media (max-width: 620px) {
    .grid { grid-template-columns: repeat(2, 1fr); }
    .num { font-size: 30px; }
    header img { width: 52px; height: 52px; }
    h1 { font-size: 22px; }
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <img src="__ICON__" alt="__ICON_ALT__">
    <div>
      <h1>这些数字背后的努力</h1>
      <div class="sub">__SUB__ · 开发数据</div>
    </div>
  </header>

  <div class="grid" id="grid">
    <div class="card"><div class="num">-</div><div class="label">跨度天数</div></div>
    <div class="card"><div class="num">-</div><div class="label">实际开发天数</div></div>
    <div class="card"><div class="num">-</div><div class="label">__CODE_LABEL__</div></div>
    <div class="card"><div class="num">-</div><div class="label">__VERSION_LABEL__</div></div>
    <div class="card"><div class="num">-</div><div class="label">__FEEDBACK_LABEL__</div></div>
    <div class="card"><div class="num">-</div><div class="label">__TOOL_CALLS_LABEL__</div></div>
  </div>

  <div class="extra" id="extra"></div>
__RELEASES_SECTION__
  <h2>历史快照</h2>
  <section class="box">
    <table>
      <thead><tr><th>同步时间</th><th>代码行数</th><th>__VERSION_SHORT__</th><th>__FEEDBACK_SHORT__</th><th>工具调用</th></tr></thead>
      <tbody id="history"></tbody>
    </table>
  </section>

  <div class="foot">
    <span>数据已同步至 <b id="updated">__UPDATED__</b></span>
    <button class="refresh" onclick="load()">↻ 刷新数据</button>
  </div>

  <div class="links">
    <a href="__REPO_URL__" target="_blank" rel="noopener">主项目 GitHub</a>
    <a href="__STATS_REPO_URL__" target="_blank" rel="noopener">数据仓库</a>
    <a href="dev_stats.json" target="_blank">dev_stats.json</a>
__CHANGELOG_LINK__  </div>

  <details>
    <summary>统计口径</summary>
    <pre id="caliber"></pre>
  </details>
</div>
<script>
const DEFAULT_STATS = __STATS_JSON__;
const DEFAULT_HISTORY = __HISTORY_JSON__;
const CARD_LABELS = __CARD_LABELS__;
const RELEASES = __RELEASES_JSON__;

function text(el, v) { el.textContent = v == null ? '' : String(v); }

function render(s, hist) {
  const grid = document.querySelectorAll('#grid .card');
  const cards = [
    [String(s.days).replace(/\.0$/, ''), CARD_LABELS[0]],
    [s.active_days, CARD_LABELS[1]],
    [s.code_lines, CARD_LABELS[2]],
    [s.versions, CARD_LABELS[3]],
    [s.feedback, CARD_LABELS[4]],
    [s.tool_calls, CARD_LABELS[5]],
  ];
  grid.forEach((el, i) => {
    text(el.querySelector('.num'), cards[i][0]);
    text(el.querySelector('.label'), cards[i][1]);
  });

  const extra = document.getElementById('extra');
  extra.innerHTML = '';
  (s.extra || []).forEach(e => {
    const d = document.createElement('div');
    d.className = 'mini';
    const b = document.createElement('b'); text(b, e.value);
    const sp = document.createElement('span'); text(sp, e.label);
    d.appendChild(b); d.appendChild(sp); extra.appendChild(d);
  });

  const rel = document.getElementById('releases');
  if (rel) {
    rel.innerHTML = '';
    (RELEASES.length ? RELEASES : (s.releases || [])).slice().reverse().forEach(r => {
      const tr = document.createElement('tr');
      const td1 = document.createElement('td'); const b = document.createElement('b'); text(b, 'v' + r.version); td1.appendChild(b);
      if ('v' + r.version === 'v' + String(s.last_version || '').replace(/^v/, '')) {
        const tag = document.createElement('span'); tag.className = 'tag'; tag.style.marginLeft = '6px'; text(tag, '当前'); td1.appendChild(tag);
      }
      const td2 = document.createElement('td'); text(td2, r.versionCode || '-');
      const td3 = document.createElement('td'); text(td3, r.date || '-');
      const td4 = document.createElement('td'); text(td4, r.note || '');
      tr.appendChild(td1); tr.appendChild(td2); tr.appendChild(td3); tr.appendChild(td4);
      rel.appendChild(tr);
    });
  }

  const hb = document.getElementById('history');
  hb.innerHTML = '';
  (hist || []).slice().reverse().slice(0, 8).forEach(h => {
    const tr = document.createElement('tr');
    [h.updated, h.code_lines, h.versions, h.feedback, h.tool_calls].forEach(v => {
      const td = document.createElement('td'); text(td, v); tr.appendChild(td);
    });
    hb.appendChild(tr);
  });

  text(document.getElementById('updated'), s.updated);
  text(document.getElementById('caliber'), Object.values(s.caliber || {}).join('\n'));
}

function load() {
  fetch('dev_stats.json?t=' + Date.now())
    .then(r => r.json())
    .then(s => {
      return fetch('history.json?t=' + Date.now()).then(r => r.json()).then(h => render(s, h));
    })
    .catch(() => render(DEFAULT_STATS, DEFAULT_HISTORY));
}

render(DEFAULT_STATS, DEFAULT_HISTORY);
</script>
</body>
</html>
"""


def parse_releases(changelog_path, last_version):
    """从 CHANGELOG.md 的版本时间线表解析交付版本；无表时返回空列表（不捏造）。"""
    if not os.path.exists(changelog_path):
        return []
    with open(changelog_path, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()
    section = False
    rows = []
    for line in lines:
        if line.startswith("## "):
            section = ("时间线" in line)
            continue
        if not section or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        if cells[0] in ("版本", "---") or cells[0].startswith("---"):
            continue
        ver = re.sub(r"^v", "", cells[0])
        if not re.match(r"^[0-9]+(\.[0-9]+)*$", ver):
            continue
        rows.append({
            "version": ver,
            "versionCode": cells[1],
            "date": cells[2],
            "note": cells[-1],
        })
    seen = set()
    unique = []
    for r in reversed(rows):
        if r["version"] in seen:
            continue
        seen.add(r["version"])
        unique.append(r)
    unique.reverse()
    return unique


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def main():
    ap = argparse.ArgumentParser(description="渲染统一风格开发数据展示页")
    ap.add_argument("--config", default="stats_config.json")
    ap.add_argument("--out", default=".")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    with open(args.config, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    with open(os.path.join(out, "dev_stats.json"), "r", encoding="utf-8") as f:
        stats = json.load(f)
    hist_path = os.path.join(out, "history.json")
    history = []
    if os.path.exists(hist_path):
        with open(hist_path, "r", encoding="utf-8") as f:
            history = json.load(f)
    releases = parse_releases(os.path.join(out, "CHANGELOG.md"), stats.get("last_version"))

    releases_section = ""
    if releases or stats.get("releases"):
        releases_section = (
            "  <h2>交付版本</h2>\n"
            "  <section class=\"box\">\n"
            "    <table>\n"
            "      <thead><tr><th>版本</th><th>versionCode</th><th>时间</th><th>说明</th></tr></thead>\n"
            "      <tbody id=\"releases\"></tbody>\n"
            "    </table>\n"
            "  </section>\n\n"
        )
    changelog_link = ("    <a href=\"CHANGELOG.md\" target=\"_blank\">开发记录</a>\n"
                      if os.path.exists(os.path.join(out, "CHANGELOG.md")) else "")

    replacements = {
        "__TITLE__": esc(cfg["project"]),
        "__ICON__": esc(cfg.get("icon", "assets/icon.png")),
        "__ICON_ALT__": esc(cfg.get("icon_alt", cfg["project"])),
        "__SUB__": esc(cfg["project"]),
        "__CODE_LABEL__": esc(cfg.get("code_label", "行代码")),
        "__VERSION_LABEL__": esc(cfg.get("version_label", "个版本迭代")),
        "__FEEDBACK_LABEL__": esc(cfg.get("feedback_label", "条需求沟通")),
        "__TOOL_CALLS_LABEL__": esc(cfg.get("tool_calls_label", "次工具调用")),
        "__VERSION_SHORT__": esc(cfg.get("version_short", "版本迭代")),
        "__FEEDBACK_SHORT__": esc(cfg.get("feedback_short", "需求沟通")),
        "__RELEASES_SECTION__": releases_section,
        "__CHANGELOG_LINK__": changelog_link,
        "__UPDATED__": esc(stats.get("updated", "-")),
        "__REPO_URL__": esc(cfg["repo_url"]),
        "__STATS_REPO_URL__": esc(cfg["stats_repo_url"]),
        "__STATS_JSON__": json.dumps(stats, ensure_ascii=False),
        "__HISTORY_JSON__": json.dumps(history, ensure_ascii=False),
        "__CARD_LABELS__": json.dumps([
            "跨度天数", "实际开发天数",
            cfg.get("code_label", "行代码"),
            cfg.get("version_label", "个版本迭代"),
            cfg.get("feedback_label", "条需求沟通"),
            cfg.get("tool_calls_label", "次工具调用"),
        ], ensure_ascii=False),
        "__RELEASES_JSON__": json.dumps(releases, ensure_ascii=False),
    }
    html = PAGE_TEMPLATE
    for k, v in replacements.items():
        html = html.replace(k, v)
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print("index.html rendered: project=%s releases=%d history=%d updated=%s"
          % (cfg["project"], len(releases), len(history), stats.get("updated")))


if __name__ == "__main__":
    main()
