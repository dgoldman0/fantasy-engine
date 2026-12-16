\ SPDX-FileCopyrightText: 2026 Daniel Goldman
\ SPDX-License-Identifier: Apache-2.0
\ Time from a borrowed PCM block through dequeue of any complete AX.25 frame.
\ The caller supplies the fixture's storage, output slots and sampling cadence.
\ Each dequeued descriptor owns its bytes until the host verifies all the slots.
VARIABLE T-STEP                 \ rate times callback period in milliseconds
VARIABLE T-OUTPUT-NEXT

: T-INIT ( rate period-ms -- )
    OVER * T-STEP ! >R
    T-PACKET T-ROOM T-RING T-RING-BYTES R@ T-RX AFSK-RX-INIT THROW
    SAMPLE-S16LE 1 SAMPLE-REAL R> T-CLOCK T-STREAM SAMPLE-INIT THROW
    6 1 T-QUEUE 1 FRAME-PORT-BYTES FRAME-PORT-INIT THROW
    T-OUTPUT T-OUTPUT-NEXT ! ;

: T-DELIVER ( -- )
    T-OUTPUT-NEXT @ DUP T-OUTPUT-END U< 0= IF -409 THROW THEN >R
    R@ FRAME-DESC-SIZE + T-ROOM 0 T-CLOCK 0 R@ FRAME-INIT THROW
    T-RX AFSK-RX-NEXT @ 1- T-RX AFSK-RX-CLOCK @ R@ FRAME-SAMPLE!
    T-RX T-UI R> T-QUEUE AX25-PORT-OFFER THROW
    T-ROOM T-QUEUE FRAME-TAKE THROW DROP
    T-SLOT-BYTES + T-OUTPUT-NEXT !
    T-RX HDLC-RELEASE ;

: T-RECEIVE ( pcm bytes first-index -- )
    T-STREAM T-BLOCK SAMPLE-PUBLISH THROW
    0 BEGIN
        T-BLOCK OVER T-RX AFSK-RX-BLOCK THROW +
        T-RX FRAME-BUFFER-READY? IF T-DELIVER THEN
        DUP T-BLOCK SAMPLE.FRAMES @ =
    UNTIL DROP ;

: T-TIME ( pcm bytes first-index -- cycles )
    PERF-CYCLES >R T-RECEIVE PERF-CYCLES R> - ;
: T-COUNTER-COST ( -- cycles ) PERF-CYCLES >R PERF-CYCLES R> - ;

: T-INPUT ( block-number -- pcm bytes first-index )
    DUP T-STEP @ * 1000 / SWAP 1+ T-STEP @ * 1000 / ( first end )
    OVER - 2* OVER 2* T-PCM + SWAP ROT ;

: T-MEASURE-BLOCK ( block-number -- )
    DUP T-INPUT T-TIME SWAP 2* CELLS T-TRACE + DUP >R !
    T-OUTPUT-NEXT @ T-OUTPUT - T-SLOT-BYTES / R> CELL+ ! ;

: T-PLAY ( blocks -- ) 0 ?DO I T-MEASURE-BLOCK LOOP ;

: T-REPORT ( -- )
    ." consumed " T-STREAM SAMPLE.NEXT @ . T-RX AFSK-RX-NEXT @ . CR
    T-OUTPUT BEGIN DUP T-OUTPUT-NEXT @ U< WHILE
        ." packet " DUP FRAME.DATA @ . DUP FRAME.LENGTH @ .
        DUP FRAME.SAMPLE-INDEX @ . DUP FRAME.SAMPLE-CLOCK @ . DUP FRAME.SAMPLED? @ . CR
        T-SLOT-BYTES +
    REPEAT DROP ." stack " DEPTH . CR ;
