"""Shared bounded, per-invocation GitHub read cache for maintainer tools."""
import time
from urllib.error import HTTPError


class CollectionPaused(Exception):
    def __init__(self, reason, **details):
        super().__init__(reason)
        self.reason = reason
        self.details = details


class CachedRequestError(Exception):
    def __init__(self, error_type):
        self.error_type = error_type


def numeric_header(headers, name):
    value = headers.get(name) if headers is not None else None
    # Never include arbitrary error payloads or header strings in reports.
    return int(value) if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 12 else None


def pause_from_http(exc):
    headers = exc.headers
    retry_after = numeric_header(headers, "Retry-After")
    reset = numeric_header(headers, "X-RateLimit-Reset")
    remaining = numeric_header(headers, "X-RateLimit-Remaining")
    if exc.code == 429 or (exc.code == 403 and (remaining == 0 or headers and headers.get("Retry-After") is not None)):
        reason = "rate_limited"
    elif exc.code in (401, 403):
        reason = "access_or_rate_limit"
    elif exc.code == 503 and headers and headers.get("Retry-After") is not None:
        reason = "server_retry_after"
    else:
        return None
    return CollectionPaused(reason, http_status=exc.code, retry_after_seconds=retry_after,
                            rate_limit_reset_epoch=reset)


class BoundedRequests:
    """Cache successes and failures; never retry automatically or persist moving refs."""
    def __init__(self, request, *, request_budget=None, time_budget_seconds=None, clock=time.monotonic):
        if request_budget is not None and request_budget < 1:
            raise ValueError("Request budget must be positive")
        if time_budget_seconds is not None and time_budget_seconds < 1:
            raise ValueError("Time budget must be positive")
        self.request = request
        self.request_budget = request_budget
        self.deadline = clock() + time_budget_seconds if time_budget_seconds is not None else None
        self.clock = clock
        self.cache, self.errors = {}, {}
        self.requests = self.cache_hits = 0
        self.pause = None

    def __call__(self, path):
        if self.pause is not None:
            raise self.pause
        if path in self.cache:
            self.cache_hits += 1
            return self.cache[path]
        if path in self.errors:
            self.cache_hits += 1
            raise CachedRequestError(self.errors[path])
        if self.request_budget is not None and self.requests >= self.request_budget:
            self.pause = CollectionPaused("request_budget")
            raise self.pause
        if self.deadline is not None and self.clock() >= self.deadline:
            self.pause = CollectionPaused("time_budget")
            raise self.pause
        self.requests += 1
        try:
            self.cache[path] = self.request(path)
        except HTTPError as exc:
            stop = pause_from_http(exc)
            exc.close()
            if stop is not None:
                self.pause = stop
                raise stop from None
            self.errors[path] = type(exc).__name__
            raise CachedRequestError(self.errors[path]) from None
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.errors[path] = type(exc).__name__
            raise CachedRequestError(self.errors[path]) from None
        return self.cache[path]
