# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Wire two managed MegaPad playback devices to independent virtual captures."""
from contextlib import ExitStack, contextmanager
import os
import subprocess
import wave

from host_audio.pipewire import PipeWireCapture
from radio_live import CONFIG, stop, until


@contextmanager
def clocked_pair(directory, left, right, helper):
    env = {**os.environ, "XDG_RUNTIME_DIR": str(directory), "PIPEWIRE_RUNTIME_DIR": str(directory),
           "PIPEWIRE_REMOTE": "pipewire-0", "XDG_CONFIG_HOME": str(directory),
           "XDG_STATE_HOME": str(directory)}
    with ExitStack() as stack:
        log = stack.enter_context((directory / "audio.log").open("w"))

        def launch(args):
            process = subprocess.Popen(args, env=env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=log)
            stack.callback(stop, process)
            return process

        server = launch(["pipewire", "-c", str(CONFIG)])
        until(lambda: (directory / "pipewire-0").is_socket(), "private graph", [server])

        def port(direction, name):
            ports = subprocess.run(["pw-link", direction], env=env, capture_output=True, text=True,
                                   timeout=2, check=True).stdout.splitlines()
            return next((p.strip() for p in ports if p.strip().startswith(name + ":")), None)

        def capture(station, name):
            station.input.detach(station.clock)
            return stack.enter_context(PipeWireCapture(
                station.input, name=name, channels=1, max_block_frames=station.block,
                queue_frames=station.rate*3, environment=env, helper=helper))

        left_input = capture(left, "left-input")
        right_input = capture(right, "right-input")

        def bind_output(station, name, peer, peer_name):
            process = None
            count = 0

            def submit(pcm, rate, channels):
                nonlocal process, count
                assert process is None or process.poll() == 0
                count += 1
                node = f"{name}-{count}"
                path = directory / f"{node}.wav"
                with wave.open(str(path), "wb") as wav:
                    wav.setparams((channels, 2, rate, 0, "NONE", "PCM"))
                    wav.writeframes(pcm)
                process = launch(["pw-cat", "--playback", "--target", "0", "--latency", str(station.block),
                                  "-P", "{ node.name = " + node + " adapter.auto-port-config = "
                                  "{ mode = dsp position = preserve } }", str(path)])
                children = (server, process, peer.process)
                out = until(lambda: port("-o", node), "guest playback port", children)
                inp = until(lambda: port("-i", peer_name), "peer capture port", children)
                subprocess.run(["pw-link", out, inp], env=env, check=True, timeout=2)
                return True

            def playing():
                if process is None:
                    return False
                result = process.poll()
                if result not in (None, 0):
                    raise OSError(f"clocked output exited with {result}")
                return result is None

            device = station.output
            device.on_submit = submit
            device.on_playing = playing
            device.on_stop = lambda: stop(process) if process is not None else None
            stack.callback(device.release_host_sink)

        bind_output(left, "left-output", right_input, "right-input")
        bind_output(right, "right-output", left_input, "left-input")
        try:
            yield left_input, right_input
        except Exception:
            log.flush()
            print((directory / "audio.log").read_text()[-3000:])
            raise
