# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Independent readback of KDOS recording bytes for radio acceptance tests."""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import io
import json
import math
import os
from pathlib import Path
import tempfile
import wave
import zipfile


def save_archive_bytes(path, data):
    """Publish a guest-produced artifact on the host without replacing an earlier file."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".partial") as temp:
        temp.write(data)
        temp.flush()
        os.fsync(temp.fileno())
        os.link(temp.name, path)


@dataclass(frozen=True)
class Packet:
    direction: str
    raw: bytes
    port: int
    source: int
    arrival_ns: int
    clock: int | None
    sample: int | None
    sender: str | None
    destination: str | None

    def __post_init__(self):
        if self.direction not in ("tx", "rx") or (self.clock is None) != (self.sample is None):
            raise ValueError("invalid packet direction or incomplete sample timestamp")
        for value in (self.source, self.port, self.arrival_ns, self.clock, self.sample):
            if value is not None and not 0 <= value < 1 << 64:
                raise ValueError("packet field outside the unsigned cell range")

@dataclass(frozen=True)
class Levels:
    count: int = 0
    peak: int = 0
    rails: int = 0
    total: int = 0
    squares: int = 0

    @property
    def mean(self):
        return self.total/self.count if self.count else 0.0

    @property
    def rms(self):
        return math.sqrt(self.squares/self.count) if self.count else 0.0


@dataclass(frozen=True)
class Span:
    first: int
    frames: int
    kind: str
    pcm: bytes = b""


def wave_bytes(pcm, rate):
    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", ""))
        wav.writeframes(pcm)
    return out.getvalue()


def wave_name(number):
    return f"span-{number:04d}.wav"


@dataclass(frozen=True)
class Recording:
    direction: str
    clock: int | None
    rate: int | None
    first: int
    end: int
    spans: tuple[Span, ...]
    levels: Levels
    packet: Packet | None = None
    port: int = 0
    source: int = 0

    archive_bytes: bytes = field(repr=False, compare=False, kw_only=True)

    def __post_init__(self):
        if self.direction not in ("tx", "rx") or not 0 <= self.first <= self.end < 1 << 64:
            raise ValueError("invalid recording direction or sample interval")
        if any(not 0 <= value < 1 << 64 for value in (self.port, self.source)):
            raise ValueError("invalid recording port or source")
        if self.packet is not None and (self.packet.direction, self.packet.clock, self.packet.port,
                                        self.packet.source) != (self.direction, self.clock, self.port, self.source):
            raise ValueError("packet belongs to a different stream")
        if self.clock is None:
            if self.rate is not None or self.first or self.end or self.packet is None:
                raise ValueError("an unsampled observation needs a packet and no audio interval")
        elif not 0 <= self.clock < 1 << 64 or self.rate is None or not 0 < self.rate <= 0xffffffff//2:
            raise ValueError("invalid clock or WAV sample rate")
        cursor = self.first
        observed = 0
        for span in self.spans:
            if span.first != cursor or span.frames <= 0:
                raise ValueError("spans must cover the requested interval in order")
            if span.kind == "data":
                if len(span.pcm) != 2*span.frames:
                    raise ValueError("PCM length disagrees with frame count")
                observed += span.frames
            elif span.kind not in ("gap", "expired", "pending", "other-clock") or span.pcm:
                raise ValueError("invalid unavailable span")
            cursor += span.frames
        if cursor != self.end or observed != self.levels.count:
            raise ValueError("recorded span and meter coverage disagree")
        if not (0 <= self.levels.rails <= observed and 0 <= self.levels.peak <= 32768
                and abs(self.levels.total) <= observed*32768 and 0 <= self.levels.squares <= observed*(1 << 30)):
            raise ValueError("invalid PCM statistics")

    def save(self, path):
        """Copy a guest-produced archive to a new host evidence file."""
        save_archive_bytes(path, self.archive_bytes)

    @classmethod
    def load(cls, path):
        return cls.read(Path(path).read_bytes())

    @classmethod
    def read(cls, data):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            meta = json.loads(archive.read("manifest.json"))
            if meta["format"] != "akashic-packet-recording/1":
                raise ValueError("unknown packet recording format")
            packet = meta["packet"]
            if packet is not None:
                packet = Packet(**{**packet, "raw": bytes.fromhex(packet["raw"])})
            spans = []
            for index, row in enumerate(meta["spans"]):
                pcm = b""
                if row["kind"] == "data":
                    if row["wav"] != wave_name(index):
                        raise ValueError("unexpected WAV member name")
                    with archive.open(row["wav"]) as member, wave.open(member, "rb") as wav:
                        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(),
                            wav.getnframes()) != (1, 2, meta["rate"], row["frames"]):
                            raise ValueError("inconsistent WAV format")
                        pcm = wav.readframes(row["frames"])
                    if hashlib.sha256(pcm).hexdigest() != row["pcm_sha256"]:
                        raise ValueError("PCM checksum mismatch")
                spans.append(Span(row["first"], row["frames"], row["kind"], pcm))
        return cls(meta["direction"], meta["clock"], meta["rate"], meta["first"], meta["end"],
                   tuple(spans), Levels(**meta["levels"]), packet, meta["port"], meta["source"], archive_bytes=data)
