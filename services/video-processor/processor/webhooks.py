"""
Webhook Client - Send notifications to OpenClaw and other services
"""

import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime
import threading
import queue
import time

logger = logging.getLogger('video-processor.webhooks')


class WebhookClient:
    """Send webhook notifications"""

    def __init__(self, config):
        self.config = config
        self.enabled = config.openclaw_enabled
        self.webhook_url = config.openclaw_webhook_url

        # Async queue for webhooks
        self.webhook_queue: queue.Queue = queue.Queue()
        self.running = True

        # Start webhook sender thread
        if self.enabled:
            self.sender_thread = threading.Thread(
                target=self._webhook_sender,
                daemon=True,
                name='webhook-sender'
            )
            self.sender_thread.start()

    def send(self, event: str, payload: Dict[str, Any]):
        """Queue a webhook notification"""
        if not self.enabled:
            return

        webhook_data = {
            'event': event,
            'timestamp': datetime.now().isoformat(),
            'payload': payload
        }

        self.webhook_queue.put(webhook_data)
        logger.debug(f"Queued webhook: {event}")

    def _webhook_sender(self):
        """Background thread to send webhooks"""
        import urllib.request
        import urllib.error

        while self.running:
            try:
                # Get webhook from queue (with timeout)
                try:
                    webhook_data = self.webhook_queue.get(timeout=1.0)
                except queue.Empty:
                    continue

                # Send webhook
                self._send_webhook(webhook_data)

            except Exception as e:
                logger.error(f"Webhook sender error: {e}")

    def _send_webhook(self, data: Dict[str, Any], retries: int = 3):
        """Send a single webhook with retries"""
        import urllib.request
        import urllib.error

        json_data = json.dumps(data).encode('utf-8')

        for attempt in range(retries):
            try:
                req = urllib.request.Request(
                    self.webhook_url,
                    data=json_data,
                    headers={
                        'Content-Type': 'application/json',
                        'X-VFM-Event': data.get('event', 'unknown')
                    }
                )

                with urllib.request.urlopen(req, timeout=10) as response:
                    if response.status == 200:
                        logger.debug(f"Webhook sent: {data.get('event')}")
                        return True

            except urllib.error.URLError as e:
                logger.warning(f"Webhook failed (attempt {attempt + 1}/{retries}): {e}")
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff

            except Exception as e:
                logger.error(f"Webhook error: {e}")
                break

        return False

    def stop(self):
        """Stop the webhook sender"""
        self.running = False
        if hasattr(self, 'sender_thread'):
            self.sender_thread.join(timeout=5)


class WebhookRegistry:
    """Registry of webhook endpoints for different events"""

    def __init__(self):
        self.endpoints: Dict[str, list] = {}

    def register(self, event: str, url: str, headers: Dict[str, str] = None):
        """Register a webhook endpoint for an event"""
        if event not in self.endpoints:
            self.endpoints[event] = []

        self.endpoints[event].append({
            'url': url,
            'headers': headers or {}
        })

    def get_endpoints(self, event: str) -> list:
        """Get all endpoints registered for an event"""
        return self.endpoints.get(event, [])

    def unregister(self, event: str, url: str):
        """Remove a webhook endpoint"""
        if event in self.endpoints:
            self.endpoints[event] = [
                ep for ep in self.endpoints[event]
                if ep['url'] != url
            ]
