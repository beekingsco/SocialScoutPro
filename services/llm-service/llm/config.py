"""
Configuration for LLM Service
"""

import os
import json
import yaml
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


@dataclass
class LLMConfig:
    """LLM service configuration"""

    # Profile
    profile: str = "mac-mini"

    # LLM settings
    mode: str = "claude-api"  # claude-api or local
    provider: str = "anthropic"  # anthropic or openai-compatible
    model: str = "claude-sonnet-4-5"
    base_url: Optional[str] = None  # For local LLM

    # API keys (from environment)
    api_key: Optional[str] = None

    # Limits
    max_tokens: int = 2000
    max_requests_per_video: int = 3
    max_clips: int = 5

    # Service settings
    service_host: str = "127.0.0.1"
    service_port: int = 8081

    # Timeouts
    request_timeout: int = 60


def load_config() -> LLMConfig:
    """Load configuration from files and environment"""

    # Determine profile
    profile = os.environ.get('HARDWARE_PROFILE', 'mac-mini')

    # Try to load from state file
    project_root = Path(__file__).parent.parent.parent.parent
    state_file = project_root / 'logs' / 'state.json'

    if state_file.exists():
        try:
            with open(state_file) as f:
                state = json.load(f)
                profile = state.get('profile', {}).get('name', profile)
        except Exception:
            pass

    # Load YAML config
    config_file = project_root / 'config' / f'{profile}.yml'
    config = LLMConfig(profile=profile)

    if config_file.exists():
        try:
            with open(config_file) as f:
                yaml_config = yaml.safe_load(f)

            if 'llm' in yaml_config:
                llm = yaml_config['llm']
                config.mode = llm.get('mode', config.mode)
                config.provider = llm.get('provider', config.provider)
                config.model = llm.get('model', config.model)
                config.base_url = llm.get('base_url')

                if 'limits' in llm:
                    limits = llm['limits']
                    config.max_tokens = limits.get('max_tokens_per_request', config.max_tokens)
                    config.max_requests_per_video = limits.get('max_requests_per_video', config.max_requests_per_video)

            if 'video' in yaml_config and 'limits' in yaml_config['video']:
                config.max_clips = yaml_config['video']['limits'].get('max_clips_per_video', config.max_clips)

        except Exception as e:
            print(f"Warning: Could not load config: {e}")

    # Environment overrides
    config.api_key = os.environ.get('ANTHROPIC_API_KEY')

    if os.environ.get('VFM_LLM_MODE'):
        config.mode = os.environ['VFM_LLM_MODE']

    if os.environ.get('VFM_LLM_MODEL'):
        config.model = os.environ['VFM_LLM_MODEL']

    if os.environ.get('VFM_LLM_BASE_URL'):
        config.base_url = os.environ['VFM_LLM_BASE_URL']

    if os.environ.get('VFM_LLM_PORT'):
        config.service_port = int(os.environ['VFM_LLM_PORT'])

    # Set provider based on mode
    if config.mode == 'local':
        config.provider = 'openai-compatible'
        if not config.base_url:
            config.base_url = 'http://localhost:8080/v1'

    return config
