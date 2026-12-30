<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# The ext4 driver

Akashic includes a full `ext4`/JBD2 filesystem driver written in Forth (~32,000 lines under `utils/fs/drivers/vfs-ext4.f`) running on MegaPad-64 under KDOS. Fantasy Engine uses it for both the read-only system volume (holding pre-tokenized `.ft` Akashic modules) and the read-write user volume (holding documents, Practices, applet records, and the keyring). Because volumes follow standard `ext4`, Linux hosts can inspect, back up, and check any machine's disk images directly with `e2fsprogs` (`e2fsck`, `debugfs`).

## Bindings and volume profile

The driver exposes two mount bindings:

- **`EXT4-BINDING` (`EXT4-NEW`):** Read-only mount supporting 1, 2, or 4 KiB blocks and 128- or 256-byte inodes. Reads linear and HTree-indexed directories, extent trees and legacy indirect block maps, sparse files, symlinks, extended attributes (including POSIX ACLs), special-file metadata, and `VFS-STATFS`.
- **`EXT4-STAGED-WRITE-BINDING` (`EXT4-STAGED-WRITE-NEW`):** Crash-safe read-write mount supporting the exact profile `akashic-ext4-rw-v1` (1 KiB blocks, 256-byte inodes, JBD2 journal, `orphan_file`, `metadata_csum`). Designed for exclusive single-writer access per mounted volume.

## Integrity guarantees

### Mount-time block-ownership validation
An `ext4` volume maintains two representations of allocated space: per-inode block maps (extent trees) and block allocation bitmaps. Linux's kernel driver trusts the bitmaps at runtime and delegates cross-checking to offline `e2fsck`. Because Fantasy Engine has no offline repair tool inside the guest, Akashic's driver enforces consistency itself:

- Before the first write on a mounted volume, the driver walks every inode and fixed metadata structure, checking that the block bitmaps mark exactly the blocks owned by those structures and that every block is owned once. Any discrepancy causes the driver to refuse all writes on that mount.
- Before committing any subsequent transaction, the driver checks the transaction's delta: freed blocks must be marked allocated and owned once by the old map, newly allocated blocks must be marked free, and the resulting map must differ by exactly the allocated and freed set.

### Hardware CRC32C and strict feature admission
Every `ext4` metadata structure carries a CRC32C checksum computed via MegaPad-64's hardware CRC32C unit (the driver checks hardware presence before mounting). At mount, it validates the superblock, group descriptors, active bitmaps, backup superblocks/descriptors, and journal; inodes, directory blocks, extent nodes, and xattr blocks are checked on read, and every data or extent block is checked against its allocation bitmap before use.

Feature flags are matched strictly against `akashic-ext4-rw-v1`. Any unrecognized or out-of-profile feature flag—even a `COMPAT` flag that Linux would ignore—is refused upfront with `VFS-R-UNSUPPORTED` (`EXT4-D-FEATURE`).

### JBD2 staging and caller-sized arenas
All metadata mutations are staged in memory as standard JBD2 transactions and validated before any write reaches disk. Once validated, data blocks write in place, metadata blocks and a commit block write to the JBD2 journal, and metadata checkpoints home. On mount after a crash, either binding replays committed transactions and completes multi-transaction truncations or unlinks recorded in the `orphan_file` (including unfinished operations left by Linux).

All working memory comes from caller-supplied KDOS arenas sized from the volume's geometry (one bit per block for ownership validation, plus journal table sizing). Undersized arenas return `VFS-E-NOMEM`.

## Creating a compatible volume on Linux

Create an `akashic-ext4-rw-v1` image with `mke2fs` from `e2fsprogs` 1.47.0 or later (required for `orphan_file` support):

```sh
mke2fs -t ext4 -b 1024 -I 256 -o linux \
  -O none,has_journal,ext_attr,resize_inode,dir_index,orphan_file,sparse_super,large_file,huge_file,dir_nlink,extra_isize,metadata_csum,filetype,extent,64bit,flex_bg,metadata_csum_seed \
  -E lazy_itable_init=0,lazy_journal_init=0,root_owner=0:0 \
  volume.img 64M
```

`-O none,` clears distro defaults so the feature set matches the profile exactly; `-o linux` sets the required creator OS; `root_owner=0:0` sets the root directory owner required by the writer; and the `lazy_*=0` options initialize inode tables and the journal eagerly. Populate images offline with `debugfs`:

```sh
debugfs -w -R "write notes.txt notes.txt" volume.img
```

## Mounting from Forth

### Read-only mount

KDOS block-device and volume descriptors must be zero-filled before opening:

```forth
REQUIRE utils/fs/drivers/vfs-ext4.f

CREATE bd  /BLOCK-DEVICE ALLOT   bd  /BLOCK-DEVICE 0 FILL
CREATE vol /VOLUME ALLOT         vol /VOLUME 0 FILL
bd SETTINGS-UNIT BD-OPEN-UNIT THROW
bd vol VOL-RAW THROW

524288 A-XMEM ARENA-NEW THROW CONSTANT fs-arena
fs-arena vol EXT4-NEW THROW CONSTANT fs
fs VFS-DIR

S" notes.txt" VFS-FF-READ fs VFS-OPEN? THROW CONSTANT fd
CREATE buf 1024 ALLOT
buf 1024 fd VFS-READ? THROW .
fd VFS-CLOSE? THROW
0 fs VFS-UNMOUNT THROW
```

### Staged read-write mount

Writable mounts require a journal writer arena—sized via `EXT4-WRITER-WORKSPACE-BYTES? ( max-meta max-data max-revoke fs -- bytes ior )`—and a clock word `( ctx -- epoch-ms ior )`:

```forth
REQUIRE utils/fs/drivers/vfs-ext4.f
REQUIRE utils/datetime.f

CREATE bd  /BLOCK-DEVICE ALLOT   bd  /BLOCK-DEVICE 0 FILL
CREATE vol /VOLUME ALLOT         vol /VOLUME 0 FILL
bd USER-UNIT BD-OPEN-UNIT THROW
bd vol VOL-RAW THROW

524288 A-XMEM ARENA-NEW THROW CONSTANT fs-arena
fs-arena vol EXT4-STAGED-WRITE-NEW THROW CONSTANT fs

16 16 8 fs EXT4-WRITER-WORKSPACE-BYTES? THROW
A-XMEM ARENA-NEW THROW CONSTANT writer-arena
writer-arena 16 16 8 fs EXT4-BIND-WRITER-ARENA? THROW

: now-ms  ( ctx -- epoch-ms ior )  DROP DT-NOW-MS 0 ;
' now-ms 0 fs EXT4-BIND-WRITE-CLOCK? THROW

S" log.txt" fs VFS-MKFILE? THROW DROP
S" log.txt" VFS-FF-WRITE VFS-FF-APPEND OR fs VFS-OPEN? THROW CONSTANT log
S" first entry" log VFS-WRITE-EXACT THROW
log VFS-CLOSE? THROW
0 fs VFS-UNMOUNT THROW
```

`VFS-WRITE?` commits as much of a buffer as fits in one transaction profile and returns bytes committed; `VFS-WRITE-EXACT` loops until the entire span commits. Operations exceeding the transaction profile return `VFS-E-NOSPC`. Unmounting checkpoints the journal, marks the volume clean, and releases the writer arena.

## Supported write operations

Modified parent directories must be owned by UID 0 with `setgid` clear. While an unlinked file remains open, further writes wait until its final close releases its blocks. Requests outside the supported shapes fail before writing:

- **Write (`VFS-WRITE?`, `VFS-WRITE-EXACT`):** Overwrites, appends, and sparse growth past EOF on `EXTENTS`-only files of arbitrary tree depth. Stops before any unwritten preallocated extent.
- **Truncate (`VFS-TRUNCATE`):** Sparse growth or arbitrary shrink; multi-transaction shrinks record progress in the `orphan_file`.
- **Create (`VFS-MKFILE?`, `VFS-CREATE`):** Creates empty files; promotes full single-block directories to HTree-indexed directories, splitting leaves and growing one index level.
- **Directory creation (`VFS-MKDIR`):** Creates single-block directories in single-block or indexed parents.
- **Hard link (`VFS-LINK`):** Adds a directory entry pointing to an existing inode.
- **Remove (`VFS-RM`):** Unlinks files (freeing arbitrary-depth extent trees across multiple orphan-tracked transactions when link count reaches zero and the file is closed) and removes empty single-block directories.
- **Rename (`VFS-RENAME`, `VFS-RENAME-AT`):** Moves files within or across directories, and empty directories across directories.
- **Attributes (`VFS-SETATTR`):** Updates mode, UID, GID, and `atime`/`mtime`/`ctime`.

## Crash semantics and host inspection

On crash recovery, committed transactions replay and uncommitted transactions leave prior metadata intact:

- Appending or extending writes expose new bytes only after metadata commit, so a single-transaction append lands atomically.
- In-place overwrites write data blocks directly before metadata commit, so an interrupted overwrite can leave partial 512-byte sectors. For atomic record updates, append or write-and-rename.
- Recovery writes to disk on mount; mounting a dirty image on a write-protected unit fails with a read-only error. Any post-commit write error flips the mount read-only until remounted.

Once a machine stops, MegaPad's dirty-sector storage backend has flushed every modified sector to the image file on disk (`~/.local/share/fantasy-engine/configurations/NAME/`). Inspect or check user volumes directly from Linux:

```sh
e2fsck -f -n ~/.local/share/fantasy-engine/configurations/everyday/machine-user.img
debugfs -R "ls /documents" ~/.local/share/fantasy-engine/configurations/everyday/machine-user.img
```

For full driver internals and the `akashic-ext4-rw-v1` specification, see Akashic's [vfs-ext4.md](https://github.com/dgoldman0/akashic/blob/main/docs/utils/fs/drivers/vfs-ext4.md) and [ext4-compatibility-profile.md](https://github.com/dgoldman0/akashic/blob/main/docs/utils/fs/ext4-compatibility-profile.md).
