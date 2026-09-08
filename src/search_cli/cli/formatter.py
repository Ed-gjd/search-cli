"""输出格式化工具"""

from __future__ import annotations

from typing import Optional

from search_cli.models import SearchResponse


def format_as_markdown(response: SearchResponse) -> str:
    """格式化为 Markdown"""
    import datetime

    lines = [
        f"# 搜索结果",
        f"*来源: {response.provider} · 耗时: {response.elapsed_ms}ms · 共 {response.total} 条*",
        "",
    ]

    for i, r in enumerate(response.results, 1):
        lines.append(f"## {i}. {r.title}")
        lines.append(f"")
        lines.append(f"[{r.url}]({r.url})")
        meta = []
        if r.published:
            meta.append(f"📅 {r.published}")
        if r.score:
            meta.append(f"⭐ {r.score:.2f}")
        if meta:
            lines.append(" | ".join(meta))
        lines.append("")
        lines.append(r.snippet)
        lines.append("")

    lines.append("---")
    lines.append(f"*由 search-cli 生成 · {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}*")
    return "\n".join(lines)


def format_as_html(response: SearchResponse) -> str:
    """格式化为 HTML"""
    items_html = ""
    for i, r in enumerate(response.results, 1):
        items_html += f"""
        <div class="result">
            <h3><a href="{r.url}" target="_blank">{i}. {r.title}</a></h3>
            <div class="meta">
                <span class="url">{r.url}</span>
                {" · <span class='date'>📅 " + r.published + "</span>" if r.published else ""}
                {" · <span class='score'>⭐ " + f"{r.score:.2f}" + "</span>" if r.score else ""}
            </div>
            <p class="snippet">{r.snippet}</p>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>搜索结果</title>
    <style>
        body {{
            font-family: -apple-system, "Segoe UI", Roboto, sans-serif;
            max-width: 800px; margin: 20px auto; padding: 0 20px;
            background: #fafafa; color: #333;
        }}
        h1 {{ color: #1a1a1a; border-bottom: 2px solid #eee; padding-bottom: 10px; }}
        .header {{ color: #666; font-size: 0.9em; margin-bottom: 20px; }}
        .result {{ margin-bottom: 24px; padding: 16px; background: #fff; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); }}
        .result h3 {{ margin: 0 0 8px 0; }}
        .result h3 a {{ color: #1a73e8; text-decoration: none; }}
        .result h3 a:hover {{ text-decoration: underline; }}
        .meta {{ font-size: 0.85em; color: #666; margin-bottom: 8px; }}
        .url {{ color: #006621; }}
        .snippet {{ margin: 0; line-height: 1.5; color: #444; }}
        .footer {{ margin-top: 30px; color: #999; font-size: 0.8em; text-align: center; }}
    </style>
</head>
<body>
    <h1>🔍 搜索结果</h1>
    <div class="header">
        来源: {response.provider} · 耗时: {response.elapsed_ms}ms · 共 {response.total} 条
    </div>
    {items_html}
    <div class="footer">由 search-cli 生成</div>
</body>
</html>"""
