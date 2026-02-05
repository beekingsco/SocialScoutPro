"""
Configuration for File Watcher Service
"""

import os
import json
import yaml
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


@dataclass
class WatcherConfig:
    """File watcher configuration"""

    # Profile
    profile: str = "mac-mini"

    # Watch settings
    watch_dir: Path = Path("data/uploads")
    use_fsevents: bool = True
    poll_interval: float = 2.0

    # API settings
    api_base_url: str = "http://localhost:3000"

    # OpenClaw webhook
    openclaw_enabled: bool = True
    openclaw_webhook_url: str = "http://localhost:3000/api/openclaw/webhook"

    # Processing options
    auto_process: bool = True
    move_to_processing: bool = False  # Move files to processing dir


def load_config() -> WatcherConfig:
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
    config = WatcherConfig(profile=profile)

    # Update watch_dir to be relative to project root
    config.watch_dir = project_root / 'data' / 'uploads'

    if config_file.exists():
        try:
            with open(config_file) as f:
                yaml_config = yaml.safe_load(f)

            # Parse paths
            if 'paths' in yaml_config:
                paths = yaml_config['paths']
                if 'uploads' in paths:
                    config.watch_dir = project_root / paths['uploads']

            # Parse file_watcher settings
            if 'services' in yaml_config and 'file_watcher' in yaml_config['services']:
                fw = yaml_config['services']['file_watcher']
                config.poll_interval = fw.get('poll_interval_seconds', config.poll_interval)
                config.use_fsevents = fw.get('use_fsevents', config.use_fsevents)

            # Parse API settings
            if 'services' in yaml_config and 'api_server' in yaml_config['services']:
                api = yaml_config['services']['api_server']
                host = api.get('host', '127.0.0.1')
                port = api.get('port', 3000)
                config.api_base_url = f"http://{host}:{port}"

            # Parse OpenClaw settings
            if 'openclaw' in yaml_config:
                oc = yaml_config['openclaw']
                config.openclaw_enabled = oc.get('enabled', config.openclaw_enabled)
                config.openclaw_webhook_url = oc.get('webhook_url', config.openclaw_webhook_url)

        except Exception as e:
            print(f"Warning: Could not load config file: {e}")

    # Environment overrides
    if os.environ.get('VFM_WATCH_DIR'):
        config.watch_dir = Path(os.environ['VFM_WATCH_DIR'])

    if os.environ.get('VFM_API_URL'):
        config.api_base_url = os.environ['VFM_API_URL']

    return config
