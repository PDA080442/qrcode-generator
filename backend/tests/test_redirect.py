"""Redirect contract: SSRF, password, expiry, rules, A/B, domains, and closed forms."""

from datetime import UTC, datetime

import pytest
from django.test import Client, override_settings

from apps.redirect.cache import clear_cache
from apps.redirect.dns import reset_txt, set_txt
from apps.redirect.models import HostBlock, LandingForm, QrDestination
from apps.redirect.safety import reset_resolver, set_resolver
from infrastructure.metrics import render as render_metrics
from tests.test_accounts import PASSWORD, active_user, post, sign_in

PUBLIC = "https://example.com/a"


@pytest.fixture(autouse=True)
def _resolver():
    set_resolver(lambda host: ["127.0.0.1"] if host == "rebind.example" else ["93.184.216.34"])
    clear_cache()
    yield
    reset_resolver()
    reset_txt()
    clear_cache()


def _dynamic(client, token, **extra):
    body = {"title": "Ссылка", "kind": "url", "payload": PUBLIC, "mode": "dynamic"}
    body.update(extra)
    response = post(client, "/api/v1/codes", body, token)
    assert response.status_code == 200, response.content
    return response.json()


@pytest.mark.django_db
def test_contract_defaults_and_closed_signup():
    from django.conf import settings

    assert settings.PUBLIC_SIGNUP is False
    assert settings.REDIRECT_KEY_LENGTH == 8
    assert settings.REDIRECT_STATUS == 302
    assert "0" not in settings.REDIRECT_KEY_ALPHABET
    assert settings.GEO_SOURCE == "none"
    assert settings.ACCOUNT_DELETE_DYNAMIC == "retire"
    assert (
        Client()
        .post(
            "/api/v1/auth/register",
            data={"email": "new@example.com", "password": PASSWORD},
            content_type="application/json",
        )
        .status_code
        == 403
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload",
    [
        "http://127.0.0.1/",
        "http://localhost/",
        "http://169.254.169.254/latest",
        "http://10.1.1.1/",
        "http://192.168.1.1/",
        "http://172.16.0.1/",
        "http://[::1]/",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "http://user:secret@example.com/",
        "http://metadata.google.internal/",
        "http://rebind.example/",
        "http://2130706433/",
    ],
)
def test_ssrf_targets_are_rejected(payload):
    active_user()
    client, token = sign_in()
    response = post(
        client,
        "/api/v1/codes",
        {"title": "Плохо", "kind": "url", "payload": payload, "mode": "dynamic"},
        token,
    )
    assert response.status_code == 422
    assert QrDestination.objects.count() == 0


@pytest.mark.django_db
def test_redirect_changes_target_without_a_new_key_or_an_interstitial():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    key = created["key"]
    first = Client().get(f"/r/{key}")
    assert first.status_code == 302
    assert first["Location"] == PUBLIC
    assert first["Cache-Control"] == "no-store"
    assert first.content == b""
    changed = post(
        client,
        f"/api/v1/codes/{created['id']}/destination",
        {"url": "https://example.com/b"},
        token,
    )
    assert changed.status_code == 200
    assert changed.json()["payload"] == created["payload"]
    assert Client().get(f"/r/{key}")["Location"] == "https://example.com/b"
    refused = post(
        client,
        f"/api/v1/codes/{created['id']}/destination",
        {"url": "http://127.0.0.1/"},
        token,
    )
    assert refused.status_code == 422
    assert Client().get(f"/r/{key}")["Location"] == "https://example.com/b"
    styled = client.patch(
        f"/api/v1/codes/{created['id']}",
        data='{"style": {"foreground": "#112233"}}',
        content_type="application/json",
        HTTP_X_CSRFTOKEN=token,
    )
    assert styled.status_code == 200
    assert styled.json()["payload"] == created["payload"]


@pytest.mark.django_db
@override_settings(REDIRECT_CACHE_SECONDS=0)
def test_a_private_resolution_stops_the_redirect():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    set_resolver(lambda host: ["127.0.0.1"])
    clear_cache()
    response = Client().get(f"/r/{created['key']}")
    assert response.status_code == 403
    assert "Location" not in response


@pytest.mark.django_db
def test_password_expiry_rules_and_ab():
    active_user()
    client, token = sign_in()
    locked = _dynamic(
        client,
        token,
        password="gate",
        rules=[
            {
                "kind": "device",
                "match": {"value": "ios"},
                "url": "https://example.com/ios",
            },
            {
                "kind": "language",
                "match": {"value": "de"},
                "url": "https://example.com/de",
            },
        ],
    )
    gate = Client()
    assert gate.get(f"/r/{locked['key']}").status_code == 200
    wrong = gate.post(f"/r/{locked['key']}", {"password": "nope"})
    assert wrong.status_code == 401
    opened = gate.post(f"/r/{locked['key']}", {"password": "gate"})
    assert opened.status_code == 302
    assert opened["Location"] == PUBLIC
    iphone = gate.get(f"/r/{locked['key']}", HTTP_USER_AGENT="Mozilla/5.0 (iPhone)")
    assert iphone["Location"] == "https://example.com/ios"
    german = gate.get(f"/r/{locked['key']}", HTTP_ACCEPT_LANGUAGE="de")
    assert german["Location"] == "https://example.com/de"

    timed = _dynamic(
        client,
        token,
        rules=[
            {
                "kind": "time",
                "match": {"start": "09:00", "end": "11:00"},
                "url": "https://example.com/day",
            }
        ],
    )
    fixed = datetime(2026, 6, 1, 10, 0, tzinfo=UTC)
    from apps.redirect import service

    original_now = service.timezone.now
    service.timezone.now = lambda: fixed
    try:
        assert Client().get(f"/r/{timed['key']}")["Location"] == "https://example.com/day"
    finally:
        service.timezone.now = original_now

    split = _dynamic(
        client,
        token,
        rules=[
            {"kind": "ab", "match": {"weight": 0}, "url": "https://example.com/no"},
            {"kind": "ab", "match": {"weight": 100}, "url": "https://example.com/yes"},
        ],
    )
    assert Client().get(f"/r/{split['key']}")["Location"] == "https://example.com/yes"

    ended = _dynamic(client, token, expiresAt="2020-01-01T00:00:00+00:00")
    assert Client().get(f"/r/{ended['key']}").status_code == 410


@pytest.mark.django_db
@override_settings(GEO_SOURCE="none")
def test_geo_rule_falls_through_until_a_source_is_configured():
    active_user()
    client, token = sign_in()
    created = _dynamic(
        client,
        token,
        rules=[{"kind": "geo", "match": {"value": "ru"}, "url": "https://example.com/ru"}],
    )
    assert Client().get(f"/r/{created['key']}", HTTP_X_QR_GEO="ru")["Location"] == PUBLIC
    with override_settings(GEO_SOURCE="header"):
        clear_cache()
        seen = Client().get(f"/r/{created['key']}", HTTP_X_QR_GEO="ru")
    assert seen["Location"] == "https://example.com/ru"


@pytest.mark.django_db
def test_short_link_is_separate_and_appends_utm():
    active_user()
    client, token = sign_in()
    created = post(
        client,
        "/api/v1/links",
        {"slug": "hello-link", "url": PUBLIC, "utm": {"utm_source": "qr"}},
        token,
    )
    assert created.status_code == 200
    response = Client().get("/s/hello-link")
    assert response.status_code == 302
    assert "utm_source=qr" in response["Location"]
    assert Client().get("/r/hello-link").status_code == 404


@pytest.mark.django_db
@override_settings(
    ALLOWED_HOSTS=["testserver", "prints.example.test", "cafe-menu.pages.example.test"]
)
def test_custom_domain_is_isolated_and_landings_stay_noindex():
    owner = active_user()
    client, token = sign_in()
    domain = post(
        client,
        "/api/v1/domains",
        {"hostname": "prints.example.test", "whiteLabel": True},
        token,
    )
    assert domain.status_code == 200, domain.content
    record = domain.json()["record"]
    set_txt(lambda name: [record] if name == "_qr-verify.prints.example.test" else [])
    checked = post(client, f"/api/v1/domains/{domain.json()['id']}/check", {}, token)
    assert checked.json()["status"] == "verified"
    created = _dynamic(client, token)
    assert created["payload"].startswith("https://prints.example.test/r/")
    own = Client().get(f"/r/{created['key']}", HTTP_HOST="prints.example.test")
    assert own.status_code == 302
    other = active_user("other@example.com")
    other_client, other_token = sign_in("other@example.com")
    foreign = _dynamic(other_client, other_token)
    hidden = Client().get(f"/r/{foreign['key']}", HTTP_HOST="prints.example.test")
    assert hidden.status_code == 404
    assert foreign["key"] not in hidden.content.decode()
    assert Client().get(f"/r/{foreign['key']}").status_code == 302

    landing = post(
        client,
        "/api/v1/landings",
        {
            "title": "Меню",
            "kind": "menu",
            "slug": "cafe-menu",
            "blocks": [
                {"type": "heading", "text": "Обед"},
                {"type": "menu_item", "text": "Суп", "href": PUBLIC, "price": "200"},
            ],
        },
        token,
    )
    assert landing.status_code == 200, landing.content
    published = post(
        client,
        f"/api/v1/landings/{landing.json()['id']}/publish",
        {"mode": "path"},
        token,
    )
    assert published.status_code == 200
    page = Client().get("/p/cafe-menu")
    assert page.status_code == 200
    assert page["X-Robots-Tag"] == "noindex, nofollow"
    assert "Обед" in page.content.decode()
    form = Client().post("/p/cafe-menu/form", {"name": "hidden"})
    assert form.status_code == 403
    assert form.json()["code"] == "forms_closed"
    assert LandingForm.objects.count() == 0
    with override_settings(LANDING_BASE_HOST="pages.example.test"):
        hosted = post(
            client,
            f"/api/v1/landings/{landing.json()['id']}/publish",
            {"mode": "subdomain"},
            token,
        )
        assert hosted.status_code == 200
        home = Client().get("/", HTTP_HOST="cafe-menu.pages.example.test")
    assert home.status_code == 200
    assert "Обед" in home.content.decode()
    assert owner.email
    assert other.email


@pytest.mark.django_db
@override_settings(EMBED_FRAME_PATHS=["/e/"], FRAME_ANCESTORS="https://frames.example.test")
def test_embed_can_be_framed_only_on_the_configured_prefix():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    page = Client().get(f"/e/{created['key']}")
    assert page.status_code == 200
    assert "X-Frame-Options" not in page
    assert "frame-ancestors https://frames.example.test" in page["Content-Security-Policy"]
    assert created["destination"] not in page.content.decode()


@pytest.mark.django_db
def test_blocklist_warns_without_sending_the_visitor_on():
    user = active_user()
    user.is_staff = True
    user.save(update_fields=["is_staff"])
    client, token = sign_in()
    created = _dynamic(client, token)
    report = Client().post("/report/", {"host": "example.com", "note": "подозрение"})
    assert report.status_code == 200
    blocked = post(client, "/api/v1/blocklist", {"host": "example.com"}, token)
    assert blocked.status_code == 200
    response = Client().get(f"/r/{created['key']}")
    assert response.status_code == 200
    assert "Location" not in response
    assert "блокировки" in response.content.decode()
    assert HostBlock.objects.filter(host="example.com").exists()


@pytest.mark.django_db
def test_queue_failure_still_redirects_and_a_short_profile_stays_on_302():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)

    def boom(*_args, **_kwargs):
        raise RuntimeError("down")

    from infrastructure import queue

    original = queue.queue_from_settings
    queue.queue_from_settings = lambda: type("Q", (), {"enqueue": staticmethod(boom)})()
    try:
        assert Client().get(f"/r/{created['key']}").status_code == 302
    finally:
        queue.queue_from_settings = original
    assert "redirect_queue_dropped" in render_metrics()
    for _item in range(30):
        assert Client().get(f"/r/{created['key']}").status_code == 302
    assert Client().get("/status/").status_code == 200


@pytest.mark.django_db
def test_retired_keys_are_not_reused_and_hold_is_configurable():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    key = created["key"]
    removed = post(
        client,
        "/api/v1/account/deletion",
        {"password": PASSWORD, "acknowledge": True},
        token,
    )
    assert removed.status_code == 200
    assert QrDestination.objects.get(key=key).status == "retired"
    assert Client().get(f"/r/{key}").status_code == 410
    again = active_user("again@example.com")
    next_client, next_token = sign_in("again@example.com")
    fresh = _dynamic(next_client, next_token)
    assert fresh["key"] != key
    assert again.email


@pytest.mark.django_db
@override_settings(ACCOUNT_DELETE_DYNAMIC="hold")
def test_hold_keeps_the_redirect_after_the_account_is_removed():
    active_user()
    client, token = sign_in()
    created = _dynamic(client, token)
    removed = post(
        client,
        "/api/v1/account/deletion",
        {"password": PASSWORD, "acknowledge": True},
        token,
    )
    assert removed.status_code == 200
    assert Client().get(f"/r/{created['key']}").status_code == 302
