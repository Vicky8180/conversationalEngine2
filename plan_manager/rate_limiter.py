# plan_manager/rate_limiter.py
import time
from typing import Dict, Tuple
from config.customer import get_customer_plan_config

class RateLimiter:
    def __init__(self):
        # In-memory rate limit tracking - replace with Redis in production
        self._rate_limits: Dict[str, Dict] = {}

    def check_rate_limit(self, identity_key: str) -> Tuple[bool, int, int]:
        """
        Check if customer has exceeded rate limit
        Returns: (allowed, remaining_requests, reset_time_seconds)
        """
        plan_config = get_customer_plan_config(identity_key)
        if not plan_config:
            return False, 0, 0

        current_time = int(time.time())
        minute_window = current_time // 60

        # Initialize tracking for new customers
        if identity_key not in self._rate_limits:
            self._rate_limits[identity_key] = {
                'count': 0,
                'window': minute_window
            }

        customer_limits = self._rate_limits[identity_key]

        # Reset counter if we're in a new minute window
        if customer_limits['window'] < minute_window:
            customer_limits['count'] = 0
            customer_limits['window'] = minute_window

        # Check if limit exceeded
        if customer_limits['count'] >= plan_config.rate_limit_per_minute:
            remaining = 0
            reset_time = 60 - (current_time % 60)
            return False, remaining, reset_time

        # Increment counter and allow request
        customer_limits['count'] += 1
        remaining = plan_config.rate_limit_per_minute - customer_limits['count']
        reset_time = 60 - (current_time % 60)

        return True, remaining, reset_time
