"""
配置管理
"""
import os

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wrong_questions.db")
MAX_IMAGE_SIZE = (2048, 2048)
JPEG_QUALITY = 85
PDF_OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output_pdfs")
DEFAULT_REGENERATE_DAYS = 7

# Claude Opus 4 (vision-enabled)
CLAUDE_API_KEY = os.environ.get("CLAUDE_API_KEY", "sk-ant-oat01-xKlWuE3wFGaIseSp_NQ1WDAfRiqhVW6d_Jt2lRp1HgFCIR_KYOj3tZrwktKosUQrIplA7vJsLnH2WM-eKXJRBHeIuKpwNAA")
CLAUDE_BASE_URL = os.environ.get("CLAUDE_BASE_URL", "https://code.newcli.com/claude/v1")
CLAUDE_MODEL = "claude-opus-4-6"


def get_llm_config():
    return {
        "provider": "openai",
        "api_key": CLAUDE_API_KEY,
        "base_url": CLAUDE_BASE_URL,
        "model": CLAUDE_MODEL,
    }
