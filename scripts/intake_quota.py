"""Cooperative shared GitHub core quota protection for independent intake runs.

GitHub is the source of truth; no extra rate-limit polling, persistent shared
credentials, or cross-run locks. This is not an atomic distributed reservation.
"""
from .bounded_requests import CollectionPaused, numeric_header


class SharedQuotaGuard:
    def __init__(self):
        self.pause = None

    def observe(self, headers):
        if self.pause is not None:
            raise self.pause
        limit = numeric_header(headers, "X-RateLimit-Limit")
        remaining = numeric_header(headers, "X-RateLimit-Remaining")
        reset = numeric_header(headers, "X-RateLimit-Reset")
        resource = headers.get("X-RateLimit-Resource") if headers is not None else None
        # Do not silently bypass admission protection on missing or suspect data.
        if (resource != "core" or limit is None or limit < 1
                or remaining is None or remaining > limit or reset is None or reset < 1):
            self.pause = CollectionPaused("quota_unknown")
        else:
            # Reserve 10%, capped at 100 calls, for other repository workloads.
            reserve = min(100, max(1, (limit + 9) // 10))
            if remaining <= reserve:
                self.pause = CollectionPaused("shared_quota_reserve", rate_limit_reset_epoch=reset)
        if self.pause is not None:
            raise self.pause

    def request(self, transport, path):
        if self.pause is not None:
            raise self.pause
        return transport(path, response_observer=self.observe)
