"""
Prompt Templates for LLM Service
"""

from typing import Dict, List, Any, Optional
from datetime import datetime


class PromptTemplates:
    """Templates for various LLM prompts"""

    def video_analysis(self, transcript: str, scenes: List[Dict],
                      metadata: Dict, brand_info: Dict = None,
                      max_clips: int = 5) -> str:
        """
        Generate prompt for video analysis and clip suggestions.
        """

        # Format scenes
        scenes_text = "\n".join([
            f"  Scene {i+1}: {s.get('start_time', 0):.1f}s - {s.get('end_time', 0):.1f}s"
            for i, s in enumerate(scenes[:20])
        ]) or "  No scenes detected"

        # Format brand info
        brand_text = ""
        if brand_info:
            brand_text = f"""
BRAND INFORMATION:
- Business Name: {brand_info.get('name', 'Unknown')}
- Business Type: {brand_info.get('type', 'Vendor')}
- Description: {brand_info.get('description', '')}
- Brand Voice: {brand_info.get('voice', 'Friendly and authentic')}
"""

        # Truncate transcript if too long
        max_transcript_chars = 4000
        if len(transcript) > max_transcript_chars:
            transcript = transcript[:max_transcript_chars] + "... [truncated]"

        prompt = f"""You are a social media content expert analyzing a vendor video for First Monday Trade Days (a large flea market/trade day in Canton, Texas).

VIDEO DETAILS:
- Duration: {metadata.get('duration', 0):.1f} seconds
- Resolution: {metadata.get('width', 0)}x{metadata.get('height', 0)}
- Has Audio: {metadata.get('has_audio', True)}
{brand_text}
DETECTED SCENES:
{scenes_text}

TRANSCRIPT:
{transcript if transcript else "[No transcript available]"}

TASK:
Analyze this video and suggest up to {max_clips} short clips (15-60 seconds each) that would perform well on social media platforms (Instagram Reels, TikTok, Facebook).

For each suggested clip, identify:
1. **Start and end timestamps** (in seconds)
2. **Title** - Catchy, under 50 characters
3. **Description** - What makes this clip engaging
4. **Hook** - Opening text/narration to grab attention
5. **Suggested platforms** - Which platforms it's best suited for
6. **Priority** - 1-10 scale (higher = more engaging)

Focus on moments that are:
- "Meet the maker" introductions
- Product demonstrations or close-ups
- Behind-the-scenes glimpses
- Customer interactions or testimonials
- Visually striking or unique moments
- Emotionally engaging content

IMPORTANT: Respond ONLY with valid JSON in this exact format:
{{
  "clips": [
    {{
      "start_time": 15.0,
      "end_time": 45.0,
      "title": "Meet the Maker",
      "description": "Vendor introduces their craft with passion",
      "hook": "Watch how this artisan creates...",
      "caption_text": "Every piece tells a story ✨",
      "platforms": ["instagram", "tiktok"],
      "priority": 8
    }}
  ],
  "summary": "Brief overall assessment of the video content"
}}"""

        return prompt

    def caption_generation(self, clip_description: str, brand_info: Dict = None,
                          platform: str = 'instagram', trends: List[str] = None) -> str:
        """
        Generate prompt for caption and hashtag creation.
        """

        brand_text = ""
        if brand_info:
            brand_text = f"""
BRAND:
- Name: {brand_info.get('name', '')}
- Voice: {brand_info.get('voice', 'Friendly and authentic')}
- Style: {brand_info.get('style', 'Casual and engaging')}
"""

        trends_text = ""
        if trends:
            trends_text = f"\nCURRENT TRENDS TO CONSIDER:\n" + "\n".join(f"- {t}" for t in trends[:5])

        platform_tips = {
            'instagram': "Use 3-5 relevant hashtags. Keep caption under 150 words. Include a call-to-action.",
            'tiktok': "Keep it short and punchy. Use trending sounds references. 3-5 hashtags max.",
            'facebook': "Can be longer and more conversational. Focus on storytelling. Fewer hashtags (1-3)."
        }

        prompt = f"""You are a social media copywriter creating engaging content for First Monday Trade Days vendors.

CLIP DESCRIPTION:
{clip_description}
{brand_text}
PLATFORM: {platform.upper()}
Tips: {platform_tips.get(platform, platform_tips['instagram'])}
{trends_text}

TASK:
Create an engaging caption package for this clip.

IMPORTANT: Respond ONLY with valid JSON in this exact format:
{{
  "caption": "Your engaging caption here...",
  "hashtags": "#FirstMonday #Handmade #ShopLocal",
  "hook": "Opening line to grab attention",
  "call_to_action": "What you want viewers to do",
  "emoji_suggestions": "🎨✨🛍️"
}}"""

        return prompt

    def posting_schedule(self, content_type: str, brand_info: Dict = None,
                        platform: str = 'instagram',
                        upcoming_events: List[Dict] = None) -> str:
        """
        Generate prompt for posting time suggestions.
        """

        events_text = ""
        if upcoming_events:
            events_text = "\nUPCOMING EVENTS/HOLIDAYS:\n" + "\n".join([
                f"- {e.get('name', '')} ({e.get('date', '')}): {e.get('relevance', '')}"
                for e in upcoming_events[:5]
            ])

        current_date = datetime.now().strftime("%B %d, %Y")
        current_day = datetime.now().strftime("%A")

        prompt = f"""You are a social media strategist optimizing posting times for First Monday Trade Days vendors.

TODAY: {current_day}, {current_date}

CONTENT TYPE: {content_type}
PLATFORM: {platform}
{events_text}

First Monday Trade Days Info:
- Happens the weekend before the first Monday of each month
- Location: Canton, Texas
- Known for: Antiques, handmade crafts, vintage items, food vendors
- Peak audience: Texas locals, collectors, DIY enthusiasts, vintage lovers

TASK:
Suggest optimal posting times for the next week, considering:
1. Platform-specific best times
2. Upcoming events/holidays
3. First Monday schedule
4. Content type engagement patterns

IMPORTANT: Respond ONLY with valid JSON in this exact format:
{{
  "suggested_times": [
    {{
      "datetime": "2024-02-14T10:00:00",
      "day": "Wednesday",
      "reason": "Valentine's Day - gift shopping content performs well",
      "confidence": 8
    }}
  ],
  "general_tips": "Brief tips for this content type",
  "avoid_times": ["List of times to avoid and why"]
}}"""

        return prompt

    def trend_matching(self, business_type: str, products: List[str],
                      current_trends: List[str]) -> str:
        """
        Generate prompt for matching business to current trends.
        """

        prompt = f"""You are a trend analyst helping First Monday vendors connect their products to current trends.

BUSINESS TYPE: {business_type}

PRODUCTS/SERVICES:
{chr(10).join(f"- {p}" for p in products)}

CURRENT TRENDS:
{chr(10).join(f"- {t}" for t in current_trends)}

TASK:
Identify how this vendor can authentically connect their products to current trends.

Provide:
1. Direct trend connections (natural fits)
2. Creative angles (less obvious but authentic connections)
3. Trends to avoid (would feel forced)
4. Content ideas that leverage these connections

IMPORTANT: Respond ONLY with valid JSON in this exact format:
{{
  "direct_connections": [
    {{
      "trend": "Trend name",
      "product": "Related product",
      "angle": "How to present it",
      "content_idea": "Specific content suggestion"
    }}
  ],
  "creative_angles": [],
  "avoid": ["Trends that don't fit"],
  "top_recommendation": "Single best opportunity"
}}"""

        return prompt
