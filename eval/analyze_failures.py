"""Automatic Failure Case Clustering & Root-Cause Report Generator."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze failed cases across evaluation runs")
    parser.add_argument("--summary", default="eval/reports/eval_summary.json")
    parser.add_argument("--out", default="eval/reports/failure_analysis.md")
    args = parser.parse_args()

    summaries: list[dict[str, Any]] = json.loads(Path(args.summary).read_text(encoding="utf-8"))
    lines = ["# 评测失败样本归纳与归因分析", ""]

    for s in summaries:
        mode = s["mode"]
        fails = [d for d in s["details"] if not d["passed"]]
        lines.append(f"## 实验组：`{mode}`（失败 {len(fails)} / {s['total_questions']}）")
        if not fails:
            lines.append("- ✅ 全部通过，无失败样本。\n")
            continue

        reason_counter: Counter[str] = Counter()
        for f in fails:
            for r in f["reasons"]:
                reason_counter[r.split(":")[0]] += 1

        lines.append("### 失败原因分布")
        for k, v in reason_counter.most_common():
            lines.append(f"- `{k}`：{v} 题")

        lines.append("\n### 典型失败样本明细（前 10 条）")
        lines.append("| 题号 | 类别 | 体系 | 失败原因 |")
        lines.append("|---|---|---|---|")
        for f in fails[:10]:
            lines.append(f"| `{f['id']}` | {f['category']} | {f['domain']} | {', '.join(f['reasons'])} |")
        lines.append("")

    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote failure analysis report -> {args.out}")


if __name__ == "__main__":
    main()
