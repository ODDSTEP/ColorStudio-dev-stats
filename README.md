# 色彩工坊 · 开发数据展示源

本仓库记录「色彩工坊 ColorStudio」的开发过程：统计数字、逐版本开发记录与历史快照。

- 项目仓库：[ODDSTEP/ColorStudio](https://github.com/ODDSTEP/ColorStudio)
- 数据文件：[`dev_stats.json`](dev_stats.json)（可直接拉取，供数据页 / App 展示）
- 数据页：[`index.html`](index.html)（在线版：https://oddstep.github.io/ColorStudio-dev-stats/ ）
- 开发记录：[`CHANGELOG.md`](CHANGELOG.md)（逐版本时间线与每次提交明细）
- 历史快照：[`history.json`](history.json)（每次同步追加一条）

## 核心统计

<!-- STATS:START -->
| 指标 | 数值 | 口径 |
| --- | ---: | --- |
| 跨度天数 | 2.8 天 | 首次需求沟通至本次同步 |
| 实际开发天数 | 4 天 | 有真实用户发言的日期数 |
| 代码行数 | 2,749 行 | src/ 下 .java 源文件 wc -l |
| 版本迭代 | 12 个 | v1.1 → v2.0.2 |
| 集中打磨轮次 | 9 轮 | v1.4 起的迭代提交数 |
| 需求沟通 | 24 条 | 会话中真实用户发言（去重） |
| 工具调用 | 1,267 次 | 会话中 function_call 次数 |

数据同步时间：**2026-12-23 11:38**
<!-- STATS:END -->

## 统计口径

| 指标 | 口径 |
| --- | --- |
| 跨度天数 | 首次 ColorStudio 需求沟通（2026-12-20 17:13）至本次同步时刻 |
| 实际开发天数 | 有用户真实发言的自然日数 |
| 代码行数 | ColorStudio 仓库 `src/` 下 `.java` 源文件实测行数（`wc -l` 口径），不含资源与脚本 |
| 版本迭代 | git 提交中出现过的 `versionName` 数量（v1.1 → v2.0） |
| 集中打磨轮次 | v1.4 起带版本号递增的迭代提交数（v1.4 → v2.0 共 7 轮） |
| 需求沟通 | 开发会话中项目期间用户真实发言条数（剔除系统注入、任务通知、会话摘要，按前 120 字去重） |
| 工具调用 | 开发会话中项目开始后的工具调用（function_call）次数 |
| 代码提交 | ColorStudio 仓库全部提交数 |

所有数字来自可复现的静态统计，不估算、不冒充真机验证；每次同步 ColorStudio 时重新运行脚本即可更新。

## 如何更新

在本仓库目录下执行：

```bash
python3 scripts/gen_stats.py \
  --repo ../ColorStudio \
  --session ~/.codebuddy/projects/workspace/<session>.jsonl \
  --out .
python3 scripts/gen_page.py
```

- `--repo`：本机 ColorStudio 仓库路径（默认 `../ColorStudio`）
- `--session`：CodeBuddy 开发会话记录 JSONL（可选；不传或加 `--no-session` 时需求沟通 / 工具调用沿用上次快照，不清零）
- `gen_stats.py` 更新 `dev_stats.json`、`CHANGELOG.md`、`README.md` 统计表、`history.json`
- `gen_page.py` 按 `stats_config.json` 把已有统计渲染成 `index.html`（页面风格与 LyricForge-dev-stats 一致，不重算数字）
- GitHub Actions 每天 06:00（北京时间）自动同步主仓库并重新渲染页面，也可手动触发

## 数据格式（dev_stats.json 节选）

```json
{
  "version": 1,
  "updated": "2026-12-22 12:00",
  "days": 1.8,
  "active_days": 3,
  "code_lines": "2,7xx",
  "versions": 10,
  "fix_rounds": "7",
  "feedback": "16",
  "tool_calls": "8xx",
  "extra": [
    { "label": "次代码提交", "value": "12" }
  ],
  "caliber": { "...": "每项指标的统计口径说明" }
}
```

(raw 地址：`https://raw.githubusercontent.com/ODDSTEP/ColorStudio-dev-stats/main/dev_stats.json`)

## 相关仓库

- 主项目：[ODDSTEP/ColorStudio](https://github.com/ODDSTEP/ColorStudio)
- 风格参考项目：[ODDSTEP/SmartisanMusic-Revived](https://github.com/ODDSTEP/SmartisanMusic-Revived)
