"""
Webhook Notifier - Send notifications to OpenClaw
"""

import json
import logging
import threading
import queue
import time
import urllib.request
import urllib.error
from datetime import datetime
from typing import Dict, Any

logger = logging.getLogger('file-watcher.webhook')


class WebhookNotifier:
    """Send webhook notifications to OpenClaw and other endpoints"""

    def __init__(self, config):
        self.enabled = config.openclaw_enabled
        self.webhook_url = config.openclaw_webhook_url
        self.retry_count = 3
        self.retry_delay = 2

        # Async queue
        self._queue: queue.Queue = queue.Queue()
        self._running = True

        # Start sender thread
        if self.enabled:
            self._thread = threading.Thread(
                target=self._sender_loop,
                daemon=True,
                name='webhook-sender'
            )
            self._thread.start()

    def notify(self, event: str, payload: Dict[str, Any]):
        """Queue a notification"""
        if not self.enabled:
            return

        notification = {
            'event': event,
            'timestamp': datetime.now().isoformat(),
            'source': 'file-watcher',
            'payload': payload
        }

        self._queue.put(notification)
        logger.debug(f"Queued notification: {event}")

    def stop(self):
        """Stop the notifier"""
        self._running = False

    def _sender_loop(self):
        """Background loop to send notifications"""
        while self._running:
            try:
                # Get notification with timeout
                try:
                    notification = self._queue.get(timeout=1.0)
                except queue.Empty:
                    continue

                # Send with retries
                self._send_notification(notification)

            except Exception as e:
                logger.error(f"Webhook sender error: {e}")

    def _send_notification(self, notification: Dict[str, Any]):
        """Send a single notification with retries"""
        json_data = json.dumps(notification).encode('utf-8')

        for attempt in range(self.retry_count):
            try:
                request = urllib.request.Request(
                    self.webhook_url,
                    data=json_data,
                    headers={
                        'Content-Type': 'application/json',
                        'X-VFM-Event': notification.get('event', 'unknown'),
                        'X-VFM-Source': 'file-watcher'
                    }
                )

                with urllib.request.urlopen(request, timeout=10) as response:
                    if response.status == 200:
                        logger.debug(f"Webhook sent: {notification.get('event')}")
                        return True

            except urllib.error.URLError as e:
                logger.warning(f"Webhook failed (attempt {attempt + 1}): {e}")
                if attempt < self.retry_count - 1:
                    time.sleep(self.retry_delay * (attempt + 1))

            except Exception as e:
                logger.error(f"Webhook error: {e}")
                break

        logger.error(f"Failed to send webhook after {self.retry_count} attempts")
        return False
