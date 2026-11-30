"""Entry point and command-line flags."""

import argparse
from collections.abc import Sequence

from duskit import __version__


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="duskit", description="Duskit desktop creature."
    )
    parser.add_argument("--version", action="version", version=f"duskit {__version__}")
    parser.parse_args(argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
