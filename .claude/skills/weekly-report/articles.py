"""news.db の直近7日間の記事を Markdown の箇条書きで出力する。DB は読み取り専用。

--check を付けると、全記事がレポートにちょうど1回ずつ載っているかを確かめる。
"""

import argparse
import sqlite3
import sys
from contextlib import closing
from datetime import date
from pathlib import Path

# published_at の形式は出どころごとに違うので、SQLite でローカル時刻の日付に揃える
QUERY = """
SELECT source, title, url, date(COALESCE(published_at, fetched_at), 'localtime') AS day
FROM items
WHERE day BETWEEN date(:end, '-6 days') AND :end
ORDER BY day DESC, id DESC
"""


def to_line(source: str, title: str, url: str, day: str) -> str:
    title = " ".join(title.split()).replace("[", "\\[").replace("]", "\\]")
    url = url.replace("(", "%28").replace(")", "%29")
    return f"- [{title}]({url}) ({source}, {day})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/news.db")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(), help="期間の最終日")
    parser.add_argument("--check", metavar="REPORT", help="確認するレポートのパス")
    args = parser.parse_args()

    db = Path(args.db).resolve()
    if not db.is_file():
        print(f"DB がありません: {db}", file=sys.stderr)
        return 1
    with closing(sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)) as conn:
        lines = [to_line(*row) for row in conn.execute(QUERY, {"end": args.date.isoformat()})]

    if args.check is None:
        print("\n".join(lines))
        print(f"{len(lines)} 件", file=sys.stderr)
        return 0

    report = Path(args.check).read_text(encoding="utf-8").splitlines()
    wrong = [(report.count(line), line) for line in lines if report.count(line) != 1]
    for count, line in wrong:
        print(f"{count} 回: {line}")
    extra = [line for line in report if line.startswith("- [") and line not in lines]
    for line in extra:
        print(f"DB にない行: {line}")
    print(f"対象 {len(lines)} 件 / 過不足 {len(wrong)} 件 / 余分 {len(extra)} 行")
    return 1 if wrong or extra else 0


if __name__ == "__main__":
    sys.exit(main())
