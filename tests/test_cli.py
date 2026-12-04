import pytest

from sd_mcp import cli, client


@pytest.fixture()
def fake_generate(monkeypatch, tmp_path):
    calls = []

    def gen(*args):
        calls.append(args)
        return b"png", args[6] if args[6] is not None else 99

    monkeypatch.setattr(client, "generate", gen)
    monkeypatch.setenv("SD_OUTPUT_DIR", str(tmp_path))
    return calls


def test_cli_passes_same_args_as_mcp_path(fake_generate, capsys):
    assert cli.main(["a fox", "-n", "blurry", "-W", "1536", "-H", "1024", "--steps", "20", "--cfg", "5", "-s", "7"]) == 0
    assert fake_generate == [("a fox", "blurry", 1536, 1024, 20, 5.0, 7, None, client.DEFAULT_STRENGTH, None, None, [])]
    assert "(seed 7)" in capsys.readouterr().out


def test_cli_defaults_come_from_client(fake_generate):
    cli.main(["a fox"])
    assert fake_generate[0][2:6] == (client.DEFAULT_SIZE, client.DEFAULT_SIZE, client.DEFAULT_STEPS, client.DEFAULT_CFG)


def test_cli_count_uses_consecutive_seeds(fake_generate):
    cli.main(["a fox", "-s", "10", "-c", "3"])
    assert [c[6] for c in fake_generate] == [10, 11, 12]


def test_cli_reports_errors_with_exit_1(monkeypatch, capsys):
    def boom(*a):
        raise client.SDError("nope")

    monkeypatch.setattr(client, "generate", boom)
    assert cli.main(["a fox"]) == 1
    assert "error: nope" in capsys.readouterr().err


def test_cli_requires_prompt_unless_status(capsys):
    with pytest.raises(SystemExit):
        cli.main([])
    assert cli.main(["--status"]) == 0
