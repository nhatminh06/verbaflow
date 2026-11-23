import asyncio
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from verbaflow_api.audio.activity import EnergyActivity

Clock = Callable[[], float]


@dataclass(slots=True)
class AudioSession:
    session_id: str
    clock: Clock = time.monotonic
    activity: EnergyActivity = field(default_factory=EnergyActivity)
    frames_received: int = 0
    started_at: float = field(init=False)
    last_stats_at: float = field(init=False)

    def __post_init__(self) -> None:
        self.started_at = self.clock()
        self.last_stats_at = self.started_at

    def elapsed_seconds(self) -> float:
        return self.clock() - self.started_at


class SessionCapacityError(Exception):
    pass


class SessionRegistry:
    def __init__(self, maximum: int) -> None:
        self.maximum = maximum
        self._active: set[str] = set()
        self._lock = asyncio.Lock()

    async def acquire(self, session_id: str) -> None:
        async with self._lock:
            if len(self._active) >= self.maximum:
                raise SessionCapacityError
            self._active.add(session_id)

    async def release(self, session_id: str) -> None:
        async with self._lock:
            self._active.discard(session_id)

    @property
    def count(self) -> int:
        return len(self._active)
