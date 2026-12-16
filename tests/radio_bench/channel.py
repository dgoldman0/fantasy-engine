# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""An offline mono PCM channel between machines with independent sample clocks."""

from __future__ import annotations

from array import array
from dataclasses import dataclass
from itertools import cycle
import math
import random
import sys


def _unpack(pcm: bytes) -> array:
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    return samples


def _pack(samples: array) -> bytes:
    if sys.byteorder != "little":
        samples.byteswap()
    return samples.tobytes()


@dataclass(frozen=True)
class AudioCapture:
    """Signed 16-bit mono frames with a nominal receiver rate and first index."""
    pcm: bytes
    rate: int
    first: int = 0

    def __post_init__(self):
        if self.rate <= 0 or self.first < 0 or len(self.pcm) % 2:
            raise ValueError("invalid PCM geometry")

    def blocks(self, schedule):
        sizes = tuple(schedule)
        if not sizes or min(sizes) <= 0:
            raise ValueError("block sizes must be positive")
        start = 0
        for size in cycle(sizes):
            block = self.pcm[start:start+2*size]
            if not block:
                break
            yield self.first + start//2, block
            start += len(block)

    def with_noise(self, db: float, seed: int, active: tuple[int, int]):
        """Add seeded white noise over the discrete bandwidth from DC to Nyquist.

        Scale against the clean signal's energy in [start, stop). Measure the
        delivered noise after rounding and saturation over those same samples.
        """
        samples = _unpack(self.pcm)
        start, stop = active
        if not 0 <= start < stop <= len(samples) or not math.isfinite(db):
            raise ValueError("invalid active interval or SNR")
        rng = random.Random(seed)
        noise = array("h", (rng.getrandbits(16)-32768 for _ in samples))
        signal_energy = sum(x*x for x in samples[start:stop])
        noise_energy = sum(x*x for x in noise[start:stop])
        if not signal_energy or not noise_energy:
            raise ValueError("an active signal and noise are required")
        scale = math.sqrt(signal_energy / noise_energy) * 10**(-db/20)
        delivered = array("h")
        error_energy = 0
        for i, (x, n) in enumerate(zip(samples, noise)):
            y = max(-32768, min(32767, x + round(n*scale)))
            delivered.append(y)
            if start <= i < stop:
                error_energy += (y-x)**2
        measured = 10*math.log10(signal_energy/error_energy) if error_energy else math.inf
        return AudioCapture(_pack(delivered), self.rate, self.first), measured

    def clock_error(self, ppm: int):
        """Sample an existing audio-band fixture on a clock with the given error.

        Linear interpolation gives the input voltage between recorded samples.
        Integer positions preserve an exact rational timebase for the entire capture.
        """
        scale = 1_000_000 + ppm
        if scale <= 0:
            raise ValueError("receiver clock must advance")
        if not ppm:
            return self
        samples = _unpack(self.pcm)
        out = array("h")
        for i in range((max(0, len(samples)-1)*scale)//1_000_000+bool(samples)):
            j, rem = divmod(i*1_000_000, scale)
            b = samples[min(j+1, len(samples)-1)]
            out.append(samples[j]+round((b-samples[j])*rem/scale))
        return AudioCapture(_pack(out), self.rate, self.first)
