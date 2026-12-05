"""The radio bench archive of packet observations and indexed, lossless PCM16 spans."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import io
import json
import math
import os
from pathlib import Path
import tempfile
import wave
import zipfile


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

    def manifest(self):
        return {**asdict(self), "raw": self.raw.hex()}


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

    @classmethod
    def packet_only(cls, event):
        return cls(event.direction, None, None, 0, 0, (), Levels(), event, event.port, event.source)

    def save(self, path):
        """Publish a complete archive once, without replacing an existing recording."""
        path = Path(path)
        rows = []
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".partial") as temp:
            with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_STORED) as archive:
                for index, span in enumerate(self.spans):
                    row = dict(first=span.first, frames=span.frames, kind=span.kind)
                    if span.kind == "data":
                        row.update(wav=wave_name(index), pcm_sha256=hashlib.sha256(span.pcm).hexdigest())
                        archive.writestr(row["wav"], wave_bytes(span.pcm, self.rate))
                    rows.append(row)
                manifest = dict(format="akashic-packet-recording/1", direction=self.direction,
                                clock=self.clock, rate=self.rate, first=self.first, end=self.end,
                                port=self.port, source=self.source,
                                levels=asdict(self.levels), packet=self.packet.manifest() if self.packet else None,
                                spans=rows)
                archive.writestr("manifest.json", json.dumps(manifest, indent=2)+"\n")
            temp.flush()
            os.fsync(temp.fileno())
            os.link(temp.name, path)

    @classmethod
    def load(cls, path):
        with zipfile.ZipFile(path) as archive:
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
                   tuple(spans), Levels(**meta["levels"]), packet, meta["port"], meta["source"])

    def describe(self):
        lines = [self.direction.upper()]
        if self.packet:
            p = self.packet
            lines[0] += f"  {p.sender or '?'} > {p.destination or '?'}  port {p.port}, source {p.source}"
            lines.append(f"Frame ({len(p.raw)} bytes)  {p.raw.hex(' ')}")
            lines.append(f"Monotonic observation time  {p.arrival_ns} ns")
            if p.sample is not None:
                label = "Last generated sample" if p.direction == "tx" else "Frame completed at sample"
                lines.append(f"{label}  {p.sample} on clock {p.clock}")
            else:
                lines.append("External modem supplied frame timing only")
        else:
            lines[0] += f"  port {self.port}, source {self.source}"
        if self.clock is not None:
            lines.append(f"Clock {self.clock}  {self.rate} Hz  [{self.first}, {self.end})")
            for i, span in enumerate(self.spans):
                detail = "  "+wave_name(i) if span.kind == "data" else ""
                lines.append(f"  {span.kind:11} [{span.first}, {span.first+span.frames}){detail}")
            m = self.levels
            lines.append(f"{m.count} observed samples  peak {m.peak}  RMS {m.rms:.3f}  "
                         f"mean {m.mean:.3f}  full-scale samples {m.rails}")
        return "\n".join(lines)
