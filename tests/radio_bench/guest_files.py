# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""Transfer exact file bytes between the bench and a private KDOS RAM volume."""
from contextlib import ExitStack, contextmanager


@contextmanager
def operation_limit(guest, operations):
    previous, guest.call_steps = guest.call_steps, operations
    try:
        yield
    finally:
        guest.call_steps = previous


def checked(word, status):
    if status:
        raise ValueError(f"{word} returned guest status {status}")


class GuestFiles:
    def __init__(self, guest, stack, volume):
        self.g, self.stack, self.volume = guest, stack, volume
        self.names = {}

    def path(self, name):
        if name not in self.names:
            raw = name.encode()
            addr = self.g.put(raw)
            self.stack.callback(self.g.call, "FREE", addr, results=0)
            self.names[name] = (addr, len(raw), self.volume)
        return self.names[name]

    @contextmanager
    def descriptor(self, name):
        fd = self.g.call("VFS-OPEN", *self.path(name))
        if not fd:
            raise OSError(f"KDOS could not open {name}")
        try:
            yield fd
        finally:
            checked("VFS-CLOSE?", self.g.call("VFS-CLOSE?", fd))

    def read(self, name):
        with self.descriptor(name) as fd:
            size = self.g.call("VFS-SIZE", fd)
            data = self.g.reserve(size)
            try:
                checked("VFS-READ-EXACT", self.g.call("VFS-READ-EXACT", data, size, fd))
                return self.g.read(data, size)
            finally:
                self.g.call("FREE", data, results=0)

    def write(self, name, data):
        if not self.g.call("VFS-CREATE", *self.path(name)):
            raise OSError(f"KDOS could not create {name}")
        with self.descriptor(name) as fd:
            addr = self.g.put(data)
            try:
                checked("VFS-WRITE-EXACT", self.g.call("VFS-WRITE-EXACT", addr, len(data), fd))
            finally:
                self.g.call("FREE", addr, results=0)


@contextmanager
def mounted(guest, payload_bytes):
    # Leave room for page tables and the old and new RAM-file allocations
    # during a grow. KDOS releases the entire private arena on unmount.
    capacity = (256 << 10) + 4 * payload_bytes
    arena, err = guest.call("ARENA-NEW", capacity, guest.call("A-XMEM"), results=2)
    checked("ARENA-NEW", err)
    volume, err = guest.call("VFS-NEW", arena, guest.call("VFS-RAM-BINDING"), 0, results=2)
    if err:
        guest.call("ARENA-DESTROY", arena, results=0)
        checked("VFS-NEW", err)
    with ExitStack() as stack:
        stack.callback(guest.call, "VFS-DESTROY", volume, results=0)
        yield GuestFiles(guest, stack, volume)
