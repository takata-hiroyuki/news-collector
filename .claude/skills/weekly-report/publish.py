"""週報の HTML を一覧に追加し、origin/main から切ったブランチで PR を作る。

本体のチェックアウトは切り替えず、一時的な worktree で作業する。
--dry-run はコミットせず、差分の表示まで。
"""

import argparse
import html
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

INDEX = "weekly/index.html"


def run(*cmd: str, cwd: str | None = None) -> str:
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit(f"失敗: {' '.join(cmd)}\n{result.stderr.strip()}")
    return result.stdout.strip()


def add_to_index(index: str, date: str, report: str) -> str:
    """一覧に date の行を足す（同じ日付があれば置き換える）。新しい順に並べる。"""
    period = re.search(r'<p class="period">\s*(.*?)\s*</p>', report, re.S)[1]
    row = (f'    <li><a href="{date}.html"><strong>週報 {html.escape(date)}</strong>'
           f"<span>{period}</span></a></li>\n")
    found = re.search(r"(<ul>\n)(.*?)(  </ul>)", index, re.S)
    if not found:
        raise SystemExit(f"{INDEX} に一覧の <ul> がありません")
    rows = [r for r in found[2].splitlines(keepends=True) if f'href="{date}.html"' not in r]
    rows = sorted(rows + [row], key=lambda r: re.search(r'href="([^"]+)"', r)[1], reverse=True)
    return index[: found.start(2)] + "".join(rows) + index[found.end(2):]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("date", help="YYYY-MM-DD")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        raise SystemExit("日付は YYYY-MM-DD で指定してください")

    name = f"weekly/{args.date}.html"
    report = Path(name).read_text(encoding="utf-8")
    branch = f"weekly-report/{args.date}"
    run("git", "fetch", "-q", "origin")
    if run("git", "ls-remote", "--heads", "origin", branch) or run("git", "branch", "--list", branch):
        branch += datetime.now().strftime("-%H%M%S")

    with tempfile.TemporaryDirectory() as tmp:
        work = str(Path(tmp) / "work")
        run("git", "worktree", "add", "-q", "--detach", work, "origin/main")
        try:
            target = Path(work) / name
            target.parent.mkdir(exist_ok=True)
            target.write_text(report, encoding="utf-8")
            index = Path(work) / INDEX
            index.write_text(add_to_index(index.read_text(encoding="utf-8"), args.date, report),
                             encoding="utf-8")
            run("git", "add", "-f", name, INDEX, cwd=work)  # weekly/ は git の除外対象
            changed = run("git", "diff", "--cached", "--stat", cwd=work)
            if not changed:
                print("origin/main と同じ内容のため、PR は作りません")
                return
            print(changed)
            if args.dry_run:
                print(run("git", "diff", "--cached", "--", INDEX, cwd=work))
                return
            title = f"週報 {args.date} を追加"
            run("git", "switch", "-q", "-c", branch, cwd=work)
            run("git", "commit", "-q", "-m", title, cwd=work)
            run("git", "push", "-q", "-u", "origin", branch, cwd=work)
            body = (f"`{name}` を追加し、一覧ページからリンクします。\n\n"
                    "代表記事の要約は各筆者の主張をまとめたもので、内容は未検証です。")
            print(run("gh", "pr", "create", "--base", "main", "--head", branch,
                      "--title", title, "--body", body, cwd=work))
        finally:
            run("git", "worktree", "remove", "--force", work)
            # 本体で追跡中の HTML が変わったままだと、マージ後の git pull が止まる
            tracked = subprocess.run(["git", "ls-files", "--error-unmatch", name], capture_output=True)
            if not args.dry_run and tracked.returncode == 0:
                run("git", "restore", name)


if __name__ == "__main__":
    main()
