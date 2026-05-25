"""指数退避工具 — 用于 Spider 重试和代理切换。"""
import asyncio
import random


class ExponentialBackoff:
    def __init__(self, base_delay: float = 2.0, max_delay: float = 60.0,
                 multiplier: float = 2.0, jitter: bool = True):
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.multiplier = multiplier
        self.jitter = jitter
        self._attempt = 0

    def next_delay(self) -> float:
        delay = min(self.base_delay * (self.multiplier ** self._attempt), self.max_delay)
        if self.jitter:
            delay *= (0.5 + random.random())
        self._attempt += 1
        return delay

    def reset(self):
        self._attempt = 0

    async def wait(self) -> float:
        delay = self.next_delay()
        await asyncio.sleep(delay)
        return delay
