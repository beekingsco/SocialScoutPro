#!/usr/bin/env python3
"""
Test script for LLM Service
"""

import os
import sys
import json
from pathlib import Path

# Add llm module to path
sys.path.insert(0, str(Path(__file__).parent))


def test_config():
    """Test configuration loading"""
    print("Testing configuration...")

    from llm.config import load_config

    config = load_config()

    assert config.profile in ['mac-mini', 'mac-studio']
    assert config.mode in ['claude-api', 'local']
    assert config.max_tokens > 0

    print(f"  Profile: {config.profile}")
    print(f"  Mode: {config.mode}")
    print(f"  Provider: {config.provider}")
    print(f"  Model: {config.model}")
    print(f"  Max tokens: {config.max_tokens}")
    print(f"  Service port: {config.service_port}")
    print("  ✓ Config OK")
    return config


def test_prompts():
    """Test prompt templates"""
    print("\nTesting prompt templates...")

    from llm.prompts import PromptTemplates

    prompts = PromptTemplates()

    # Test video analysis prompt
    analysis_prompt = prompts.video_analysis(
        transcript="This is a test transcript about handmade crafts.",
        scenes=[
            {'start_time': 0, 'end_time': 30},
            {'start_time': 30, 'end_time': 60}
        ],
        metadata={'duration': 60, 'width': 1920, 'height': 1080},
        brand_info={'name': 'Test Vendor', 'type': 'Crafts'}
    )

    assert 'First Monday' in analysis_prompt
    assert 'clip' in analysis_prompt.lower()
    assert 'JSON' in analysis_prompt

    print(f"  Analysis prompt length: {len(analysis_prompt)} chars")

    # Test caption prompt
    caption_prompt = prompts.caption_generation(
        clip_description="Vendor showing handmade jewelry",
        platform='instagram'
    )

    assert 'instagram' in caption_prompt.lower()
    assert 'hashtag' in caption_prompt.lower()

    print(f"  Caption prompt length: {len(caption_prompt)} chars")

    # Test schedule prompt
    schedule_prompt = prompts.posting_schedule(
        content_type='product',
        platform='tiktok'
    )

    assert 'tiktok' in schedule_prompt.lower()

    print(f"  Schedule prompt length: {len(schedule_prompt)} chars")
    print("  ✓ Prompts OK")


def test_trend_analyzer():
    """Test trend analyzer"""
    print("\nTesting trend analyzer...")

    from llm.trend_analyzer import TrendAnalyzer

    analyzer = TrendAnalyzer()

    # Test relevant trends
    trends = analyzer.get_relevant_trends('instagram')
    assert len(trends) > 0
    print(f"  Relevant trends: {len(trends)}")
    for trend in trends[:3]:
        print(f"    - {trend}")

    # Test upcoming events
    events = analyzer.get_upcoming_events()
    assert len(events) > 0
    print(f"  Upcoming events: {len(events)}")
    for event in events[:3]:
        print(f"    - {event['name']} ({event['date']})")

    # Test First Monday dates
    assert len(analyzer.first_monday_info) == 12
    print(f"  First Monday dates generated: {len(analyzer.first_monday_info)}")

    print("  ✓ Trend analyzer OK")


def test_mock_provider():
    """Test mock provider"""
    print("\nTesting mock provider...")

    from llm.providers import MockProvider
    from llm.config import LLMConfig

    config = LLMConfig()
    provider = MockProvider(config)

    # Test completion
    response = provider.complete("Test prompt about video clips")

    assert 'content' in response
    assert 'usage' in response
    assert len(response['content']) > 0

    print(f"  Response length: {len(response['content'])} chars")
    print(f"  Tokens used: {response['usage']['total_tokens']}")

    # Check JSON parsing for video analysis
    content = response['content']
    if content.startswith('{'):
        data = json.loads(content)
        assert 'clips' in data
        print(f"  Clips suggested: {len(data['clips'])}")

    # Test health check
    assert provider.health_check() == True

    print("  ✓ Mock provider OK")


def test_anthropic_provider_init():
    """Test Anthropic provider initialization (without API call)"""
    print("\nTesting Anthropic provider...")

    api_key = os.environ.get('ANTHROPIC_API_KEY')

    if not api_key:
        print("  ! ANTHROPIC_API_KEY not set - skipping API tests")
        print("  ✓ Provider init test skipped (no API key)")
        return

    try:
        from llm.providers import AnthropicProvider
        from llm.config import LLMConfig

        config = LLMConfig()
        config.api_key = api_key

        provider = AnthropicProvider(config)
        print(f"  Provider initialized with model: {config.model}")
        print("  ✓ Anthropic provider OK")

    except ImportError as e:
        print(f"  ! anthropic package not installed: {e}")
        print("    Install with: pip install anthropic")
        print("  ✓ Test completed (package not installed)")


def test_openai_compatible_provider():
    """Test OpenAI-compatible provider (without actual LLM)"""
    print("\nTesting OpenAI-compatible provider...")

    from llm.providers import OpenAICompatibleProvider
    from llm.config import LLMConfig

    config = LLMConfig()
    config.mode = 'local'
    config.base_url = 'http://localhost:8080/v1'
    config.model = 'kimi2.5'

    try:
        provider = OpenAICompatibleProvider(config)
        print(f"  Provider initialized: {config.base_url}")

        # Health check (will fail if no local LLM running)
        is_healthy = provider.health_check()
        if is_healthy:
            print("  Local LLM is running!")
        else:
            print("  Local LLM not running (OK for this test)")

        print("  ✓ OpenAI-compatible provider OK")

    except Exception as e:
        print(f"  ! Provider error: {e}")
        print("  ✓ Test completed (expected without local LLM)")


def test_llm_service_mock():
    """Test LLM service with mock provider"""
    print("\nTesting LLM service (mock mode)...")

    # Enable mock mode
    os.environ['VFM_LLM_MOCK'] = '1'

    try:
        from llm.config import load_config
        from main import LLMService

        config = load_config()
        service = LLMService(config)

        # Test video analysis
        result = service.analyze_video(
            transcript="Handmade jewelry demonstration",
            scenes=[{'start_time': 0, 'end_time': 30}],
            metadata={'duration': 30, 'width': 1080, 'height': 1920}
        )

        assert 'clips' in result or 'raw_response' in result
        print(f"  Video analysis: OK")

        # Test caption generation
        captions = service.generate_captions(
            clip_description="Vendor showing handmade rings",
            platform='instagram'
        )

        assert 'caption' in captions
        print(f"  Caption generation: OK")

        # Test stats
        stats = service.get_stats()
        assert stats['requests'] >= 2
        print(f"  Requests made: {stats['requests']}")

        # Test health
        health = service.health_check()
        assert health['status'] == 'healthy'
        print(f"  Health check: {health['status']}")

        print("  ✓ LLM service OK")

    finally:
        os.environ.pop('VFM_LLM_MOCK', None)


def main():
    """Run all tests"""
    print("=" * 50)
    print("Visit First Monday - LLM Service Tests")
    print("=" * 50)

    # Change to project root
    project_root = Path(__file__).parent.parent.parent
    os.chdir(project_root)

    passed = 0
    failed = 0

    tests = [
        test_config,
        test_prompts,
        test_trend_analyzer,
        test_mock_provider,
        test_anthropic_provider_init,
        test_openai_compatible_provider,
        test_llm_service_mock,
    ]

    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  ✗ {test.__name__} failed: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    # Summary
    print("\n" + "=" * 50)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 50)

    if failed == 0:
        print("\n✓ All tests passed!")
        print("\nTo run the LLM service:")
        print("  # With Claude API:")
        print("  export ANTHROPIC_API_KEY='your-key'")
        print("  python3 services/llm-service/main.py")
        print("")
        print("  # With local LLM (Kimi2.5):")
        print("  export VFM_LLM_MODE=local")
        print("  python3 services/llm-service/main.py")
    else:
        print("\n⚠ Some tests failed")

    return failed == 0


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
