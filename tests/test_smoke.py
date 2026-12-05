from pathlib import Path

from ledger import __version__
from ledger.cli import build_parser


def test_package_version() -> None:
    assert __version__ == "0.1.0"


def test_cli_defaults() -> None:
    args = build_parser().parse_args([])
    assert args.input == Path("data")
    assert args.output == Path("output")
