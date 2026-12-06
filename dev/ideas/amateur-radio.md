# Amateur radio

Amateur radio is a development track of its own. It is outside the first
release, and nothing in it is a release promise. Its tests run when asked
for with `--set outside`.

## What the track holds

- Akashic: packet radio on MegaPad. The track has an AX.25 codec for APRS
  paths of up to eight repeaters, HDLC framing and KISS. It has a Bell 202
  software modem and APRS messages. A durable mailbox keeps the station's
  inbox and outbox. Stations run over a KISS modem or the audio devices. A
  packet monitor records `.pktclip` archives. The plan is
  `akashic/docs/communications/AMATEUR-RADIO-PLAN.md`, and the guides sit
  beside it in `docs/communications/`.
- MegaPad: an audio input device at MMIO offset 0xC40 on both backends,
  and a helper in `host_audio/` that feeds it from a PipeWire graph.
- Fantasy Engine: the bench in `tests/radio_bench/` and the radio tests in
  `tests/`. They check Akashic's stations against Dire Wolf, an independent
  modem, over files, pipes and a private PipeWire graph. The qualification
  record is `dev/radio/qualification.md`. The evidence it cites is in
  `dev/radio/evidence/`.

## Directions still open

- Port MegaPad's audio output device from Python to native C++, as the
  audio input device is ported.
- Design audio hardware for the chip: input and output paths in RTL. The
  audio input device exists only in the emulator and the simulator, and the
  chip has no audio path.
- Compact the mailbox's segment file, so space held by removed messages
  returns. Compaction pauses the station while it runs. Design it around
  the multicore direction: the receiver keeps its own core, and compaction
  runs as background work on another.
- Make page reclamation cheaper for small commits. The mailbox commits a
  few rows at a time, and reclaiming their pages costs about as much again
  as the rows. Two candidates: the ledger work in
  `akashic/persistence/reclaim.f`, and letting the B+tree rewrite a page
  that its open proposal already owns instead of copying it again.
- Add a second modem mode. The packet monitor and its replay are written
  for Bell 202 alone.
- Qualify the physical paths: audio hardware, transmitter keying, and
  sustained recording under load.
