"""
API Client - Communicate with VFM API Server
"""

import json
import logging
import urllib.request
import urllib.error
from typing import Dict, Any, Optional

logger = logging.getLogger('file-watcher.api')


class APIClient:
    """Client for VFM API Server"""

    def __init__(self, config):
        self.base_url = config.api_base_url
        self.timeout = 30

    def health_check(self) -> bool:
        """Check if API server is healthy"""
        try:
            response = self._request('GET', '/health')
            return response.get('status') == 'healthy'
        except Exception as e:
            logger.debug(f"Health check failed: {e}")
            return False

    def get_status(self) -> Dict[str, Any]:
        """Get API server status"""
        return self._request('GET', '/api/status')

    def process_video(self, video_path: str, user_id: str = None,
                     brand_id: str = None, options: Dict = None) -> Dict[str, Any]:
        """Submit video for processing"""
        payload = {
            'videoPath': video_path,
        }

        if user_id:
            payload['userId'] = user_id
        if brand_id:
            payload['brandId'] = brand_id
        if options:
            payload['options'] = options

        try:
            return self._request('POST', '/api/process-video', payload)
        except Exception as e:
            logger.error(f"Failed to submit video: {e}")
            return {'error': str(e)}

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        """Get status of a processing job"""
        return self._request('GET', f'/api/jobs/{job_id}')

    def list_jobs(self) -> Dict[str, Any]:
        """List all jobs"""
        return self._request('GET', '/api/jobs')

    def _request(self, method: str, path: str,
                 data: Dict = None) -> Dict[str, Any]:
        """Make HTTP request to API"""
        url = f"{self.base_url}{path}"

        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        body = None
        if data:
            body = json.dumps(data).encode('utf-8')

        request = urllib.request.Request(
            url,
            data=body,
            headers=headers,
            method=method
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                response_body = response.read().decode('utf-8')
                return json.loads(response_body) if response_body else {}

        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8') if e.fp else ''
            logger.error(f"HTTP {e.code}: {error_body}")
            raise RuntimeError(f"API error: {e.code}")

        except urllib.error.URLError as e:
            logger.error(f"Connection error: {e.reason}")
            raise RuntimeError(f"Connection failed: {e.reason}")


class APIClientAsync:
    """
    Async API client for non-blocking operations.
    Uses threading for simplicity (could be replaced with aiohttp).
    """

    def __init__(self, config):
        self.sync_client = APIClient(config)

    def process_video_async(self, video_path: str, callback=None, **kwargs):
        """Submit video asynchronously"""
        import threading

        def worker():
            try:
                result = self.sync_client.process_video(video_path, **kwargs)
                if callback:
                    callback(result, None)
            except Exception as e:
                if callback:
                    callback(None, e)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        return thread
