"""Command-line entry point: ``uv run sdf <command>``."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import DEFAULT_CONFIG, Settings


def _settings(args: argparse.Namespace) -> Settings:
    return Settings.load(args.config).with_raw_dir(args.data_dir)


def cmd_validate(args: argparse.Namespace) -> None:
    from .pipeline import ForecastPipeline

    report = ForecastPipeline(_settings(args)).validate()
    print(report.to_markdown())
    report.raise_on_error()


def cmd_run(args: argparse.Namespace) -> None:
    from .runner import Runner

    Runner(_settings(args)).run(steps=args.steps)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sdf", description="Stay demand forecasting (Azar 1404).")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="YAML config file")
    parser.add_argument("--data-dir", type=Path, default=None, help="folder with the three CSV files")
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("validate", help="check the raw data assumptions").set_defaults(func=cmd_validate)
    steps = ("eda", "backtest", "evaluate", "forecast", "export", "report")
    for name in steps:
        p = sub.add_parser(name, help=f"run the '{name}' step (and what it needs)")
        p.set_defaults(func=cmd_run, steps=(name,))
    sub.add_parser("all", help="run every step end to end").set_defaults(func=cmd_run, steps=steps)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args.func(args)


if __name__ == "__main__":
    main()
