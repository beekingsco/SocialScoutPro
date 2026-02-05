"""
Configuration loader for Video Processor
"""

import os
import yaml
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


@dataclass
class ProcessorConfig:
    """Video processor configuration"""

    # Profile
    profile: str = "mac-mini"

    # Hardware limits
    ram_limit_gb: int = 16
    max_concurrent_jobs: int = 1

    # Video settings
    max_resolution: int = 1080
    output_resolution: int = 1080
    codec: str = "h264"
    quality_preset: str = "medium"

    # FFmpeg settings
    ffmpeg_threads: int = 4
    ffmpeg_max_memory_mb: int = 2048
    hardware_accel: str = "videotoolbox"

    # Processing limits
    max_input_duration_minutes: int = 30
    max_input_size_mb: int = 2048
    max_clips_per_video: int = 5

    # Transcription
    transcription_engine: str = "whisper-cpp"
    transcription_model: str = "small"
    transcription_language: str = "en"

    # LLM settings
    llm_mode: str = "claude-api"
    llm_provider: str = "anthropic"
    llm_model: str = "claude-sonnet-4-5"
    llm_base_url: Optional[str] = None
    llm_max_tokens: int = 2000

    # Rendering
    render_mode: str = "simple"
    metal_acceleration: bool = False
    caption_font_size: int = 48
    caption_max_lines: int = 2
    caption_animation: str = "none"

    # Paths
    uploads_dir: Path = Path("data/uploads")
    processing_dir: Path = Path("data/processing")
    output_dir: Path = Path("data/output")
    database_path: Path = Path("data/database.db")

    # API settings
    api_port: int = 3000
    api_host: str = "127.0.0.1"

    # OpenClaw
    openclaw_enabled: bool = True
    openclaw_task_dir: Path = Path("openclaw/tasks/queue")
    openclaw_webhook_url: str = "http://localhost:3000/api/openclaw/webhook"


def load_config() -> ProcessorConfig:
    """Load configuration from YAML and environment"""

    # Determine profile from environment or state file
    profile = os.environ.get('HARDWARE_PROFILE', 'mac-mini')

    # Try to load from state file
    state_file = Path(__file__).parent.parent.parent.parent / 'logs' / 'state.json'
    if state_file.exists():
        import json
        with open(state_file) as f:
            state = json.load(f)
            profile = state.get('profile', {}).get('name', profile)

    # Load YAML config
    config_file = Path(__file__).parent.parent.parent.parent / 'config' / f'{profile}.yml'

    config = ProcessorConfig(profile=profile)

    if config_file.exists():
        with open(config_file) as f:
            yaml_config = yaml.safe_load(f)

        # Map YAML to config
        if 'hardware' in yaml_config:
            hw = yaml_config['hardware']
            config.ram_limit_gb = hw.get('ram_limit_gb', config.ram_limit_gb)

        if 'video' in yaml_config:
            vid = yaml_config['video']
            config.max_concurrent_jobs = vid.get('max_concurrent_jobs', config.max_concurrent_jobs)
            config.max_resolution = vid.get('max_resolution', config.max_resolution)
            config.output_resolution = vid.get('output_resolution', config.output_resolution)
            config.codec = vid.get('codec', config.codec)
            config.quality_preset = vid.get('quality_preset', config.quality_preset)

            if 'ffmpeg' in vid:
                ff = vid['ffmpeg']
                config.ffmpeg_threads = ff.get('threads', config.ffmpeg_threads)
                config.ffmpeg_max_memory_mb = ff.get('max_memory_mb', config.ffmpeg_max_memory_mb)
                config.hardware_accel = ff.get('hardware_accel', config.hardware_accel)

            if 'limits' in vid:
                lim = vid['limits']
                config.max_input_duration_minutes = lim.get('max_input_duration_minutes', config.max_input_duration_minutes)
                config.max_input_size_mb = lim.get('max_input_size_mb', config.max_input_size_mb)
                config.max_clips_per_video = lim.get('max_clips_per_video', config.max_clips_per_video)

        if 'transcription' in yaml_config:
            trans = yaml_config['transcription']
            config.transcription_engine = trans.get('engine', config.transcription_engine)
            config.transcription_model = trans.get('model', config.transcription_model)
            config.transcription_language = trans.get('language', config.transcription_language)

        if 'llm' in yaml_config:
            llm = yaml_config['llm']
            config.llm_mode = llm.get('mode', config.llm_mode)
            config.llm_provider = llm.get('provider', config.llm_provider)
            config.llm_model = llm.get('model', config.llm_model)
            config.llm_base_url = llm.get('base_url')
            if 'limits' in llm:
                config.llm_max_tokens = llm['limits'].get('max_tokens_per_request', config.llm_max_tokens)

        if 'rendering' in yaml_config:
            rend = yaml_config['rendering']
            config.render_mode = rend.get('mode', config.render_mode)
            config.metal_acceleration = rend.get('metal_acceleration', config.metal_acceleration)
            if 'captions' in rend:
                cap = rend['captions']
                config.caption_font_size = cap.get('font_size', config.caption_font_size)
                config.caption_max_lines = cap.get('max_lines', config.caption_max_lines)
                config.caption_animation = cap.get('animation', config.caption_animation)

        if 'paths' in yaml_config:
            paths = yaml_config['paths']
            config.uploads_dir = Path(paths.get('uploads', config.uploads_dir))
            config.processing_dir = Path(paths.get('processing', config.processing_dir))
            config.output_dir = Path(paths.get('output', config.output_dir))
            config.database_path = Path(paths.get('database', config.database_path))

        if 'openclaw' in yaml_config:
            oc = yaml_config['openclaw']
            config.openclaw_enabled = oc.get('enabled', config.openclaw_enabled)
            config.openclaw_task_dir = Path(oc.get('task_dir', config.openclaw_task_dir))
            config.openclaw_webhook_url = oc.get('webhook_url', config.openclaw_webhook_url)

    # Override from environment
    if os.environ.get('VFM_MAX_CONCURRENT'):
        config.max_concurrent_jobs = int(os.environ['VFM_MAX_CONCURRENT'])
    if os.environ.get('VFM_LLM_MODE'):
        config.llm_mode = os.environ['VFM_LLM_MODE']

    return config
