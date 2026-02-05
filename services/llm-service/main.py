#!/usr/bin/env python3
"""
Visit First Monday - LLM Service
Unified interface for Claude API and local LLM (Kimi2.5)
"""

import os
import sys
import json
import signal
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
from http.server import HTTPServer, BaseHTTPRequestHandler
import threading

# Add parent directory for shared modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from llm.config import LLMConfig, load_config
from llm.providers import get_provider, LLMProvider
from llm.prompts import PromptTemplates
from llm.trend_analyzer import TrendAnalyzer

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/llm-service.log')
    ]
)
logger = logging.getLogger('llm-service')


class LLMService:
    """Main LLM service - provides unified interface to different LLM backends"""

    def __init__(self, config: LLMConfig):
        self.config = config
        self.provider: Optional[LLMProvider] = None
        self.prompts = PromptTemplates()
        self.trend_analyzer = TrendAnalyzer()

        # Initialize provider
        self._init_provider()

        # Request stats
        self.stats = {
            'requests': 0,
            'tokens_used': 0,
            'errors': 0,
            'started_at': datetime.now().isoformat()
        }

        logger.info(f"LLM Service initialized - Mode: {config.mode}")
        logger.info(f"Provider: {config.provider}, Model: {config.model}")

    def _init_provider(self):
        """Initialize the LLM provider based on config"""
        try:
            self.provider = get_provider(self.config)
            logger.info(f"Provider initialized: {self.config.provider}")
        except Exception as e:
            logger.error(f"Failed to initialize provider: {e}")
            raise

    def analyze_video(self, transcript: str, scenes: List[Dict],
                     metadata: Dict, brand_info: Dict = None) -> Dict[str, Any]:
        """
        Analyze video content and suggest clips.

        Args:
            transcript: Full video transcript
            scenes: List of detected scenes with timestamps
            metadata: Video metadata (duration, resolution, etc.)
            brand_info: Optional brand information for personalization

        Returns:
            Analysis results with clip suggestions
        """
        self.stats['requests'] += 1

        # Build prompt
        prompt = self.prompts.video_analysis(
            transcript=transcript,
            scenes=scenes,
            metadata=metadata,
            brand_info=brand_info,
            max_clips=self.config.max_clips
        )

        try:
            response = self.provider.complete(
                prompt=prompt,
                max_tokens=self.config.max_tokens,
                temperature=0.7
            )

            self.stats['tokens_used'] += response.get('usage', {}).get('total_tokens', 0)

            # Parse response
            return self._parse_analysis_response(response['content'])

        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Video analysis failed: {e}")
            raise

    def generate_captions(self, clip_description: str, brand_info: Dict = None,
                         platform: str = 'instagram') -> Dict[str, str]:
        """
        Generate captions and hashtags for a clip.

        Args:
            clip_description: Description of the clip content
            brand_info: Brand styling information
            platform: Target platform (instagram, tiktok, facebook)

        Returns:
            Dict with caption, hashtags, and hook text
        """
        self.stats['requests'] += 1

        # Get current trends
        trends = self.trend_analyzer.get_relevant_trends(platform)

        prompt = self.prompts.caption_generation(
            clip_description=clip_description,
            brand_info=brand_info,
            platform=platform,
            trends=trends
        )

        try:
            response = self.provider.complete(
                prompt=prompt,
                max_tokens=500,
                temperature=0.8
            )

            self.stats['tokens_used'] += response.get('usage', {}).get('total_tokens', 0)

            return self._parse_caption_response(response['content'])

        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Caption generation failed: {e}")
            raise

    def suggest_post_timing(self, content_type: str, brand_info: Dict = None,
                           platform: str = 'instagram') -> Dict[str, Any]:
        """
        Suggest optimal posting times based on content and trends.

        Args:
            content_type: Type of content (product, behind-scenes, testimonial)
            brand_info: Brand information
            platform: Target platform

        Returns:
            Posting time suggestions with reasoning
        """
        self.stats['requests'] += 1

        # Get upcoming events/trends
        upcoming = self.trend_analyzer.get_upcoming_events()

        prompt = self.prompts.posting_schedule(
            content_type=content_type,
            brand_info=brand_info,
            platform=platform,
            upcoming_events=upcoming
        )

        try:
            response = self.provider.complete(
                prompt=prompt,
                max_tokens=400,
                temperature=0.6
            )

            self.stats['tokens_used'] += response.get('usage', {}).get('total_tokens', 0)

            return self._parse_timing_response(response['content'])

        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Timing suggestion failed: {e}")
            raise

    def chat(self, message: str, context: List[Dict] = None) -> str:
        """
        General chat completion for custom queries.

        Args:
            message: User message
            context: Optional conversation history

        Returns:
            LLM response text
        """
        self.stats['requests'] += 1

        try:
            response = self.provider.complete(
                prompt=message,
                max_tokens=self.config.max_tokens,
                temperature=0.7,
                context=context
            )

            self.stats['tokens_used'] += response.get('usage', {}).get('total_tokens', 0)

            return response['content']

        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Chat completion failed: {e}")
            raise

    def _parse_analysis_response(self, content: str) -> Dict[str, Any]:
        """Parse video analysis response"""
        try:
            # Try to extract JSON
            start = content.find('{')
            end = content.rfind('}') + 1

            if start >= 0 and end > start:
                return json.loads(content[start:end])

            # Fallback: return as-is
            return {'raw_response': content, 'clips': []}

        except json.JSONDecodeError:
            return {'raw_response': content, 'clips': []}

    def _parse_caption_response(self, content: str) -> Dict[str, str]:
        """Parse caption generation response"""
        try:
            start = content.find('{')
            end = content.rfind('}') + 1

            if start >= 0 and end > start:
                return json.loads(content[start:end])

            # Fallback: treat whole response as caption
            return {
                'caption': content.strip(),
                'hashtags': '',
                'hook': ''
            }

        except json.JSONDecodeError:
            return {
                'caption': content.strip(),
                'hashtags': '',
                'hook': ''
            }

    def _parse_timing_response(self, content: str) -> Dict[str, Any]:
        """Parse posting timing response"""
        try:
            start = content.find('{')
            end = content.rfind('}') + 1

            if start >= 0 and end > start:
                return json.loads(content[start:end])

            return {'raw_response': content}

        except json.JSONDecodeError:
            return {'raw_response': content}

    def get_stats(self) -> Dict[str, Any]:
        """Get service statistics"""
        return {
            **self.stats,
            'provider': self.config.provider,
            'model': self.config.model,
            'mode': self.config.mode
        }

    def health_check(self) -> Dict[str, Any]:
        """Check service health"""
        try:
            # Simple completion test
            response = self.provider.complete(
                prompt="Respond with just the word 'healthy'",
                max_tokens=10,
                temperature=0
            )

            return {
                'status': 'healthy',
                'provider': self.config.provider,
                'model': self.config.model,
                'response_ok': 'healthy' in response['content'].lower()
            }

        except Exception as e:
            return {
                'status': 'unhealthy',
                'error': str(e),
                'provider': self.config.provider
            }


class LLMServiceHTTPHandler(BaseHTTPRequestHandler):
    """HTTP handler for LLM service API"""

    service: LLMService = None  # Set by server

    def log_message(self, format, *args):
        """Override to use our logger"""
        logger.debug(f"HTTP: {args[0]}")

    def _send_json(self, data: Dict, status: int = 200):
        """Send JSON response"""
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _read_json(self) -> Dict:
        """Read JSON from request body"""
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        return json.loads(body) if body else {}

    def do_GET(self):
        """Handle GET requests"""
        if self.path == '/health':
            result = self.service.health_check()
            self._send_json(result)

        elif self.path == '/stats':
            self._send_json(self.service.get_stats())

        else:
            self._send_json({'error': 'Not found'}, 404)

    def do_POST(self):
        """Handle POST requests"""
        try:
            data = self._read_json()

            if self.path == '/analyze-video':
                result = self.service.analyze_video(
                    transcript=data.get('transcript', ''),
                    scenes=data.get('scenes', []),
                    metadata=data.get('metadata', {}),
                    brand_info=data.get('brand_info')
                )
                self._send_json(result)

            elif self.path == '/generate-captions':
                result = self.service.generate_captions(
                    clip_description=data.get('clip_description', ''),
                    brand_info=data.get('brand_info'),
                    platform=data.get('platform', 'instagram')
                )
                self._send_json(result)

            elif self.path == '/suggest-timing':
                result = self.service.suggest_post_timing(
                    content_type=data.get('content_type', 'general'),
                    brand_info=data.get('brand_info'),
                    platform=data.get('platform', 'instagram')
                )
                self._send_json(result)

            elif self.path == '/chat':
                result = self.service.chat(
                    message=data.get('message', ''),
                    context=data.get('context')
                )
                self._send_json({'response': result})

            else:
                self._send_json({'error': 'Not found'}, 404)

        except Exception as e:
            logger.error(f"Request error: {e}")
            self._send_json({'error': str(e)}, 500)


def run_server(service: LLMService, host: str = '127.0.0.1', port: int = 8081):
    """Run the HTTP server"""
    LLMServiceHTTPHandler.service = service

    server = HTTPServer((host, port), LLMServiceHTTPHandler)
    logger.info(f"LLM Service HTTP server running on {host}:{port}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()


def main():
    """Main entry point"""
    print("""
    ╔═══════════════════════════════════════════════╗
    ║   Visit First Monday - LLM Service            ║
    ╚═══════════════════════════════════════════════╝
    """)

    # Ensure logs directory exists
    Path('logs').mkdir(exist_ok=True)

    # Load configuration
    config = load_config()

    print(f"  Mode: {config.mode}")
    print(f"  Provider: {config.provider}")
    print(f"  Model: {config.model}")
    print()

    # Create service
    try:
        service = LLMService(config)
    except Exception as e:
        logger.error(f"Failed to initialize service: {e}")
        print(f"\nError: {e}")
        print("\nFor Claude API mode, set ANTHROPIC_API_KEY environment variable")
        print("For local mode, ensure Kimi2.5 is running at http://localhost:8080/v1")
        sys.exit(1)

    # Setup signal handler
    def signal_handler(signum, frame):
        logger.info("Shutdown signal received")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Run server
    run_server(service, host=config.service_host, port=config.service_port)


if __name__ == '__main__':
    main()
