import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RENDER = ROOT / "deploy" / "nginx" / "render-nginx.sh"


def _render(tmp_path: Path, **env: str) -> str:
    target = tmp_path / "nginx.conf"
    full_env = os.environ.copy()
    full_env.update(
        {
            "NGINX_CONF": str(target),
            "NGINX_ERROR_LOG": str(tmp_path / "error.log"),
            "NGINX_PID": str(tmp_path / "nginx.pid"),
            "NGINX_TEMP_ROOT": str(tmp_path / "temp"),
            "TLS_MODE": "off",
            "WWW_REDIRECT": "false",
            "APEX_HOST": "",
            "CLIENT_MAX_BODY_SIZE": "2m",
            "BACKEND_UPSTREAM": "127.0.0.1:8000",
            "LISTEN_PORT": "18080",
            "LISTEN_TLS_PORT": "18443",
        }
    )
    full_env.update(env)
    subprocess.run(["sh", str(RENDER)], check=True, env=full_env)
    return target.read_text(encoding="utf-8")


def test_http_config_has_no_baked_in_domain(tmp_path):
    text = _render(tmp_path)
    assert "server_name _;" in text
    assert "listen 443" not in text
    assert "location = /metrics" in text
    assert "return 404" in text
    assert "$uri" in text
    assert "$request_uri" not in text
    if shutil.which("nginx"):
        subprocess.run(["nginx", "-t", "-c", str(tmp_path / "nginx.conf")], check=True)


def test_www_redirect_uses_the_configured_host(tmp_path):
    text = _render(tmp_path, WWW_REDIRECT="true", APEX_HOST="qr.example.invalid")
    assert "server_name www.qr.example.invalid;" in text
    assert "qr.example.invalid$request_uri" in text or "://qr.example.invalid$request_uri" in text
    assert "listen 443" not in text


def test_www_redirect_without_a_host_fails(tmp_path):
    with pytest.raises(subprocess.CalledProcessError):
        _render(tmp_path, WWW_REDIRECT="true", APEX_HOST="")


def test_provided_tls_requires_certificates(tmp_path):
    with pytest.raises(subprocess.CalledProcessError):
        _render(tmp_path, TLS_MODE="provided", APEX_HOST="qr.example.invalid")
