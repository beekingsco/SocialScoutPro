"""
Caption Renderer - Add captions and brand overlays to clips
"""

import os
import json
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any
import logging

from .video_analyzer import ClipSuggestion

logger = logging.getLogger('video-processor.caption-renderer')


class CaptionRenderer:
    """Render captions and brand overlays on video clips"""

    def __init__(self, config):
        self.config = config
        self.processing_dir = Path(config.processing_dir)

        # Default font settings
        self.default_font = '/System/Library/Fonts/Helvetica.ttc'
        self.default_font_size = config.caption_font_size
        self.default_font_color = 'white'
        self.default_outline_color = 'black'
        self.default_outline_width = 2

        # Brand cache
        self.brand_cache: Dict[str, Dict] = {}

    def render_captions(self, clip_path: Path, suggestion,
                       brand_id: str = None) -> Path:
        """Add captions to a clip

        Args:
            clip_path: Path to the clip file
            suggestion: ClipSuggestion object or dict with caption_text/hook
            brand_id: Optional brand ID for styling
        """
        clip_path = Path(clip_path)

        if not clip_path.exists():
            raise FileNotFoundError(f"Clip not found: {clip_path}")

        # Get brand styling if available
        brand_style = self._get_brand_style(brand_id) if brand_id else {}

        # Determine caption text - handle both object and dict
        if isinstance(suggestion, dict):
            caption_text = suggestion.get('caption_text') or suggestion.get('hook') or suggestion.get('title', '')
        else:
            caption_text = suggestion.caption_text or suggestion.hook

        if not caption_text:
            logger.info("No caption text provided, skipping captions")
            return clip_path

        # Generate output path
        output_path = clip_path.with_suffix('.captioned.mp4')

        # Build ffmpeg command with text overlay
        cmd = self._build_caption_command(
            input_path=clip_path,
            output_path=output_path,
            caption_text=caption_text,
            brand_style=brand_style
        )

        logger.info(f"Adding captions to {clip_path.name}")
        logger.debug(f"Caption text: {caption_text[:50]}...")

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode != 0:
            logger.error(f"Caption rendering failed: {result.stderr}")
            # Return original clip on failure
            return clip_path

        # Replace original with captioned version
        if output_path.exists():
            clip_path.unlink()
            output_path.rename(clip_path)
            logger.info(f"Captions added to {clip_path.name}")

        return clip_path

    def _build_caption_command(self, input_path: Path, output_path: Path,
                               caption_text: str, brand_style: Dict) -> list:
        """Build ffmpeg command for caption overlay"""

        # Get styling parameters
        font = brand_style.get('font', self.default_font)
        font_size = brand_style.get('font_size', self.default_font_size)
        font_color = brand_style.get('font_color', self.default_font_color)
        outline_color = brand_style.get('outline_color', self.default_outline_color)
        outline_width = brand_style.get('outline_width', self.default_outline_width)

        # Position (bottom center with padding)
        x_pos = "(w-text_w)/2"
        y_pos = "h-th-50"  # 50 pixels from bottom

        # Escape special characters for ffmpeg
        safe_text = self._escape_text(caption_text)

        # Word wrap for long text
        if len(caption_text) > 40:
            # Simple word wrap
            words = caption_text.split()
            mid = len(words) // 2
            line1 = ' '.join(words[:mid])
            line2 = ' '.join(words[mid:])
            safe_text = self._escape_text(f"{line1}\\n{line2}")

        # Build drawtext filter
        if self.config.render_mode == 'simple':
            # Simple text overlay (low memory)
            drawtext = (
                f"drawtext="
                f"text='{safe_text}':"
                f"fontfile='{font}':"
                f"fontsize={font_size}:"
                f"fontcolor={font_color}:"
                f"borderw={outline_width}:"
                f"bordercolor={outline_color}:"
                f"x={x_pos}:y={y_pos}"
            )
        else:
            # Advanced with box background
            drawtext = (
                f"drawtext="
                f"text='{safe_text}':"
                f"fontfile='{font}':"
                f"fontsize={font_size}:"
                f"fontcolor={font_color}:"
                f"borderw={outline_width}:"
                f"bordercolor={outline_color}:"
                f"box=1:"
                f"boxcolor=black@0.5:"
                f"boxborderw=10:"
                f"x={x_pos}:y={y_pos}"
            )

        cmd = [
            'ffmpeg', '-y',
            '-i', str(input_path),
            '-vf', drawtext,
            '-c:v', 'libx264' if self.config.codec == 'h264' else 'libx265',
            '-preset', 'fast',
            '-crf', '23',
            '-c:a', 'copy',
            '-movflags', '+faststart',
            str(output_path)
        ]

        return cmd

    def _escape_text(self, text: str) -> str:
        """Escape text for ffmpeg drawtext filter"""
        # Escape special characters
        text = text.replace("\\", "\\\\")
        text = text.replace("'", "\\'")
        text = text.replace(":", "\\:")
        text = text.replace("%", "\\%")
        return text

    def _get_brand_style(self, brand_id: str) -> Dict[str, Any]:
        """Get brand styling from database or cache"""

        if brand_id in self.brand_cache:
            return self.brand_cache[brand_id]

        # Try to load from database
        # For now, return defaults - would be implemented with actual DB
        brand_style = {
            'font': self.default_font,
            'font_size': self.default_font_size,
            'font_color': self.default_font_color,
            'outline_color': self.default_outline_color,
            'outline_width': self.default_outline_width,
            'primary_color': '#FF6B35',  # First Monday orange
            'secondary_color': '#FFFFFF'
        }

        self.brand_cache[brand_id] = brand_style
        return brand_style

    def add_logo_overlay(self, clip_path: Path, logo_path: Path,
                        position: str = 'bottom_right',
                        opacity: float = 0.8) -> Path:
        """Add logo overlay to clip"""

        clip_path = Path(clip_path)
        logo_path = Path(logo_path)

        if not logo_path.exists():
            logger.warning(f"Logo not found: {logo_path}")
            return clip_path

        output_path = clip_path.with_suffix('.logo.mp4')

        # Position mapping
        positions = {
            'top_left': '10:10',
            'top_right': 'W-w-10:10',
            'bottom_left': '10:H-h-10',
            'bottom_right': 'W-w-10:H-h-10',
            'center': '(W-w)/2:(H-h)/2'
        }

        pos = positions.get(position, positions['bottom_right'])

        # Build overlay filter
        overlay_filter = (
            f"[1:v]format=rgba,colorchannelmixer=aa={opacity}[logo];"
            f"[0:v][logo]overlay={pos}"
        )

        cmd = [
            'ffmpeg', '-y',
            '-i', str(clip_path),
            '-i', str(logo_path),
            '-filter_complex', overlay_filter,
            '-c:v', 'libx264',
            '-preset', 'fast',
            '-crf', '23',
            '-c:a', 'copy',
            '-movflags', '+faststart',
            str(output_path)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        if result.returncode != 0:
            logger.error(f"Logo overlay failed: {result.stderr}")
            return clip_path

        # Replace original
        if output_path.exists():
            clip_path.unlink()
            output_path.rename(clip_path)

        return clip_path

    def add_text_intro(self, clip_path: Path, intro_text: str,
                      duration: float = 2.0) -> Path:
        """Add text intro/title card to beginning of clip"""

        clip_path = Path(clip_path)
        output_path = clip_path.with_suffix('.intro.mp4')

        # Create title card video
        title_card_path = self.processing_dir / f"title_{clip_path.stem}.mp4"

        safe_text = self._escape_text(intro_text)

        # Generate title card
        title_cmd = [
            'ffmpeg', '-y',
            '-f', 'lavfi',
            '-i', f'color=black:s=1080x1920:d={duration}',
            '-vf', (
                f"drawtext=text='{safe_text}':"
                f"fontfile='{self.default_font}':"
                f"fontsize=72:"
                f"fontcolor=white:"
                f"x=(w-text_w)/2:y=(h-text_h)/2"
            ),
            '-c:v', 'libx264',
            '-pix_fmt', 'yuv420p',
            str(title_card_path)
        ]

        result = subprocess.run(title_cmd, capture_output=True, text=True, timeout=30)

        if result.returncode != 0:
            logger.error(f"Title card creation failed: {result.stderr}")
            return clip_path

        # Concatenate title card with clip
        concat_list = self.processing_dir / f"concat_{clip_path.stem}.txt"
        with open(concat_list, 'w') as f:
            f.write(f"file '{title_card_path}'\n")
            f.write(f"file '{clip_path}'\n")

        concat_cmd = [
            'ffmpeg', '-y',
            '-f', 'concat',
            '-safe', '0',
            '-i', str(concat_list),
            '-c', 'copy',
            str(output_path)
        ]

        result = subprocess.run(concat_cmd, capture_output=True, text=True, timeout=60)

        # Cleanup
        title_card_path.unlink(missing_ok=True)
        concat_list.unlink(missing_ok=True)

        if result.returncode != 0:
            logger.error(f"Concatenation failed: {result.stderr}")
            return clip_path

        # Replace original
        if output_path.exists():
            clip_path.unlink()
            output_path.rename(clip_path)

        return clip_path
