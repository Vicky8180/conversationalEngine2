# plan_manager/cache_manager.py
import time
from typing import Dict, Optional, Tuple
from config.customer import get_effective_config

class ValidationCache:
    """Cache validation results to avoid repeated plan lookups"""

    def __init__(self, validation_cache_ttl: int = 60):  # 1 minute cache for validations
        self._validation_cache: Dict[str, Dict] = {}
        self._rate_limit_cache: Dict[str, Dict] = {}
        self._cache_ttl = validation_cache_ttl

    def get_cached_validation(self, cache_key: str) -> Optional[Dict]:
        """Get cached validation result"""
        current_time = time.time()

        if cache_key in self._validation_cache:
            cache_entry = self._validation_cache[cache_key]
            if current_time - cache_entry['timestamp'] < self._cache_ttl:
                return cache_entry['result']

        return None

    def cache_validation(self, cache_key: str, result: Dict):
        """Cache validation result"""
        self._validation_cache[cache_key] = {
            'result': result,
            'timestamp': time.time()
        }

    def check_rate_limit(self, identity_key: str, rate_limit_per_minute: int) -> Tuple[bool, int, int]:
        """Check rate limit with caching"""
        current_time = int(time.time())
        minute_window = current_time // 60

        if identity_key not in self._rate_limit_cache:
            self._rate_limit_cache[identity_key] = {
                'count': 0,
                'window': minute_window
            }

        cache_entry = self._rate_limit_cache[identity_key]

        # Reset if new minute
        if cache_entry['window'] < minute_window:
            cache_entry['count'] = 0
            cache_entry['window'] = minute_window

        # Check limit
        if cache_entry['count'] >= rate_limit_per_minute:
            remaining = 0
            reset_time = 60 - (current_time % 60)
            return False, remaining, reset_time

        # Increment and allow
        cache_entry['count'] += 1
        remaining = rate_limit_per_minute - cache_entry['count']
        reset_time = 60 - (current_time % 60)

        return True, remaining, reset_time

# Global cache instance
validation_cache = ValidationCache()
