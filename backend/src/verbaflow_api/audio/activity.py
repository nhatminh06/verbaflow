from dataclasses import dataclass


@dataclass(slots=True)
class EnergyActivity:
    """Smoothed amplitude indicator; this is not speech or voice classification."""

    attack_threshold: float = 0.04
    release_threshold: float = 0.025
    release_frames: int = 8
    smoothing: float = 0.35
    level: float = 0.0
    active: bool = False
    _quiet_frames: int = 0

    def update(self, rms: float) -> tuple[float, bool]:
        self.level += self.smoothing * (rms - self.level)
        if not self.active and self.level >= self.attack_threshold:
            self.active = True
            self._quiet_frames = 0
        elif self.active:
            if self.level < self.release_threshold:
                self._quiet_frames += 1
                if self._quiet_frames >= self.release_frames:
                    self.active = False
                    self._quiet_frames = 0
            else:
                self._quiet_frames = 0
        return self.level, self.active
