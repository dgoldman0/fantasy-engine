# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Check the guest serial transport against a live offline Dire Wolf TNC."""
from radio_bench.channel import AudioCapture
from radio_reference import Reference
from radio_stations import Station, digest, receive, record
from radio_tnc import exchange


def test_serial_tnc_both_directions(tmp_path):
    ref = Reference(tmp_path)
    station = Station("N0CALL", 1, 48000)
    peer = Station("N0CALL", 2, 48000)
    incoming = peer.encode("N0CALL", 1, b"serial rx\x00\xc0\xdb")
    outgoing = station.encode("N0CALL", 2, b"serial tx\xdb\xc0\x00")
    pcm = peer.transmit(incoming, lead=32, trail=8) + bytes(48000)
    def reply(request):
        assert station.kiss_receive(request) == incoming
        return station.kiss_write(outgoing)

    wire, sent, output = exchange(tmp_path, ref, pcm, reply, len(outgoing))
    assert receive(peer, AudioCapture(output, 48000)) == [outgoing]
    assert ref.decode(output, 48000, 1) == [outgoing]
    record("direwolf-kiss", dict(received_frame=incoming.hex(), sent_frame=outgoing.hex(),
                                 serial_in=wire.hex(), serial_out=sent.hex(),
                                 input_pcm_sha256=digest(pcm), output_pcm_sha256=digest(output),
                                 output_frames=len(output)//2))
