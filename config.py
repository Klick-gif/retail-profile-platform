"""Startup settings and defaults for the local application."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.getenv('DATA_DIR', str(ROOT / 'data'))).resolve())
    source_dir: Path = ROOT / 'data'
    reference_date: str = field(default_factory=lambda: os.getenv('REFERENCE_DATE', ''))
    llm_enabled: bool = field(default_factory=lambda: os.getenv('LLM_ENABLED', 'false').lower() == 'true')
    llm_base_url: str = field(default_factory=lambda: os.getenv('LLM_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1'))
    llm_api_key: str = field(default_factory=lambda: os.getenv('LLM_API_KEY', ''), repr=False)
    llm_model: str = field(default_factory=lambda: os.getenv('LLM_MODEL', 'qwen-plus'))
    llm_max_tokens: int = field(default_factory=lambda: int(os.getenv('LLM_MAX_TOKENS', '1200')))
    llm_daily_token_budget: int = field(default_factory=lambda: int(os.getenv('LLM_DAILY_TOKEN_BUDGET', '30000')))
    llm_timeout: float = field(default_factory=lambda: float(os.getenv('LLM_TIMEOUT', '45')))

