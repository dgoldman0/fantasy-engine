<!-- SPDX-FileCopyrightText: 2026 Daniel Goldman -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Akashic libraries

The `0.1.0` release ships **697** Forth library modules across **26** groups in the Akashic repository. Every shipped library is available in both `.f` source and `.ft` token form on Workshop's read-only system volume (`/` and `/docs`), and every other configuration bundles the exact closure required by its enrolled Practice and applets.

## Core utilities, data formats, and text

| Group | Modules | Scope |
|---|---|---|
| `utils` | 66 | Binary image framing, bitsets, bitstreams, byte buffers, CSV, datetime and POSIX TZ rules (`posix-tz.f`), JSON, YAML, TOML (`toml.f`), strings, sorting, tables, UUIDs, and the VFS stack (`fs/vfs.f`, `fs/places.f`, `fs/drivers/vfs-ext4.f`, MP64FS). Excludes `itc.f`. |
| `text` | 15 | UTF-8 decoding/encoding, grapheme clusters, cell-width tables, bidirectional text (`bidi.f`), gap buffer (`gap-buf.f`), line indexing, text layout, search, and syntax highlighting. |
| `markup` | 6 | Core scanner, XML, HTML, HTML entity decoding, Markdown (`markdown.f`), and readable-text extraction. |
| `cbor` | 2 | Concise Binary Object Representation (`cbor.f`) and DAG-CBOR (`dag-cbor.f`). |
| `css` | 2 | CSS parser (`css.f`) and style bridge (`bridge.f`). |

## Math, numerics, search, and knowledge

| Group | Modules | Scope |
|---|---|---|
| `math` | 42 | 16/32/64-bit fixed/floating-point math, FP16/BF16, SIMD tile kernels, accumulators, color spaces, Bezier curves, statistics, probability/counting, CRC/Adler32, AES, SHA-2/SHA-3, Baby Bear field, and crypto primitives. Excludes 2D geometry/signal-only modules (`filter.f`, `fp-convert.f`, `interp.f`, `mat2d.f`, `rect.f`, `regression.f`, `timeseries.f`, `vec2.f`). |
| `numeric` | 11 | Arbitrary-precision integers (`bigint.f`), decimal arithmetic (`decimal.f`), typed arrays, BLAS-1 (`blas1.f`), conjugate gradient (`cg.f`), 2D stencils, and boundary/heat solvers. |
| `search` | 2 | Generic best-first / score-guided search framework (`scored-search.f`) with tile-engine linear scoring kernels and an 8-puzzle reference solver (`sliding-puzzle.f`). |
| `knowledge` | 1 | Concept-graph data model and LM-1 managed-data bridge (`concept-map.f`). |

## Storage and persistence

| Group | Modules | Scope |
|---|---|---|
| `persistence` | 11 | Crash-safe atomic roots (`atomic-root.f`), page files, B-trees (`btree.f`), content-addressed blob and object stores, compaction, and space reclamation used by Library, Daybook, and Desk records. |

## Networking, web, syndication, and AT Protocol

| Group | Modules | Scope |
|---|---|---|
| `net` | 54 | Cooperative external-I/O reactor (`external-io.f`), HTTP/1.1 client, TLS trust registry (`tls-trust-registry.f`), DNS TXT, URL/form codecs, Base64, headers, cookies, WebSockets, delivery mailboxes, and AX.25/APRS message codecs. Excludes `ax25-port.f`. |
| `web` | 13 | Cooperative inbound HTTP/1.1 listener (`http-listener.f`), connection and router owners, request streams, response writers, content-type dispatch, and middleware powering Publishing's local site preview. |
| `syndication` | 8 | RSS, Atom, and JSON Feed parsers and writers (`atom.f`, `atom-writer.f`, `json-feed.f`, `json-feed-writer.f`, `rss.f`) plus common feed model and media metadata. |
| `atproto` | 39 | Full AT Protocol and Bluesky stack: DIDs, handles, AT-URIs, CIDs, CAR/MST/repo codecs, XRPC, session and account services, text facet/limit validation, record creation, and timeline/feed consumption. |

## Documents, media, fonts, and rendering

| Group | Modules | Scope |
|---|---|---|
| `pdf` | 17 | PDF file reader, xref/object parser, stream filters, font/CMap decoders, content-stream text extraction, image extraction, and encryption handling (`crypt.f`). |
| `media` | 9 | Document and picture abstractions, VFS-backed sources (`vfs-source.f`), page/line layout, kind detection, and stored-ZIP archive reading (`zip-stored-reader.f`). |
| `font` | 3 | TrueType font parser (`ttf.f`), glyph rasterizer (`raster.f`), and glyph cache (`cache.f`). |
| `render` | 4 | 2D pixel surface (`surface.f`) plus PNG (`png.f`) and QOI (`qoi.f`, `qoi-rows.f`) codecs. |

## Concurrency, runtime, interop, sandbox, and security

| Group | Modules | Scope |
|---|---|---|
| `concurrency` | 13 | Cooperative channels, futures, events, condition variables, guards, critical sections, coroutines, and concurrent maps. |
| `runtime` | 36 | Practice enrollment (`practice-enroll.f`), activation, policy, manifests, bindings, residents, script runner, scheduling, instance/context lifecycle, concurrency classes, and the LM-1 chiplet bridge (`chiplet-bridge.f`). |
| `interop` | 50 | Typed cross-component value model, capability descriptors, JSON/schema codecs, authority and access profiles, change feeds, and domain operation routing contracts. |
| `sandbox` | 13 | LM-1 sandbox artifact format, compiler/plan, SHA3 digests, binding table, ABI, and execution controller (`machine.f`). |
| `scripts` | 5 | Shipped Practice scripts: Publishing's announcement draft script (`delivery-draft.f`), Study's concept extractor (`study-concepts.f`), and three devtools scripts (`done.f`, `scripted.f`, `capture-note.f`). |
| `security` | 28 | Passphrase keyring (`passphrase-keyring.f`), credential vault, PBKDF2/KDF, JOSE/JWK/JWS (`ES256`, P-256), OAuth 2.0 authorization-code flow with DPoP/PKCE, and constant-time utilities. |

## UI, LIRAQ/UIDL, and Desk applets

| Group | Modules | Scope |
|---|---|---|
| `liraq` | 7 | LIRAQ declarative UI stack: UIDL core (`uidl.f`), semantic types (`uidl-semantic.f`), chrome, state tree (`state-tree.f`), expression language (`lel.f`), LCF, and profiles. |
| `tui` | 240 | Screen/region/draw primitives, input/keys, app shell (`app-shell.f`, `app-shell-apt1.f`), applet host (`applet-host/host.f`), UIDL-TUI adapter (`uidl-tui.f`), rich-terminal bridge, canonical widgets, Desk (`applets/desk/`), and the nine shipped applets (`pad`, `fexplorer`, `daybook`, `grid`, `streams`, `library`, `conceptmap`, `control`, `agent`). Excludes unshipped applets (`soundlab`, `observatory`, `worlds`, `folio`), `tui/game/`, and unshipped widgets (`status.f`, `toast.f`, `data-graphics.f`). |

## Outside 0.1.0

Ten Akashic source groups remain in the repository for post-`0.1.0` work and are excluded from shipped `0.1.0` images and Workshop's system volume: `audio`, `consensus`, `dom`, `game`, `javascript`, `node`, `radio`, `signal`, `sml`, and `store` (along with the unshipped TUI applets `soundlab`, `observatory`, `worlds`, and `folio`).

For module-by-module API signatures and per-word stack effects, inspect `/docs` inside Workshop or browse [akashic/docs/](https://github.com/dgoldman0/akashic/tree/main/docs).
