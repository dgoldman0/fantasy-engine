\ SPDX-FileCopyrightText: 2026 Daniel Goldman
\ SPDX-License-Identifier: Apache-2.0
\ Workshop starter: Uroko tasks placed on LM-1 on Leviathan.
\
\ Try in Console:
\   :build /lm1-task-demo.f
\   :load /lm1-task-demo.f
\   10 W' TRIANGLE TASK AWAIT . .
\   3 4 W' CUBE-SUM TASK AWAIT . .

PROVIDED workshop-lm1-task-demo

U: TRIANGLE ( n: n -- r: n ) DUP 1+ * 2 / ;
U: CUBE-SUM ( a: n b: n -- r: n ) DUP DUP * * SWAP DUP DUP * * + ;
