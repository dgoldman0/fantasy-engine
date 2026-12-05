# Offline packet-radio qualification

Two separately initialized Leviathan stations exchange binary AX.25 UI frames through an audio channel. Each station boots KDOS on its own MegaPad runtime, reads the identification record of its attached LM1, boots an assembled LM1 mailbox program and receives its reply. The radio code runs on MegaPad. Only mono signed PCM, the receiver rate and the block position cross the simulated audio link. Each receiving guest finds the flags, checks the frame and publishes its bytes to its own whole-frame queue.

## Reference exchange

N0CALL-1 and N0CALL-2 each send ten numbered frames. Each payload includes a zero byte, both KISS escape characters and an octet of all one bits. At each rate, each peer received all ten frames once and in order on clean audio, then again with seeded noise. Both frame directions and both rates together yielded 80 expected deliveries. Silence and a transmission with a deliberately wrong frame check yielded zero deliveries at either rate. Each following good frame arrived intact.

| Receiver rate | Sender | Active sample interval, end excluded | White-noise seed | Clean | Noisy | Dire Wolf, noisy |
| --- | --- | --- | --- | --- | --- | --- |
| 48,000 Hz | N0CALL-1 | 17–154537 | 262202 | 10/10 | 10/10 | 10/10 |
| 48,000 Hz | N0CALL-2 | 48–154568 | 262203 | 10/10 | 10/10 | 10/10 |
| 44,100 Hz | N0CALL-1 | 17–141988 | 262202 | 10/10 | 10/10 | 10/10 |
| 44,100 Hz | N0CALL-2 | 48–142019 | 262203 | 10/10 | 10/10 | 10/10 |

The channel generates independent uniform noise samples across the discrete baseband, from DC to half the sample rate. It scales the noise against the clean audio in the active interval, rounds and saturates each delivered sample, then measures signal energy divided by delivered error energy over the same interval. All four captures measured 18.000 dB to three decimal places. The fixture records the SHA-256 of each noisy PCM stream and the corresponding packet bytes after independent decoding. The tests regenerate the recordings in RAM. [Frozen fixture identities](../tests/fixtures/packet-audio.json)

## Independent modem and TNC

Dire Wolf 1.7 supplied three separate checks. Its `gen_packets` program generated a frame for each sample rate, and the guest and `atest -B 1200 -F 0 -h` returned the identical frame bytes. The independent decoder also recovered every numbered noisy frame and rejected the deliberately invalid checksum with repair disabled. Its hexadecimal dump includes all address flags and binary information octets.

For the serial exchange, one Dire Wolf process opened a private pseudoterminal. The guest sent and received through the ordinary NIO interface on its dedicated serial console. Dire Wolf took its incoming audio from a pipe and wrote transmitted PCM to an ALSA file backed by the null device. Its TCP listeners and service announcement were disabled. A guest waveform became an incoming KISS packet. In the reverse direction, the guest sent a different KISS packet and both the receiving guest and `atest` recovered it from the TNC's outgoing waveform. Each direction carried embedded zeros, delimiters and escapes.

The qualification used Ubuntu's amd64 `direwolf 1.7+dfsg-2build2` package, SHA-256 `dc1e9e734c8b55397a80a05ce0cced7b5b0fcec1e7ede72c9c031bba7de2f81e`. The three executable digests were `39f828de41f3afbc545b04dd73e8f1e254cd8130cb8e37a68c7ac3b1e9feae5b` for `atest`, `5d2f5821f301290a4f9a218d5e44ecb16f1dc1d2cddf3b7282b729f095af44a6` for `gen_packets` and `028ead60e7f3fc7cff7ed7f0df6f5baa7ebe3171ddba7774b3cbab45a5455623` for `direwolf`. [Dire Wolf 1.7](https://github.com/wb2osz/direwolf/tree/1.7)

## Receiver limits in the sampled conditions

Each sweep sends three distinct numbered frames at 48 kHz. The noise sweep changes only the noise amplitude. The frequency sweep changes both generated tones by the same offset while holding symbol timing fixed. The clock sweep samples the complete waveform on a uniformly faster or slower clock and keeps the nominal receiver rate at 48 kHz. The results give losses on those three-frame recordings. Physical RF performance, frequency-selective fading and interference from other transmitters require separate measurements.

| Variable | Settings in order | Frames lost out of three at each setting |
| --- | --- | --- |
| Delivered signal-to-noise ratio | +18, +6, 0, −5.80, −9.64 dB | 0, 0, 0, 3, 3 |
| Offset of both tones | −500, −250, −100, 0, +100, +250, +500 Hz | 3, 0, 0, 0, 0, 1, 3 |
| Receiver clock error | −100000, 0, +1000, +10000, +50000, +100000 ppm | 3, 0, 0, 0, 3, 3 |

The two lowest noise settings requested −6 and −12 dB. Saturation reduced the noise actually delivered to the values in the table. Mixed-rate checks separately sent a station packet through the guest's 64-tap, 32-phase converter in each direction between 44.1 and 48 kHz. Both peers recovered their original packet.

## Live-audio timing

At 48 kHz, a 100 MHz MP64 core has 100,000 cycles per 48-sample block. The instruction emulator measured 33,027 cycles to transmit the block and 128,549 to receive it. Reception took 1.285 ms for one millisecond of prepared audio. The optional 48-to-44.1 kHz converter took 271,056 cycles for 48 input samples in a separate measurement. The two-station exchange qualifies offline decoding. Sustained live reception still needs a receive path that meets the audio deadline.

## Reproduction

Use a workspace with sibling Fantasy Engine, Akashic, MegaPad and LM1 checkouts. Build the matching MegaPad native simulator and LM1 chiplet using their ordinary project builds. The LM1 qualification compares the binary's embedded source digest with the workspace sources and MegaPad link header. Install Dire Wolf with its `atest` and `gen_packets` tools on the path, or set `AKASHIC_DIREWOLF_ROOT` to a package prefix containing `usr/bin` and the extracted runtime libraries. To retain measurements, set `AKASHIC_RADIO_REPORT_DIR` to an existing directory in RAM.

From the Fantasy Engine checkout, select the component and station fixtures together. The four station interoperability and exchange files belong to the outside-release set. The command includes them alongside the general library checks.

```sh
TMPDIR=/dev/shm python3 -m fantasy_engine.testing run --set all \
  test_ax25_kiss test_hdlc test_afsk1200 test_packet_station test_rate_fir \
  test_radio_channel test_packet_exchange test_packet_rate_conversion test_direwolf
```

With the external tools missing, the selector reports their files as all skipped. The guest-to-guest exchange and the independent decoder checks have separate results.

The code qualification used Akashic `35bb7165`, MegaPad `95d0c6a3` and LM1 `800cf80c`. Selector run `20261204-231051.010-3713` passed ten packet, modem, channel and interoperability units. Run `20261204-231212.489-3a86` passed ten Akashic source and architecture units. The instruction-emulator workload has its own selector, `--set outside test_packet_modem_cycles`. It times the transmitter, receiver and rate converter on 48 input samples after 768 warm-up samples. Its single-core source build permits 250 million instructions and each of the three measurement calls permits 5 million.

The cycle benchmark passed in run `20261205-063126.634-b5fe` on Akashic `6635d730`, Fantasy Engine `ac317547`, MegaPad `95d0c6a3` and LM1 `800cf80c`. The radio closing run `20261205-063330.148-baf0` passed both Dire Wolf interoperability files and reused matching passes for the other eight radio units. The source and architecture run `20261205-063356.308-bd62` passed five units and reused the other five from run `20261204-231212.489-3a86` (Akashic `39f47180` and Fantasy Engine `5c8bd668`, both with working changes, and the same MegaPad and LM1 revisions).
