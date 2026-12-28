from unittest.mock import patch

import pytest

from news_collector.cli import main
from news_collector.runner import SourceResult


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[database]\npath = "from-config.db"\n[sources.zenn]\ntopic = "t"\n', encoding="utf-8")
    return str(path)


def test_partial_failure_exits_0_and_reports_on_stderr(config, capsys):
    results = [SourceResult("zenn", 3, 2, None), SourceResult("qiita", 0, 0, "ConnectError: down")]
    with patch("news_collector.cli.run", return_value=results):
        assert main(["--config", config]) == 0
    out, err = capsys.readouterr()
    assert "zenn: 取得 3 件、新規 2 件" in out
    assert "qiita: 失敗 (ConnectError: down)" in err


def test_all_failure_exits_1(config):
    with patch("news_collector.cli.run", return_value=[SourceResult("zenn", 0, 0, "x")]):
        assert main(["--config", config]) == 1


@pytest.mark.parametrize("extra, db", [([], "from-config.db"), (["--db", "o.db"], "o.db")])
def test_db_option_overrides_config(config, extra, db):
    with patch("news_collector.cli.run", return_value=[SourceResult("zenn", 0, 0, None)]) as run:
        main(["--config", config, *extra])
    assert run.call_args.args[1] == db


def test_config_error_exits_2(tmp_path, capsys):
    with patch("news_collector.cli.run") as run:
        assert main(["--config", str(tmp_path / "none.toml")]) == 2
    run.assert_not_called()
    assert "設定エラー" in capsys.readouterr().err
