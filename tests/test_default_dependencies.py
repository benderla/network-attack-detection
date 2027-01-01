from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_default_install_uses_pillow_free_lock():
    assert (ROOT / "requirements.txt").read_text().strip() == "-r requirements-ci.txt"
    pins = (ROOT / "requirements-ci.txt").read_text().lower().splitlines()
    assert not any(line.strip().startswith("pillow==") for line in pins)
