"""
Trend Analyzer - Track and suggest relevant trends
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any
import calendar


class TrendAnalyzer:
    """Analyze and suggest trends for content timing"""

    def __init__(self):
        # First Monday schedule helper
        self.first_monday_info = self._generate_first_monday_dates()

    def _generate_first_monday_dates(self) -> List[Dict[str, Any]]:
        """Generate First Monday trade day dates for the year"""
        dates = []
        year = datetime.now().year

        for month in range(1, 13):
            # Find first Monday
            cal = calendar.monthcalendar(year, month)
            first_monday = None

            for week in cal:
                if week[calendar.MONDAY] != 0:
                    first_monday = week[calendar.MONDAY]
                    break

            if first_monday:
                # Trade days are Thursday-Sunday before first Monday
                first_monday_date = datetime(year, month, first_monday)
                trade_start = first_monday_date - timedelta(days=4)  # Thursday
                trade_end = first_monday_date - timedelta(days=1)    # Sunday

                dates.append({
                    'month': calendar.month_name[month],
                    'trade_start': trade_start.strftime('%Y-%m-%d'),
                    'trade_end': trade_end.strftime('%Y-%m-%d'),
                    'first_monday': first_monday_date.strftime('%Y-%m-%d')
                })

        return dates

    def get_relevant_trends(self, platform: str = 'instagram') -> List[str]:
        """Get currently relevant trends for a platform"""

        now = datetime.now()
        month = now.month
        trends = []

        # Seasonal trends
        seasonal = self._get_seasonal_trends(month)
        trends.extend(seasonal)

        # Upcoming holiday trends
        upcoming = self._get_upcoming_holiday_trends(now)
        trends.extend(upcoming)

        # Platform-specific trends
        platform_trends = self._get_platform_trends(platform)
        trends.extend(platform_trends)

        # First Monday specific
        fm_trends = self._get_first_monday_trends(now)
        trends.extend(fm_trends)

        return trends[:10]  # Return top 10

    def _get_seasonal_trends(self, month: int) -> List[str]:
        """Get seasonal trends based on month"""

        seasons = {
            (12, 1, 2): [
                "Winter decor",
                "Cozy home items",
                "Gift giving",
                "New year organization",
                "Valentine's prep (Feb)"
            ],
            (3, 4, 5): [
                "Spring cleaning",
                "Easter/Spring decor",
                "Mother's Day gifts",
                "Outdoor entertaining",
                "Garden season"
            ],
            (6, 7, 8): [
                "Summer style",
                "Patriotic themes (July)",
                "Back to school (Aug)",
                "Outdoor living",
                "Travel accessories"
            ],
            (9, 10, 11): [
                "Fall decor",
                "Halloween prep",
                "Thanksgiving themes",
                "Holiday gift guides",
                "Cozy season"
            ]
        }

        for months, trends in seasons.items():
            if month in months:
                return trends

        return []

    def _get_upcoming_holiday_trends(self, now: datetime) -> List[str]:
        """Get trends for upcoming holidays"""

        holidays = [
            {'name': "New Year's", 'month': 1, 'day': 1, 'trends': ['New year resolutions', 'Fresh starts']},
            {'name': "Valentine's Day", 'month': 2, 'day': 14, 'trends': ['Handmade gifts', 'Couple content', 'Love stories']},
            {'name': "St. Patrick's Day", 'month': 3, 'day': 17, 'trends': ['Green themes', 'Lucky finds']},
            {'name': "Easter", 'month': 4, 'day': 15, 'trends': ['Spring decor', 'Family gatherings']},  # Approximate
            {'name': "Mother's Day", 'month': 5, 'day': 12, 'trends': ['Gift guides', 'Handmade for mom']},  # 2nd Sunday
            {'name': "Father's Day", 'month': 6, 'day': 16, 'trends': ['Unique gifts for dad', 'Vintage finds']},  # 3rd Sunday
            {'name': "July 4th", 'month': 7, 'day': 4, 'trends': ['Patriotic', 'Americana', 'Texas pride']},
            {'name': "Labor Day", 'month': 9, 'day': 2, 'trends': ['End of summer sales', 'Fall preview']},
            {'name': "Halloween", 'month': 10, 'day': 31, 'trends': ['Spooky decor', 'Costume pieces', 'Vintage Halloween']},
            {'name': "Thanksgiving", 'month': 11, 'day': 28, 'trends': ['Gratitude', 'Family', 'Table decor']},
            {'name': "Black Friday", 'month': 11, 'day': 29, 'trends': ['Deals', 'Shop small', 'Unique finds']},
            {'name': "Christmas", 'month': 12, 'day': 25, 'trends': ['Gift guides', 'Handmade gifts', 'Holiday decor']},
        ]

        upcoming_trends = []

        for holiday in holidays:
            holiday_date = datetime(now.year, holiday['month'], holiday['day'])

            # If holiday has passed this year, check next year
            if holiday_date < now:
                holiday_date = datetime(now.year + 1, holiday['month'], holiday['day'])

            days_until = (holiday_date - now).days

            # Show trends for holidays within next 30 days
            if 0 <= days_until <= 30:
                prefix = f"{holiday['name']} ({days_until} days)"
                for trend in holiday['trends']:
                    upcoming_trends.append(f"{prefix}: {trend}")

        return upcoming_trends[:5]

    def _get_platform_trends(self, platform: str) -> List[str]:
        """Get platform-specific content trends"""

        platform_trends = {
            'instagram': [
                "Reels with trending audio",
                "Behind-the-scenes content",
                "Before/after transformations",
                "Day-in-the-life",
                "Process videos"
            ],
            'tiktok': [
                "Storytelling hooks",
                "POV videos",
                "GRWM (Get Ready With Me)",
                "Small business check",
                "Packing orders ASMR"
            ],
            'facebook': [
                "Live shopping events",
                "Community stories",
                "Longer-form content",
                "Event announcements",
                "Customer spotlights"
            ]
        }

        return platform_trends.get(platform, platform_trends['instagram'])[:3]

    def _get_first_monday_trends(self, now: datetime) -> List[str]:
        """Get First Monday specific trends"""

        trends = [
            "First Monday Trade Days",
            "Canton TX finds",
            "Flea market haul",
            "Vintage hunting",
            "Shop local Texas"
        ]

        # Check if we're close to a First Monday weekend
        for fm in self.first_monday_info:
            start = datetime.strptime(fm['trade_start'], '%Y-%m-%d')
            end = datetime.strptime(fm['trade_end'], '%Y-%m-%d')

            days_until = (start - now).days

            if -3 <= days_until <= 14:
                if days_until > 0:
                    trends.insert(0, f"First Monday coming up ({fm['month']})")
                elif days_until >= -3:
                    trends.insert(0, f"First Monday happening NOW!")

        return trends[:3]

    def get_upcoming_events(self) -> List[Dict[str, Any]]:
        """Get upcoming events for posting schedule"""

        now = datetime.now()
        events = []

        # Add First Monday dates
        for fm in self.first_monday_info:
            start = datetime.strptime(fm['trade_start'], '%Y-%m-%d')
            if start > now:
                events.append({
                    'name': f"First Monday - {fm['month']}",
                    'date': fm['trade_start'],
                    'relevance': 'Peak engagement for vendor content'
                })

        # Add major holidays
        holidays = [
            ("Valentine's Day", "02-14", "Gift and couple content"),
            ("Easter", "04-20", "Spring and family content"),  # Approximate
            ("Mother's Day", "05-11", "Gift guides for mom"),
            ("July 4th", "07-04", "Patriotic and Texas pride"),
            ("Halloween", "10-31", "Spooky and costume content"),
            ("Thanksgiving", "11-27", "Gratitude and family"),
            ("Black Friday", "11-28", "Sales and deals"),
            ("Christmas", "12-25", "Gift guides and holiday"),
        ]

        year = now.year
        for name, date_str, relevance in holidays:
            month, day = map(int, date_str.split('-'))
            holiday_date = datetime(year, month, day)

            if holiday_date < now:
                holiday_date = datetime(year + 1, month, day)

            days_until = (holiday_date - now).days

            if 0 < days_until <= 45:
                events.append({
                    'name': name,
                    'date': holiday_date.strftime('%Y-%m-%d'),
                    'relevance': relevance
                })

        # Sort by date
        events.sort(key=lambda x: x['date'])

        return events[:10]
