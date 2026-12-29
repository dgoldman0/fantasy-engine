\ SPDX-FileCopyrightText: 2026 Daniel Goldman
\ SPDX-License-Identifier: Apache-2.0
\ Workshop starter: typed Uroko words compiled to .ft and run via TASK/AWAIT.
\
\ Try in Console:
\   :build /hello-uroko.f
\   :load /hello-uroko.f
\   7 W' SQUARE TASK AWAIT . .

PROVIDED workshop-hello-uroko

U: DOUBLE ( n: n -- r: n ) DUP + ;
U: SQUARE ( n: n -- r: n ) DUP * ;
