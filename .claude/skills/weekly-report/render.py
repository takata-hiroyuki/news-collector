"""weekly/YYYY-MM-DD.md と weekly/_template.html から weekly/YYYY-MM-DD.html を作る。"""

import argparse
import html
import re
import sys
from pathlib import Path

LINK = r"\[(.*)\]\((https?://[^)\s]+)\)"  # http/https 以外のリンクは載せない


def block(name: str) -> re.Pattern:
    return re.compile(rf"<!-- BEGIN {name} -->\n(.*?)<!-- END {name} -->\n", re.S)


def fill(text: str, values: dict) -> str:
    def value(m: re.Match) -> str:
        return html.escape(str(values[m[1]])) if m[1] in values else m[0]

    return re.sub(r"\{\{(\w+)\}\}", value, text)


def repeat(text: str, name: str, rows: list) -> str:
    """BEGIN〜END を rows の件数だけくり返す。row は dict か、ひな形を受け取る関数。"""

    def expand(m: re.Match) -> str:
        return "".join(r(m[1]) if callable(r) else fill(m[1], r) for r in rows)

    return block(name).sub(expand, text)


def unescape_title(title: str) -> str:
    return title.replace("\\[", "[").replace("\\]", "]")


def parse(md: str) -> dict:
    date = re.search(r"^# 週報 (\d{4}-\d{2}-\d{2})", md, re.M)[1]
    start, end, total = re.search(r"^対象期間: (\S+) 〜 (\S+) / 全 (\d+) 件", md, re.M).groups()
    sections = re.split(r"(?m)^## ", md)[1:]
    points = [line[2:] for line in sections[0].split("\n") if line.startswith("- ")]
    themes = []
    for no, section in enumerate(sections[1:], 1):
        name, count = re.match(r"(.*)（(\d+) 件）", section).groups()
        body = section.split("\n", 1)[1]
        items = [
            {"TITLE": unescape_title(t), "URL": u, "SOURCE": s, "DAY": d}
            for t, u, s, d in re.findall(rf"^- {LINK} \((\w+), ([\d-]+)\)$", body, re.M)
        ]
        if len(items) != int(count):
            sys.exit(f"{name}: 見出しは {count} 件、読めた記事は {len(items)} 件")
        featured = [
            {"TITLE": unescape_title(t), "URL": u, "TEXT": text.strip()}
            for t, u, text in re.findall(rf"^#### {LINK}\n\n(.+)$", body, re.M)
        ]
        themes.append({
            "NO": no, "THEME": name, "COUNT": count, "items": items, "featured": featured,
            "SUMMARY": body.split("###")[0].split("\n- [")[0].strip(),
        })
    if sum(len(t["items"]) for t in themes) != int(total):
        sys.exit(f"全 {total} 件と、テーマごとの合計が合いません")
    return {"DATE": date, "FROM": start, "TO": end, "TOTAL": total, "points": points, "themes": themes}


def theme_row(theme: dict):
    def render(part: str) -> str:
        out = repeat(part, "item", theme["items"])
        if theme["featured"]:
            out = repeat(out, "featured", theme["featured"])
            out = block("featured_section").sub(lambda m: m[1], out)
        else:
            out = block("featured_section").sub("", out)
        return fill(out, {k: theme[k] for k in ("NO", "THEME", "COUNT", "SUMMARY")})

    return render


def render(md: str, template: str) -> str:
    data = parse(md)
    out = re.sub(r"<!--\n  週報の雛形.*?-->\n", "", template, flags=re.S)
    out = repeat(out, "point", [{"POINT": p} for p in data["points"]])
    out = repeat(out, "toc", [{k: t[k] for k in ("NO", "THEME", "COUNT")} for t in data["themes"]])
    out = repeat(out, "theme", [theme_row(t) for t in data["themes"]])
    out = fill(out, {k: data[k] for k in ("DATE", "FROM", "TO", "TOTAL")})
    if re.search(r"<!-- (BEGIN|END) ", out):
        sys.exit("雛形の置き換えが残っています")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("date", help="YYYY-MM-DD")
    args = parser.parse_args()
    md = Path(f"weekly/{args.date}.md").read_text(encoding="utf-8")
    template = Path("weekly/_template.html").read_text(encoding="utf-8")
    out = Path(f"weekly/{args.date}.html")
    out.write_text(render(md, template), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
