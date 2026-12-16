# SPDX-FileCopyrightText: 2026 Daniel Goldman
# SPDX-License-Identifier: Apache-2.0
"""The fantasy-engine command (PLAN.md Part 4c).

    fantasy-engine list
    fantasy-engine build NAME [--journey]
    fantasy-engine run NAME [--no-viewer] [--debug-access] [--journey]
    fantasy-engine new NAME FROM
    fantasy-engine doctor
    fantasy-engine prepare

``list`` shows the shipped configurations and the user's own, with whether
each is built.  ``build`` builds a configuration's volumes; ``run`` builds
them when what they were built from changed, serves them in MegaPad's
simulator and opens the viewer, and stops the server when the viewer
closes.  When the configuration forwards its web listener's port, ``run``
takes a port of this computer's 127.0.0.1 to forward it from, the same one
from run to run while nothing else holds it, and prints the address; the
server warns at every start that any program on this computer can reach
it there.  ``new`` copies a configuration under a new name for the user to
edit.  ``doctor`` checks what this computer needs and says what to do about
anything missing.  ``prepare`` assembles the components at the commits
``components.toml`` records and builds their native parts, which ``build``
and ``run`` also do.  ``--journey`` builds a configuration as a journey
drives it, with the Agent's scripted provider and recorded networks in
place of the real ones, and ``run --journey`` serves that build.
With ``--workspace DIR`` the commands use that workspace's checkouts as they
stand instead, which is development mode.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import components, doctor, machines


def _add_sources(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--workspace", type=Path, metavar="DIR",
        help="development mode: use the checkouts in DIR as they stand")
    parser.add_argument(
        "--components", type=Path, default=components.LOCK_FILE, metavar="FILE",
        help="the lock file to build from (default: this repository's components.toml)")
    parser.add_argument(
        "--cache-dir", type=Path, metavar="DIR",
        help="where assembled components are kept (default: ~/.cache/fantasy-engine)")


def _add_journey(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--journey", action="store_true",
        help="build it as a journey drives it: the Agent's scripted provider "
             "and recorded networks in place of the real ones")


def _add_data(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--data-dir", type=Path, metavar="DIR",
        help="where configurations' folders are kept "
             "(default: ~/.local/share/fantasy-engine)")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fantasy-engine",
        description="Build and run Fantasy Engine's configurations.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    listing = commands.add_parser(
        "list", help="show the configurations and whether each is built")
    _add_data(listing)

    build = commands.add_parser("build", help="build a configuration's volumes")
    build.add_argument("name")
    _add_journey(build)
    _add_sources(build)
    _add_data(build)

    run = commands.add_parser(
        "run", help="run a configuration, building it first when needed")
    run.add_argument("name")
    run.add_argument(
        "--no-viewer", action="store_true",
        help="serve without opening the viewer, until interrupted")
    run.add_argument(
        "--debug-access", action="store_true",
        help="let clients read the machine's memory and control it over the socket")
    _add_journey(run)
    _add_sources(run)
    _add_data(run)

    new = commands.add_parser(
        "new", help="copy a configuration under a new name to edit")
    new.add_argument("name")
    new.add_argument("original", metavar="FROM")
    _add_sources(new)
    _add_data(new)

    checkup = commands.add_parser(
        "doctor", help="check what this computer needs to build and run configurations",
        description="Check each thing this computer needs to build and run Fantasy "
                    "Engine, and say what to do about any that is missing.")
    _add_sources(checkup)

    prepare = commands.add_parser(
        "prepare", help="prepare the components at their recorded commits",
        description="Assemble each component at the commit the lock file records "
                    "and build its native parts.")
    prepare.add_argument(
        "--components", type=Path, default=components.LOCK_FILE, metavar="FILE",
        help="the lock file to build from (default: this repository's components.toml)")
    prepare.add_argument(
        "--cache-dir", type=Path, metavar="DIR",
        help="where assembled components are kept (default: ~/.cache/fantasy-engine)")
    return parser


def _trees(args: argparse.Namespace) -> machines.Trees:
    return machines.trees(workspace=args.workspace, lock_file=args.components,
                          cache_dir=args.cache_dir)


def _list(args: argparse.Namespace) -> int:
    for machine in machines.catalog(args.data_dir):
        built = machines.manifest(machine)
        kind = "own" if machine.own else "shipped"
        state = "built" if built is not None else "not built"
        title = f"  {built['title']}" if built and built.get("title") else ""
        print(f"{machine.name}  ({kind}, {state}){title}")
    return 0


def _build(args: argparse.Namespace) -> int:
    machine = machines.find(args.name, args.data_dir)
    with machines.in_use(machine):
        machines.build(machine, _trees(args), journey=args.journey)
    return 0


def _run(args: argparse.Namespace) -> int:
    machine = machines.find(args.name, args.data_dir)
    with machines.in_use(machine):
        return machines.run(machine, _trees(args), data_dir=args.data_dir,
                            viewer=not args.no_viewer, debug_access=args.debug_access,
                            journey=args.journey)


def _new(args: argparse.Namespace) -> int:
    original = machines.find(args.original, args.data_dir)
    machine = machines.new(args.name, original, _trees(args), args.data_dir)
    print(f"{machine.name}: {machine.configuration}")
    return 0


def _prepare(args: argparse.Namespace) -> int:
    trees = components.prepare(args.components, cache_dir=args.cache_dir)
    for name, tree in trees.items():
        print(f"{name}: {tree}")
    return 0


def _doctor(args: argparse.Namespace) -> int:
    return doctor.report(doctor.examine(workspace=args.workspace, lock_file=args.components,
                                        cache_dir=args.cache_dir))


_COMMANDS = {"list": _list, "build": _build, "run": _run, "new": _new, "doctor": _doctor,
             "prepare": _prepare}


def main(argv: list[str] | None = None) -> int:
    # Each line the command prints reaches a pipe or a file at once, as it
    # reaches a terminal, so whoever reads the output, a journey's driver
    # among them, learns where a machine serves while it still runs.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    args = _parser().parse_args(argv)
    # Whatever the command and the programs it starts create is the user's
    # alone; the image tool and the server also set their files' modes.
    previous = os.umask(0o077)
    try:
        return _COMMANDS[args.command](args)
    except (components.ComponentError, machines.MachineError) as error:
        print(f"fantasy-engine: {error}", file=sys.stderr)
        return 1
    finally:
        os.umask(previous)


if __name__ == "__main__":
    raise SystemExit(main())
