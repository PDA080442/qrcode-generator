import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
CODE_ROOTS = [
    BACKEND / "apps",
    BACKEND / "config",
    BACKEND / "infrastructure",
    ROOT / "frontend" / "src",
    ROOT / "deploy",
]
BANNED_SNIPPETS = (
    "qr.nspk.ru",
    "gosuslugi.ru",
    "qr.ru",
    "qr-online",
    "qrkoder",
    "qrcod.ru",
    "yqrid",
    "tkinter",
)


def test_web_dependencies_do_not_include_tkinter():
    requirements = (BACKEND / "requirements.txt").read_text(encoding="utf-8").lower()
    package = (ROOT / "frontend" / "package.json").read_text(encoding="utf-8").lower()
    assert "tkinter" not in requirements
    assert "tkinter" not in package


def test_code_has_no_hardcoded_product_domains_or_forbidden_hosts():
    offenders = []
    for root in CODE_ROOTS:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if path.suffix not in {
                ".py",
                ".ts",
                ".tsx",
                ".js",
                ".sh",
                ".conf",
                ".template",
                ".yml",
            }:
                continue
            text = path.read_text(encoding="utf-8").lower()
            for snippet in BANNED_SNIPPETS:
                if snippet in text:
                    offenders.append(f"{path}:{snippet}")
    assert offenders == []


def test_gitignore_covers_local_artifacts():
    text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for item in ("node_modules", ".env", "__pycache__", "dist"):
        assert item in text


def _import_settings(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", "import config.settings"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _base_env() -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", ""),
        "HOME": os.environ.get("HOME", "/tmp"),
        "DJANGO_SETTINGS_MODULE": "config.settings",
        "DJANGO_SECRET_KEY": "local-dev-secret-key-not-for-prod-use",
        "DJANGO_ENV": "local",
        "DJANGO_DEBUG": "false",
        "ALLOWED_HOSTS": "localhost",
        "POSTGRES_DB": "qr",
        "POSTGRES_USER": "qr",
        "POSTGRES_PASSWORD": "qr",
        "POSTGRES_HOST": "127.0.0.1",
    }


def test_secret_and_hosts_are_required():
    missing_secret = _base_env()
    del missing_secret["DJANGO_SECRET_KEY"]
    result = _import_settings(missing_secret)
    assert result.returncode != 0
    assert "DJANGO_SECRET_KEY" in result.stderr

    missing_hosts = _base_env()
    del missing_hosts["ALLOWED_HOSTS"]
    result = _import_settings(missing_hosts)
    assert result.returncode != 0
    assert "ALLOWED_HOSTS" in result.stderr


def test_production_rejects_debug_and_a_short_secret():
    debug = _base_env()
    debug.update(
        {
            "DJANGO_ENV": "production",
            "DJANGO_DEBUG": "true",
            "DJANGO_SECRET_KEY": "p" * 40,
            "ALLOWED_HOSTS": "app.example.invalid",
        }
    )
    assert _import_settings(debug).returncode != 0

    short = _base_env()
    short.update(
        {
            "DJANGO_ENV": "production",
            "DJANGO_DEBUG": "false",
            "DJANGO_SECRET_KEY": "short",
            "ALLOWED_HOSTS": "app.example.invalid",
        }
    )
    assert _import_settings(short).returncode != 0
