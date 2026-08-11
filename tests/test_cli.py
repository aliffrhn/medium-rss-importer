from pathlib import Path

from medium_rss_importer.cli import main


FIXTURE = Path(__file__).parent / "fixtures" / "feed.xml"


def test_cli_imports_saved_feed(tmp_path: Path, capsys) -> None:
    exit_code = main(
        ["--feed-file", str(FIXTURE), "--output", str(tmp_path), "--skip-images", "--limit", "1"]
    )
    assert exit_code == 0
    assert (tmp_path / "articles.json").exists()
    assert "Imported 1 article(s)" in capsys.readouterr().out

