def test_bd_defaults(settings):
    assert settings.TIME_ZONE == "Asia/Dhaka"
    assert settings.DEFAULT_CURRENCY == "BDT"
    assert ("bn", "বাংলা") in settings.LANGUAGES
    assert settings.EMBEDDING_DIM == 1024
    assert settings.LLM_MODEL == "deepseek-v4.1-flash"
    assert settings.EMBEDDING_PROVIDER == "api"
