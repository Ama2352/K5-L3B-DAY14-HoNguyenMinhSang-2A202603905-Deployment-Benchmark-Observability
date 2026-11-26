"""Redis-backed sliding window shared by all workers."""

from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException

from .config import settings
from .redis_client import r


WINDOW_SECONDS = 60
_CHECK_WINDOW = r.register_script("""
local timestamp = redis.call('TIME')
local now = tonumber(timestamp[1]) * 1000 + math.floor(tonumber(timestamp[2]) / 1000)
local window = tonumber(ARGV[1])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[2]) then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')[2]
    return math.max(1, math.ceil((tonumber(oldest) + window - now) / 1000))
end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window)
return 0
""")


def check_rate_limit(key: str) -> None:
    if settings.rate_limit_per_minute <= 0:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    digest = sha256(key.encode("utf-8")).hexdigest()
    retry_after = _CHECK_WINDOW(
        keys=[f"agent:rate:{digest}"],
        args=[WINDOW_SECONDS * 1000, settings.rate_limit_per_minute, uuid4().hex],
    )
    if retry_after:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )
