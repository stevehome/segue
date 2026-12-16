import pytest

from segue import setup, theme


@pytest.fixture
def models(monkeypatch):
    """Two fake models, both missing, whose downloads are recorded."""
    got = []
    fakes = [(label, size, lambda: (False, "", ""), lambda label=label: got.append(label) or True)
             for label, size in (("face model", "about 0.2 MB"), ("speech model", "about 640 MB"))]
    monkeypatch.setattr(setup, "MODELS", fakes)
    return got


def test_yes_downloads_what_is_missing_and_states_the_size(models, capsys):
    setup.run(yes=True)
    assert models == ["face model", "speech model"]
    assert "speech model (about 640 MB)" in capsys.readouterr().out


def test_only_missing_models_are_downloaded(models, monkeypatch):
    label, size, _, fetch = setup.MODELS[0]
    monkeypatch.setattr(setup, "MODELS", [(label, size, lambda: (True, "", ""), fetch), setup.MODELS[1]])
    setup.run(yes=True)
    assert models == ["speech model"]


def test_nothing_missing_downloads_nothing(models, monkeypatch, capsys):
    monkeypatch.setattr(setup, "MODELS", [(l, s, lambda: (True, "", ""), f) for l, s, _, f in setup.MODELS])
    setup.run()
    assert models == [] and "already" in capsys.readouterr().out


def test_declining_the_question_downloads_nothing(models, monkeypatch):
    monkeypatch.setattr(setup.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(theme, "yes", lambda *a, **k: False)
    with pytest.raises(SystemExit, match="Nothing downloaded"):
        setup.run()
    assert models == []


def test_agreeing_to_the_question_downloads(models, monkeypatch):
    monkeypatch.setattr(setup.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(theme, "yes", lambda *a, **k: True)
    setup.run()
    assert len(models) == 2


def test_a_failed_download_is_reported(monkeypatch):
    def offline():
        raise OSError("no network")
    monkeypatch.setattr(setup, "MODELS", [("face model", "x", lambda: (False, "", ""), offline)])
    with pytest.raises(SystemExit, match="Couldn't download the face model: no network"):
        setup.run(yes=True)


def test_a_bad_checksum_is_reported(monkeypatch):
    monkeypatch.setattr(setup, "MODELS", [("face model", "x", lambda: (False, "", ""), lambda: False)])
    with pytest.raises(SystemExit, match="failed its checksum"):
        setup.run(yes=True)
