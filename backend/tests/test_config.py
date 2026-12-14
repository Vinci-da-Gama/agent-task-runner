"""Every key has exactly one source: the repo-root .env (template: .env.example)."""

from app import config


def test_env_file_is_repo_root_dot_env():
    assert config.ENV_FILE == config.REPO_ROOT / ".env"
    # not scattered files such as backend/.env or frontend/.env.local
    assert config.ENV_FILE.parent == config.REPO_ROOT
    assert (config.REPO_ROOT / "frontend").is_dir()
    assert (config.REPO_ROOT / "backend").is_dir()


def test_env_example_lists_every_key():
    example = (config.REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    for name in (
        "ANTHROPIC_API_KEY",
        "SUPABASE_URL",
        "SUPABASE_SECRET_KEY",
        "NEXT_PUBLIC_WS_URL",
        "API_URL",
        "ALLOWED_ORIGINS",
    ):
        assert f"\n{name}=" in example, f".env.example is missing {name}"


def test_old_scattered_env_files_are_gone():
    assert not (config.REPO_ROOT / "backend" / ".env.example").exists()
    assert not (config.REPO_ROOT / "frontend" / ".env.local").exists()


def test_get_reads_from_process_env_when_present(monkeypatch):
    # CI has no .env file; secrets are injected as env vars with the same names, so this must work
    monkeypatch.setenv("ANTHROPIC_API_KEY", "  sk-test-123  ")
    assert config.anthropic_api_key() == "sk-test-123"


def test_allowed_origins_parses_comma_separated_list(monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://a.example, https://b.example ")
    assert config.allowed_origins() == ["https://a.example", "https://b.example"]
