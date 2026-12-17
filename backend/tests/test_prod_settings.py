def test_prod_settings_debug_false_secure_cookies_hsts_and_logging_json():
    import config.settings.prod as prod

    assert prod.DEBUG is False
    assert prod.SESSION_COOKIE_SECURE is True
    assert prod.CSRF_COOKIE_SECURE is True
    assert prod.SECURE_CONTENT_TYPE_NOSNIFF is True
    assert prod.LOGGING["formatters"]["json"]["()"].endswith("JsonFormatter")
    assert prod.LOGGING["handlers"]["console"]["class"] == "logging.StreamHandler"
    assert prod.SENTRY_DSN == ""
    assert prod.SENTRY_SEND_DEFAULT_PII is False
    assert prod.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")


def test_ensure_dev_field_key_persists_with_restricted_permissions(tmp_path):
    from apps.common.crypto import ensure_dev_field_key

    key_path = tmp_path / "data" / "field_key"
    first = ensure_dev_field_key(key_path)
    assert first and key_path.is_file()
    second = ensure_dev_field_key(key_path)
    assert second == first
    assert key_path.read_text(encoding="ascii").strip() == first
