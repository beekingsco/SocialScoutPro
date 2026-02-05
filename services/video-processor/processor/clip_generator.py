"""
Clip Generator - Create video clips using ffmpeg
"""

import os
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Optional
import logging

from .video_analyzer import ClipSuggestion
from .job_manager import Job

logger = logging.getLogger('video-processor.clip-generator')


class ClipGenerator:
    """Generate video clips from source video"""

    def __init__(self, config):
        self.config = config
        self.processing_dir = Path(config.processing_dir)
        self.output_dir = Path(config.output_dir)

        # Ensure directories exist
        self.processing_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def create_clip(self, job, suggestion, clip_index: int) -> Path:
        """Create a clip from source video

        Args:
            job: Job object or dict with video_path and id
            suggestion: ClipSuggestion object or dict with title, start_time, end_time
            clip_index: Index of clip being created
        """
        # Handle both object and dict for job
        if isinstance(job, dict):
            source_path = Path(job.get('video_path', job.get('videoPath', '')))
            job_id = job.get('id', 'unknown')
        else:
            source_path = Path(job.video_path)
            job_id = job.id

        # Handle both object and dict for suggestion
        if isinstance(suggestion, dict):
            title = suggestion.get('title', f'clip_{clip_index}')
            start_time = suggestion.get('start_time', 0)
            end_time = suggestion.get('end_time', 10)
        else:
            title = suggestion.title
            start_time = suggestion.start_time
            end_time = suggestion.end_time

        # Generate output filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        safe_title = self._sanitize_filename(title)
        output_filename = f"{job_id}_{clip_index:02d}_{safe_title}_{timestamp}.mp4"
        output_path = self.output_dir / output_filename

        # Calculate clip parameters
        duration = end_time - start_time

        logger.info(f"Creating clip: {start_time:.1f}s - {end_time:.1f}s ({duration:.1f}s)")

        # Build ffmpeg command
        cmd = self._build_ffmpeg_command(
            source_path=source_path,
            output_path=output_path,
            start_time=start_time,
            duration=duration,
            target_resolution=self.config.output_resolution
        )

        # Execute ffmpeg
        logger.debug(f"FFmpeg command: {' '.join(cmd)}")

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout per clip
        )

        if result.returncode != 0:
            logger.error(f"FFmpeg failed: {result.stderr}")
            raise RuntimeError(f"Failed to create clip: {result.stderr[:500]}")

        if not output_path.exists():
            raise RuntimeError(f"Output file not created: {output_path}")

        file_size = output_path.stat().st_size / 1024 / 1024
        logger.info(f"Clip created: {output_path.name} ({file_size:.1f}MB)")

        return output_path

    def _build_ffmpeg_command(self, source_path: Path, output_path: Path,
                              start_time: float, duration: float,
                              target_resolution: int) -> list:
        """Build ffmpeg command for clip creation"""

        cmd = ['ffmpeg', '-y']  # Overwrite output

        # Input seeking (fast)
        cmd.extend(['-ss', str(start_time)])
        cmd.extend(['-i', str(source_path)])
        cmd.extend(['-t', str(duration)])

        # Video filters
        filters = []

        # Scale to target resolution (maintain aspect ratio)
        filters.append(f"scale=-2:{target_resolution}")

        # Ensure even dimensions (required for h264)
        filters.append("pad=ceil(iw/2)*2:ceil(ih/2)*2")

        if filters:
            cmd.extend(['-vf', ','.join(filters)])

        # Video codec settings
        if self.config.codec == 'h265':
            cmd.extend(['-c:v', 'libx265'])
            cmd.extend(['-tag:v', 'hvc1'])  # For Apple compatibility
        else:
            cmd.extend(['-c:v', 'libx264'])

        # Hardware acceleration (macOS VideoToolbox)
        if self.config.hardware_accel == 'videotoolbox':
            # Use VideoToolbox encoder if available
            if self.config.codec == 'h265':
                cmd[cmd.index('libx265')] = 'hevc_videotoolbox'
            else:
                cmd[cmd.index('libx264')] = 'h264_videotoolbox'

        # Quality preset
        preset_map = {
            'ultrafast': 'ultrafast',
            'fast': 'fast',
            'medium': 'medium',
            'slow': 'slow',
            'veryslow': 'veryslow'
        }
        preset = preset_map.get(self.config.quality_preset, 'medium')

        # VideoToolbox doesn't use presets
        if self.config.hardware_accel != 'videotoolbox':
            cmd.extend(['-preset', preset])

        # CRF for quality (lower = better, 18-28 typical)
        cmd.extend(['-crf', '23'])

        # Audio settings
        cmd.extend(['-c:a', 'aac'])
        cmd.extend(['-b:a', '128k'])

        # Thread limiting for Mac Mini
        if self.config.ffmpeg_threads > 0:
            cmd.extend(['-threads', str(self.config.ffmpeg_threads)])

        # Output format settings
        cmd.extend(['-movflags', '+faststart'])  # Web optimization
        cmd.extend(['-pix_fmt', 'yuv420p'])  # Compatibility

        # Output path
        cmd.append(str(output_path))

        return cmd

    def _sanitize_filename(self, name: str) -> str:
        """Sanitize string for use in filename"""
        # Remove/replace problematic characters
        safe = name.lower()
        safe = safe.replace(' ', '_')
        safe = ''.join(c for c in safe if c.isalnum() or c in '_-')
        return safe[:30]  # Limit length

    def create_vertical_clip(self, job: Job, suggestion: ClipSuggestion,
                            clip_index: int) -> Path:
        """Create a vertical (9:16) clip for TikTok/Reels"""

        source_path = Path(job.video_path)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        safe_title = self._sanitize_filename(suggestion.title)
        output_filename = f"{job.id}_{clip_index:02d}_{safe_title}_vertical_{timestamp}.mp4"
        output_path = self.output_dir / output_filename

        start_time = suggestion.start_time
        duration = suggestion.end_time - suggestion.start_time

        # Build command with vertical crop/scale
        cmd = ['ffmpeg', '-y']
        cmd.extend(['-ss', str(start_time)])
        cmd.extend(['-i', str(source_path)])
        cmd.extend(['-t', str(duration)])

        # Crop to 9:16 and scale
        # This centers the crop on the video
        target_height = 1920
        target_width = 1080

        filters = [
            # Scale to height first
            f"scale=-1:{target_height}",
            # Crop to 9:16 from center
            f"crop={target_width}:{target_height}",
            # Ensure even dimensions
            "pad=ceil(iw/2)*2:ceil(ih/2)*2"
        ]

        cmd.extend(['-vf', ','.join(filters)])

        # Video codec
        if self.config.hardware_accel == 'videotoolbox':
            cmd.extend(['-c:v', 'h264_videotoolbox'])
        else:
            cmd.extend(['-c:v', 'libx264'])
            cmd.extend(['-preset', 'medium'])

        cmd.extend(['-crf', '23'])
        cmd.extend(['-c:a', 'aac', '-b:a', '128k'])
        cmd.extend(['-movflags', '+faststart'])
        cmd.extend(['-pix_fmt', 'yuv420p'])
        cmd.append(str(output_path))

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            raise RuntimeError(f"Failed to create vertical clip: {result.stderr[:500]}")

        return output_path

    def get_thumbnail(self, video_path: Path, timestamp: float = None) -> Path:
        """Extract a thumbnail from video"""

        if timestamp is None:
            timestamp = 1.0  # Default to 1 second in

        thumb_path = self.processing_dir / f"{video_path.stem}_thumb.jpg"

        cmd = [
            'ffmpeg', '-y',
            '-ss', str(timestamp),
            '-i', str(video_path),
            '-vframes', '1',
            '-q:v', '2',
            str(thumb_path)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

        if result.returncode != 0:
            raise RuntimeError(f"Failed to extract thumbnail: {result.stderr}")

        return thumb_path
