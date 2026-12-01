from arq.connections import ArqRedis

# Check the count and add to it in one Redis step, so two requests cannot both take the last run.
CLAIM_SCRIPT = """
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
if current >= tonumber(ARGV[1]) then return 0 end
current = redis.call('INCR', KEYS[1])
if current == 1 then redis.call('EXPIRE', KEYS[1], ARGV[2]) end
return current
"""


# infrastructure: the per-day run counter in Redis
class DailyRunCounter:
    def __init__(self, redis: ArqRedis):
        self.redis = redis

    async def claim(self, key: str, limit: int, expires_in_seconds: int) -> bool:
        """Count one run under the key unless the limit is already reached."""
        claimed = await self.redis.eval(CLAIM_SCRIPT, 1, key, limit, expires_in_seconds)
        return bool(claimed)
