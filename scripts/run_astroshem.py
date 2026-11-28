import logging
import sys
from pathlib import Path
from zoneinfo import reset_tzpath


def _block_network(event: str, _args: tuple) -> None:
    if event in {"socket.connect", "socket.getaddrinfo"}:
        raise RuntimeError(f"Packaged smoke test attempted network access ({event})")


def _smoke_test(directory: Path) -> int:
    logging.basicConfig(filename=directory / "smoke.log", encoding="utf-8", level=logging.INFO)
    logging.info("Starting AstroShem packaged smoke test")
    reset_tzpath(())  # Use the bundled tzdata even when the OS provides zone info.
    sys.addaudithook(_block_network)
    try:
        from PyQt6.QtCore import qInstallMessageHandler

        from astroshem.app import main

        previous_handler = qInstallMessageHandler(lambda _type, _context, message: logging.warning("Qt: %s", message))
        try:
            return main(smoke_directory=directory)
        finally:
            qInstallMessageHandler(previous_handler)
    except Exception:
        logging.exception("AstroShem startup failed")
        return 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--smoke-test"]:
        if len(sys.argv) != 3:
            raise SystemExit("Usage: AstroShem --smoke-test <temporary directory>")
        raise SystemExit(_smoke_test(Path(sys.argv[2]).resolve()))

    from astroshem.app import main

    raise SystemExit(main())
