\ SPDX-FileCopyrightText: 2026 Daniel Goldman
\ SPDX-License-Identifier: Apache-2.0
\ Workshop starter: load the read-only shipped search/sliding-puzzle.f
\ library and solve a 3x3 8-puzzle with MegaPad's tile-engine linear scorer.
\
\ Try in Console:
\   :load /sliding-puzzle-demo.f
\   SOLVE-8PUZZLE . .

PROVIDED workshop-sliding-puzzle-demo

REQUIRE search/sliding-puzzle.f

HEX
687524031 CONSTANT _WPD-START
DECIMAL

VARIABLE _WPD-BUF
VARIABLE _WPD-WS
CREATE _WPD-RES-RAW SSEARCH-RESULT-SIZE 8 + ALLOT
: _WPD-RES  ( -- addr )  _WPD-RES-RAW 7 + 7 INVERT AND ;

\ Solve start board [1 3 _ / 4 2 5 / 7 8 6] (optimal depth 4) via
\ SSEARCH-BEST-FIRST + SSEARCH-KERNEL-LINEAR on the tile engine.
: SOLVE-8PUZZLE  ( -- depth goal? )
    1024 8 64 64 SSEARCH-WS-BYTES DUP ALLOCATE THROW _WPD-BUF !
    _WPD-BUF @ SWAP 1024 8 64 64 SSEARCH-WS-INIT
    IF DROP _WPD-BUF @ FREE -1 0 EXIT THEN
    _WPD-WS !
    _WPD-START 500 4 _WPD-WS @ _WPD-RES PUZZLE-SOLVE-BEST-FIRST
    _WPD-BUF @ FREE
    0 _WPD-BUF ! 0 _WPD-WS !
    SSEARCH-S-GOAL <> IF -1 0 EXIT THEN
    _WPD-RES SSEARCH-RES.DEPTH@
    _WPD-RES SSEARCH-RES.STATE@ PUZZLE-GOAL = ;
