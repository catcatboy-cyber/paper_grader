"""
Per-task model configuration with JSON persistence.
Stores in settings.json alongside config.py.
"""
import json, os

SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")

DEFAULT_SETTINGS = {
    "extraction": {
        "label": "试卷识别",
        "api_key": "",
        "base_url": "https://code.newcli.com/claude/v1",
        "model": "claude-opus-4-6",
    },
    "grading": {
        "label": "试卷批改",
        "api_key": "",
        "base_url": "https://code.newcli.com/claude/v1",
        "model": "claude-opus-4-6",
    },
    "generation": {
        "label": "试卷生成",
        "api_key": "",
        "base_url": "https://code.newcli.com/claude/v1",
        "model": "claude-opus-4-6",
    },
}


def load_settings() -> dict:
    """Load settings from file, merge with defaults for missing keys."""
    if os.path.exists(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
        except (json.JSONDecodeError, IOError):
            saved = {}
    else:
        saved = {}

    # Merge: saved values override defaults
    merged = {}
    for task, defaults in DEFAULT_SETTINGS.items():
        merged[task] = {**defaults, **saved.get(task, {})}

    return merged


def save_settings(data: dict) -> None:
    """Save settings to file."""
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_task_config(task: str) -> dict:
    """
    Get resolved config for a task.
    Falls back to env vars if task-specific api_key is empty.
    """
    import config as cfg

    settings = load_settings()
    task_settings = settings.get(task, DEFAULT_SETTINGS.get(task, {}))

    api_key = task_settings.get("api_key", "") or cfg.CLAUDE_API_KEY
    base_url = task_settings.get("base_url", "") or cfg.CLAUDE_BASE_URL
    model = task_settings.get("model", "") or cfg.CLAUDE_MODEL

    return {
        "provider": "openai",
        "api_key": api_key,
        "base_url": base_url,
        "model": model,
    }
