"""
LLM Providers - Unified interface for different LLM backends
"""

import os
import json
import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
import urllib.request
import urllib.error

logger = logging.getLogger('llm-service.providers')


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""

    @abstractmethod
    def complete(self, prompt: str, max_tokens: int = 1000,
                temperature: float = 0.7, context: List[Dict] = None) -> Dict[str, Any]:
        """
        Generate a completion.

        Args:
            prompt: The prompt to complete
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature
            context: Optional conversation history

        Returns:
            Dict with 'content' and optional 'usage' keys
        """
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """Check if the provider is available"""
        pass


class AnthropicProvider(LLMProvider):
    """Claude API provider using Anthropic SDK"""

    def __init__(self, config):
        self.config = config
        self.client = None

        api_key = config.api_key or os.environ.get('ANTHROPIC_API_KEY')

        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not set")

        try:
            import anthropic
            self.client = anthropic.Anthropic(api_key=api_key)
            logger.info(f"Anthropic client initialized with model: {config.model}")
        except ImportError:
            raise ImportError("anthropic package not installed. Run: pip install anthropic")

    def complete(self, prompt: str, max_tokens: int = 1000,
                temperature: float = 0.7, context: List[Dict] = None) -> Dict[str, Any]:
        """Generate completion using Claude API"""

        messages = []

        # Add context if provided
        if context:
            for msg in context:
                messages.append({
                    'role': msg.get('role', 'user'),
                    'content': msg.get('content', '')
                })

        # Add current prompt
        messages.append({
            'role': 'user',
            'content': prompt
        })

        try:
            response = self.client.messages.create(
                model=self.config.model,
                max_tokens=max_tokens,
                temperature=temperature,
                messages=messages
            )

            return {
                'content': response.content[0].text,
                'usage': {
                    'input_tokens': response.usage.input_tokens,
                    'output_tokens': response.usage.output_tokens,
                    'total_tokens': response.usage.input_tokens + response.usage.output_tokens
                },
                'model': response.model,
                'stop_reason': response.stop_reason
            }

        except Exception as e:
            logger.error(f"Anthropic API error: {e}")
            raise

    def health_check(self) -> bool:
        """Check if Claude API is accessible"""
        try:
            response = self.complete(
                prompt="Say 'ok'",
                max_tokens=5,
                temperature=0
            )
            return bool(response.get('content'))
        except Exception:
            return False


class OpenAICompatibleProvider(LLMProvider):
    """Provider for OpenAI-compatible APIs (local LLMs like Kimi2.5, Ollama, etc.)"""

    def __init__(self, config):
        self.config = config
        self.base_url = config.base_url or 'http://localhost:8080/v1'
        self.model = config.model
        self.timeout = config.request_timeout

        # Try to use openai client if available
        self.client = None
        try:
            import openai
            self.client = openai.OpenAI(
                base_url=self.base_url,
                api_key="not-needed"  # Most local LLMs don't need API keys
            )
            logger.info(f"OpenAI-compatible client initialized: {self.base_url}")
        except ImportError:
            logger.info("Using raw HTTP requests (openai package not installed)")

    def complete(self, prompt: str, max_tokens: int = 1000,
                temperature: float = 0.7, context: List[Dict] = None) -> Dict[str, Any]:
        """Generate completion using OpenAI-compatible API"""

        messages = []

        # Add context if provided
        if context:
            for msg in context:
                messages.append({
                    'role': msg.get('role', 'user'),
                    'content': msg.get('content', '')
                })

        # Add current prompt
        messages.append({
            'role': 'user',
            'content': prompt
        })

        if self.client:
            return self._complete_with_client(messages, max_tokens, temperature)
        else:
            return self._complete_with_http(messages, max_tokens, temperature)

    def _complete_with_client(self, messages: List[Dict], max_tokens: int,
                             temperature: float) -> Dict[str, Any]:
        """Use openai client"""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature
            )

            usage = response.usage
            return {
                'content': response.choices[0].message.content,
                'usage': {
                    'input_tokens': usage.prompt_tokens if usage else 0,
                    'output_tokens': usage.completion_tokens if usage else 0,
                    'total_tokens': usage.total_tokens if usage else 0
                },
                'model': response.model,
                'stop_reason': response.choices[0].finish_reason
            }

        except Exception as e:
            logger.error(f"OpenAI-compatible API error: {e}")
            raise

    def _complete_with_http(self, messages: List[Dict], max_tokens: int,
                           temperature: float) -> Dict[str, Any]:
        """Use raw HTTP requests"""
        url = f"{self.base_url}/chat/completions"

        payload = {
            'model': self.model,
            'messages': messages,
            'max_tokens': max_tokens,
            'temperature': temperature
        }

        headers = {
            'Content-Type': 'application/json'
        }

        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode('utf-8'),
            headers=headers,
            method='POST'
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode('utf-8'))

                usage = data.get('usage', {})
                return {
                    'content': data['choices'][0]['message']['content'],
                    'usage': {
                        'input_tokens': usage.get('prompt_tokens', 0),
                        'output_tokens': usage.get('completion_tokens', 0),
                        'total_tokens': usage.get('total_tokens', 0)
                    },
                    'model': data.get('model', self.model),
                    'stop_reason': data['choices'][0].get('finish_reason')
                }

        except urllib.error.URLError as e:
            logger.error(f"HTTP request failed: {e}")
            raise RuntimeError(f"Failed to connect to {self.base_url}: {e}")

    def health_check(self) -> bool:
        """Check if the local LLM is accessible"""
        try:
            # Try models endpoint first
            url = f"{self.base_url}/models"
            request = urllib.request.Request(url)

            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status == 200

        except Exception:
            # Try a simple completion
            try:
                self.complete("Say 'ok'", max_tokens=5, temperature=0)
                return True
            except Exception:
                return False


class MockProvider(LLMProvider):
    """Mock provider for testing without API calls"""

    def __init__(self, config):
        self.config = config
        logger.info("Mock LLM provider initialized")

    def complete(self, prompt: str, max_tokens: int = 1000,
                temperature: float = 0.7, context: List[Dict] = None) -> Dict[str, Any]:
        """Return mock response"""

        # Generate mock responses based on prompt content
        # Check caption first (caption prompts also contain 'clip')
        if 'caption package' in prompt.lower() or 'hashtag' in prompt.lower():
            mock_response = json.dumps({
                'caption': 'Discover the magic of handmade crafts at First Monday! 🎨',
                'hashtags': '#FirstMonday #Handmade #ShopLocal #TexasCrafts',
                'hook': 'You won\'t believe what we found!'
            })
        elif 'clip' in prompt.lower() or 'video' in prompt.lower():
            # Try to extract duration from prompt for realistic mock times
            import re
            # Match "Duration: X.X seconds" or "duration": X.X
            duration_match = re.search(r'duration[:\s]+(\d+\.?\d*)', prompt.lower())
            video_duration = float(duration_match.group(1)) if duration_match else 60.0

            # Generate clips that fit within the video duration
            clip1_end = min(video_duration * 0.5, video_duration)
            clip2_start = video_duration * 0.5
            clip2_end = min(video_duration, clip2_start + 5)

            mock_response = json.dumps({
                'clips': [
                    {
                        'start_time': 0.0,
                        'end_time': clip1_end,
                        'title': 'Meet the Maker',
                        'description': 'Introduction to the vendor',
                        'hook': 'Watch how this artisan creates amazing pieces!',
                        'platforms': ['instagram', 'tiktok'],
                        'priority': 8
                    },
                    {
                        'start_time': clip2_start,
                        'end_time': clip2_end,
                        'title': 'Product Showcase',
                        'description': 'Highlighting the best products',
                        'hook': 'These handmade items are one of a kind',
                        'platforms': ['instagram', 'facebook'],
                        'priority': 7
                    }
                ]
            })
        else:
            mock_response = "This is a mock response for testing purposes."

        return {
            'content': mock_response,
            'usage': {
                'input_tokens': len(prompt.split()),
                'output_tokens': len(mock_response.split()),
                'total_tokens': len(prompt.split()) + len(mock_response.split())
            },
            'model': 'mock-model',
            'stop_reason': 'end_turn'
        }

    def health_check(self) -> bool:
        return True


def get_provider(config) -> LLMProvider:
    """Factory function to get the appropriate provider"""

    # Check for mock mode (for testing)
    if os.environ.get('VFM_LLM_MOCK') == '1':
        return MockProvider(config)

    if config.mode == 'claude-api':
        return AnthropicProvider(config)

    elif config.mode == 'local':
        return OpenAICompatibleProvider(config)

    else:
        raise ValueError(f"Unknown LLM mode: {config.mode}")
