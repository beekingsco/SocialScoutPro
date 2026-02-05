"""
Video Analyzer - Extract metadata, transcribe audio, detect scenes
"""

import os
import json
import subprocess
import tempfile
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger('video-processor.analyzer')


@dataclass
class VideoMetadata:
    """Video file metadata"""
    duration: float  # seconds
    width: int
    height: int
    fps: float
    codec: str
    bitrate: int
    has_audio: bool
    audio_codec: Optional[str] = None
    file_size: int = 0


@dataclass
class Scene:
    """Detected scene in video"""
    start_time: float
    end_time: float
    score: float  # Scene change confidence
    description: Optional[str] = None


@dataclass
class TranscriptSegment:
    """Transcribed audio segment"""
    start_time: float
    end_time: float
    text: str
    confidence: float = 1.0


@dataclass
class ClipSuggestion:
    """LLM-suggested clip"""
    start_time: float
    end_time: float
    title: str
    description: str
    hook: str  # Opening hook text
    platforms: List[str] = field(default_factory=lambda: ['instagram', 'tiktok'])
    caption_text: Optional[str] = None
    priority: int = 5


@dataclass
class VideoAnalysis:
    """Complete video analysis result"""
    metadata: VideoMetadata
    scenes: List[Scene]
    transcript: List[TranscriptSegment]
    full_transcript: str = ""


class VideoAnalyzer:
    """Analyze videos for processing"""

    def __init__(self, config):
        self.config = config
        self.llm_client = None
        self._init_llm_client()

    def _init_llm_client(self):
        """Initialize LLM client based on config"""
        if self.config.llm_mode == 'claude-api':
            try:
                import anthropic
                api_key = os.environ.get('ANTHROPIC_API_KEY')
                if api_key:
                    self.llm_client = anthropic.Anthropic(api_key=api_key)
                    logger.info("Initialized Anthropic client")
                else:
                    logger.warning("ANTHROPIC_API_KEY not set - LLM features disabled")
            except ImportError:
                logger.warning("anthropic package not installed")
        elif self.config.llm_mode == 'local':
            # OpenAI-compatible client for local LLM
            try:
                import openai
                self.llm_client = openai.OpenAI(
                    base_url=self.config.llm_base_url,
                    api_key="not-needed"  # Local LLMs often don't need keys
                )
                logger.info(f"Initialized local LLM client: {self.config.llm_base_url}")
            except ImportError:
                logger.warning("openai package not installed")

    def analyze(self, video_path: str) -> VideoAnalysis:
        """Perform full video analysis"""
        video_path = Path(video_path)

        if not video_path.exists():
            raise FileNotFoundError(f"Video not found: {video_path}")

        logger.info(f"Analyzing video: {video_path}")

        # Get metadata
        metadata = self._extract_metadata(video_path)
        logger.info(f"Duration: {metadata.duration:.1f}s, Resolution: {metadata.width}x{metadata.height}")

        # Validate against limits
        max_duration = self.config.max_input_duration_minutes * 60
        if metadata.duration > max_duration:
            raise ValueError(f"Video too long: {metadata.duration:.0f}s > {max_duration}s limit")

        max_size = self.config.max_input_size_mb * 1024 * 1024
        if metadata.file_size > max_size:
            raise ValueError(f"Video too large: {metadata.file_size / 1024 / 1024:.0f}MB > {self.config.max_input_size_mb}MB limit")

        # Detect scenes
        scenes = self._detect_scenes(video_path, metadata)
        logger.info(f"Detected {len(scenes)} scenes")

        # Transcribe audio
        transcript = []
        full_transcript = ""
        if metadata.has_audio:
            transcript = self._transcribe_audio(video_path)
            full_transcript = " ".join([seg.text for seg in transcript])
            logger.info(f"Transcribed {len(transcript)} segments")

        return VideoAnalysis(
            metadata=metadata,
            scenes=scenes,
            transcript=transcript,
            full_transcript=full_transcript
        )

    def _extract_metadata(self, video_path: Path) -> VideoMetadata:
        """Extract video metadata using ffprobe"""
        cmd = [
            'ffprobe',
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            str(video_path)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            raise RuntimeError(f"ffprobe failed: {result.stderr}")

        data = json.loads(result.stdout)

        # Find video stream
        video_stream = None
        audio_stream = None

        for stream in data.get('streams', []):
            if stream.get('codec_type') == 'video' and not video_stream:
                video_stream = stream
            elif stream.get('codec_type') == 'audio' and not audio_stream:
                audio_stream = stream

        if not video_stream:
            raise ValueError("No video stream found")

        # Parse frame rate
        fps_str = video_stream.get('r_frame_rate', '30/1')
        if '/' in fps_str:
            num, den = fps_str.split('/')
            fps = float(num) / float(den) if float(den) > 0 else 30.0
        else:
            fps = float(fps_str)

        format_info = data.get('format', {})

        return VideoMetadata(
            duration=float(format_info.get('duration', 0)),
            width=int(video_stream.get('width', 0)),
            height=int(video_stream.get('height', 0)),
            fps=fps,
            codec=video_stream.get('codec_name', 'unknown'),
            bitrate=int(format_info.get('bit_rate', 0)),
            has_audio=audio_stream is not None,
            audio_codec=audio_stream.get('codec_name') if audio_stream else None,
            file_size=int(format_info.get('size', 0))
        )

    def _detect_scenes(self, video_path: Path, metadata: VideoMetadata) -> List[Scene]:
        """Detect scene changes using ffmpeg"""
        scenes = []

        # Use ffmpeg scene detection filter
        cmd = [
            'ffmpeg',
            '-i', str(video_path),
            '-vf', 'select=gt(scene\\,0.3),showinfo',
            '-f', 'null',
            '-'
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        # Parse scene change timestamps from stderr
        scene_times = [0.0]  # Start with beginning

        for line in result.stderr.split('\n'):
            if 'pts_time:' in line:
                try:
                    # Extract timestamp
                    pts_part = line.split('pts_time:')[1]
                    pts_time = float(pts_part.split()[0])
                    if pts_time > scene_times[-1] + 1.0:  # Min 1 second between scenes
                        scene_times.append(pts_time)
                except (IndexError, ValueError):
                    continue

        scene_times.append(metadata.duration)  # End with video end

        # Create Scene objects
        for i in range(len(scene_times) - 1):
            scenes.append(Scene(
                start_time=scene_times[i],
                end_time=scene_times[i + 1],
                score=0.5  # Default score
            ))

        return scenes

    def _transcribe_audio(self, video_path: Path) -> List[TranscriptSegment]:
        """Transcribe audio using whisper"""
        segments = []

        # Extract audio to temp file
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
            audio_path = tmp.name

        try:
            # Extract audio with ffmpeg
            cmd = [
                'ffmpeg',
                '-i', str(video_path),
                '-vn',  # No video
                '-acodec', 'pcm_s16le',
                '-ar', '16000',  # 16kHz for whisper
                '-ac', '1',  # Mono
                '-y',
                audio_path
            ]

            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                logger.warning(f"Audio extraction failed: {result.stderr}")
                return segments

            # Try whisper.cpp first (lightweight)
            whisper_result = self._run_whisper(audio_path)
            if whisper_result:
                segments = whisper_result

        finally:
            # Cleanup temp file
            if os.path.exists(audio_path):
                os.unlink(audio_path)

        return segments

    def _run_whisper(self, audio_path: str) -> List[TranscriptSegment]:
        """Run whisper transcription"""
        segments = []

        # Try whisper.cpp (faster, lower memory)
        whisper_cpp = os.environ.get('WHISPER_CPP_PATH', '/usr/local/bin/whisper')
        model_path = os.environ.get('WHISPER_MODEL_PATH',
                                    f'/usr/local/share/whisper/ggml-{self.config.transcription_model}.bin')

        if os.path.exists(whisper_cpp) and os.path.exists(model_path):
            cmd = [
                whisper_cpp,
                '-m', model_path,
                '-f', audio_path,
                '-ojf',  # Output JSON format
                '-l', self.config.transcription_language
            ]

            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode == 0:
                try:
                    data = json.loads(result.stdout)
                    for seg in data.get('transcription', []):
                        segments.append(TranscriptSegment(
                            start_time=seg.get('offsets', {}).get('from', 0) / 1000,
                            end_time=seg.get('offsets', {}).get('to', 0) / 1000,
                            text=seg.get('text', '').strip()
                        ))
                except json.JSONDecodeError:
                    pass

        # Fallback to Python whisper if available
        if not segments:
            try:
                import whisper
                model = whisper.load_model(self.config.transcription_model)
                result = model.transcribe(audio_path, language=self.config.transcription_language)

                for seg in result.get('segments', []):
                    segments.append(TranscriptSegment(
                        start_time=seg['start'],
                        end_time=seg['end'],
                        text=seg['text'].strip()
                    ))
            except ImportError:
                logger.warning("No whisper implementation available")
            except Exception as e:
                logger.warning(f"Whisper transcription failed: {e}")

        return segments

    def get_clip_suggestions(self, analysis: VideoAnalysis, brand_id: str = None,
                            max_clips: int = 5) -> List[ClipSuggestion]:
        """Get clip suggestions from LLM"""

        if not self.llm_client:
            # Return basic suggestions based on scenes
            return self._generate_basic_suggestions(analysis, max_clips)

        # Build prompt for LLM
        prompt = self._build_clip_prompt(analysis, brand_id, max_clips)

        try:
            if self.config.llm_mode == 'claude-api':
                return self._get_claude_suggestions(prompt, analysis)
            else:
                return self._get_openai_suggestions(prompt, analysis)
        except Exception as e:
            logger.error(f"LLM suggestion failed: {e}")
            return self._generate_basic_suggestions(analysis, max_clips)

    def _build_clip_prompt(self, analysis: VideoAnalysis, brand_id: str, max_clips: int) -> str:
        """Build prompt for LLM clip suggestions"""

        # Format scenes
        scenes_text = "\n".join([
            f"  Scene {i+1}: {s.start_time:.1f}s - {s.end_time:.1f}s ({s.end_time - s.start_time:.1f}s)"
            for i, s in enumerate(analysis.scenes[:20])  # Limit scenes in prompt
        ])

        prompt = f"""You are analyzing a vendor video for First Monday Trade Days to create social media clips.

VIDEO DETAILS:
- Duration: {analysis.metadata.duration:.1f} seconds
- Resolution: {analysis.metadata.width}x{analysis.metadata.height}

DETECTED SCENES:
{scenes_text}

TRANSCRIPT:
{analysis.full_transcript[:3000]}

TASK:
Suggest up to {max_clips} short clips (15-60 seconds each) that would work well for social media (Instagram Reels, TikTok).

For each clip, identify:
1. Start and end timestamps
2. A catchy title (under 50 chars)
3. Why this moment is engaging (the "hook")
4. Suggested caption text

Focus on:
- "Meet the maker" introductions
- Product demonstrations
- Behind-the-scenes moments
- Customer interactions
- Compelling visual moments

Respond in JSON format:
{{
  "clips": [
    {{
      "start_time": 15.0,
      "end_time": 45.0,
      "title": "Meet the Maker",
      "description": "Vendor introduces their craft",
      "hook": "Watch how this artisan creates...",
      "caption_text": "Every piece tells a story ✨",
      "platforms": ["instagram", "tiktok"],
      "priority": 8
    }}
  ]
}}"""

        return prompt

    def _get_claude_suggestions(self, prompt: str, analysis: VideoAnalysis) -> List[ClipSuggestion]:
        """Get suggestions from Claude API"""
        message = self.llm_client.messages.create(
            model=self.config.llm_model,
            max_tokens=self.config.llm_max_tokens,
            messages=[{"role": "user", "content": prompt}]
        )

        response_text = message.content[0].text
        return self._parse_clip_response(response_text, analysis)

    def _get_openai_suggestions(self, prompt: str, analysis: VideoAnalysis) -> List[ClipSuggestion]:
        """Get suggestions from OpenAI-compatible API"""
        response = self.llm_client.chat.completions.create(
            model=self.config.llm_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=self.config.llm_max_tokens
        )

        response_text = response.choices[0].message.content
        return self._parse_clip_response(response_text, analysis)

    def _parse_clip_response(self, response_text: str, analysis: VideoAnalysis) -> List[ClipSuggestion]:
        """Parse LLM response into ClipSuggestion objects"""
        suggestions = []

        # Try to extract JSON from response
        try:
            # Find JSON in response
            start = response_text.find('{')
            end = response_text.rfind('}') + 1
            if start >= 0 and end > start:
                json_str = response_text[start:end]
                data = json.loads(json_str)

                for clip in data.get('clips', []):
                    # Validate timestamps
                    start_time = float(clip.get('start_time', 0))
                    end_time = float(clip.get('end_time', 30))

                    # Clamp to video duration
                    start_time = max(0, min(start_time, analysis.metadata.duration - 1))
                    end_time = max(start_time + 5, min(end_time, analysis.metadata.duration))

                    suggestions.append(ClipSuggestion(
                        start_time=start_time,
                        end_time=end_time,
                        title=clip.get('title', 'Clip')[:50],
                        description=clip.get('description', ''),
                        hook=clip.get('hook', ''),
                        caption_text=clip.get('caption_text'),
                        platforms=clip.get('platforms', ['instagram', 'tiktok']),
                        priority=int(clip.get('priority', 5))
                    ))
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Failed to parse LLM response: {e}")

        return suggestions

    def _generate_basic_suggestions(self, analysis: VideoAnalysis, max_clips: int) -> List[ClipSuggestion]:
        """Generate basic clip suggestions from scenes (no LLM)"""
        suggestions = []

        # Sort scenes by duration (prefer longer scenes)
        sorted_scenes = sorted(analysis.scenes,
                              key=lambda s: s.end_time - s.start_time,
                              reverse=True)

        for i, scene in enumerate(sorted_scenes[:max_clips]):
            duration = scene.end_time - scene.start_time

            # Skip very short scenes
            if duration < 10:
                continue

            # Clip to max 60 seconds
            end_time = min(scene.end_time, scene.start_time + 60)

            suggestions.append(ClipSuggestion(
                start_time=scene.start_time,
                end_time=end_time,
                title=f"Highlight {i+1}",
                description=f"Scene from {scene.start_time:.0f}s to {end_time:.0f}s",
                hook="Check this out!",
                platforms=['instagram', 'tiktok'],
                priority=5
            ))

        return suggestions
