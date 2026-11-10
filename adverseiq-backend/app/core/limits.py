"""Single-process admission limits, with no case content retained."""

import asyncio
import hashlib
import time
from collections import OrderedDict
from fastapi import HTTPException
from app.core.config import get_settings


class Admission:
    def __init__(self):
        self.clients = OrderedDict()
        self.day = int(time.time() // 86400)
        self.total = 0
        self.active = 0
        self.lock = asyncio.Lock()

    async def enter(self, peer):
        async with self.lock:
            settings = get_settings()
            now = time.time()
            day = int(now // 86400)
            if day != self.day:
                self.day, self.total = day, 0
            # Trust the ASGI peer only; do not accept arbitrary forwarding headers.
            key = hashlib.sha256(str(peer).encode()).hexdigest()
            recent = [t for t in self.clients.pop(key, []) if t > now - 60]
            self.clients[key] = recent
            while len(self.clients) > 2048:
                self.clients.popitem(last=False)
            if (
                len(recent) >= settings.requests_per_minute
                or self.total >= settings.global_requests_per_day
            ):
                raise HTTPException(
                    429,
                    "Demo analysis limit reached. Try later or view a labelled illustration.",
                    headers={"Retry-After": "60"},
                )
            if self.active >= settings.analysis_concurrency:
                raise HTTPException(
                    429,
                    "Demo analysis capacity is busy. Try again shortly.",
                    headers={"Retry-After": "10"},
                )
            recent.append(now)
            self.total += 1
            self.active += 1

    async def leave(self):
        async with self.lock:
            self.active = max(0, self.active - 1)


admission = Admission()
