"""dory/__main__.py — Entry point for `pythonw dory/__main__.py`."""

from __future__ import annotations

import asyncio
import sys


def main() -> None:
    # Lazy import so startup errors surface cleanly
    from dory.core.logging import configure_logging

    configure_logging()

    from dory.core.logging import get_logger

    log = get_logger(__name__)
    log.info("Dory starting", extra={"python": sys.version})

    from dory.core.daemon import run_daemon

    asyncio.run(run_daemon())


if __name__ == "__main__":
    main()
