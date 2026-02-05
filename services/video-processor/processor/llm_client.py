"""
LLM Client - Communicate with LLM Service HTTP API
"""

import json
import logging
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional

logger = logging.getLogger('video-processor.llm-client')


class LLMClient:
    """Client for LLM Service HTTP API"""

    def __init__(self, base_url: str = "http://localhost:8081", timeout: int = 120):
        self.base_url = base_url
        self.timeout = timeout

    def health_check(self) -> bool:
        """Check if LLM service is available"""
        try:
            response = self._request("GET", "/health")
            return response.get("status") == "healthy"
        except Exception as e:
            logger.debug(f"LLM service health check failed: {e}")
            return False

    def analyze_video(
        self,
        transcript: str,
        scenes: List[Dict],
        metadata: Dict,
        brand_info: Dict = None
    ) -> Dict[str, Any]:
        """
        Call LLM service to analyze video and get clip suggestions.

        Args:
            transcript: Full video transcript
            scenes: List of detected scenes
            metadata: Video metadata
            brand_info: Optional brand information

        Returns:
            Analysis results with clip suggestions
        """
        payload = {
            "transcript": transcript,
            "scenes": scenes,
            "metadata": metadata,
        }

        if brand_info:
            payload["brand_info"] = brand_info

        try:
            response = self._request("POST", "/analyze-video", payload)
            return response
        except Exception as e:
            logger.error(f"Video analysis request failed: {e}")
            raise

    def generate_captions(
        self,
        clip_description: str,
        brand_info: Dict = None,
        platform: str = "instagram"
    ) -> Dict[str, str]:
        """
        Generate captions for a clip.

        Args:
            clip_description: Description of the clip
            brand_info: Optional brand info
            platform: Target platform

        Returns:
            Dict with caption, hashtags, hook
        """
        payload = {
            "clip_description": clip_description,
            "platform": platform,
        }

        if brand_info:
            payload["brand_info"] = brand_info

        try:
            response = self._request("POST", "/generate-captions", payload)
            return response
        except Exception as e:
            logger.error(f"Caption generation failed: {e}")
            raise

    def suggest_timing(
        self,
        content_type: str,
        brand_info: Dict = None,
        platform: str = "instagram"
    ) -> Dict[str, Any]:
        """
        Get posting time suggestions.
        """
        payload = {
            "content_type": content_type,
            "platform": platform,
        }

        if brand_info:
            payload["brand_info"] = brand_info

        try:
            response = self._request("POST", "/suggest-timing", payload)
            return response
        except Exception as e:
            logger.error(f"Timing suggestion failed: {e}")
            raise

    def _request(
        self,
        method: str,
        path: str,
        data: Dict = None
    ) -> Dict[str, Any]:
        """Make HTTP request to LLM service"""
        url = f"{self.base_url}{path}"

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }

        body = None
        if data:
            body = json.dumps(data).encode("utf-8")

        request = urllib.request.Request(
            url,
            data=body,
            headers=headers,
            method=method
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                response_body = response.read().decode("utf-8")
                return json.loads(response_body) if response_body else {}

        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8") if e.fp else ""
            logger.error(f"LLM service HTTP {e.code}: {error_body}")
            raise RuntimeError(f"LLM service error: {e.code}")

        except urllib.error.URLError as e:
            logger.error(f"LLM service connection error: {e.reason}")
            raise RuntimeError(f"Cannot connect to LLM service: {e.reason}")
