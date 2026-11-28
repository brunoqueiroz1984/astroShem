import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke-test an AstroShem archive after extracting it.")
    parser.add_argument("archive", type=Path)
    parser.add_argument("executable", type=Path, help="Executable path relative to the extracted archive")
    args = parser.parse_args()

    with TemporaryDirectory(prefix="astroshem-") as temporary_directory:
        root = Path(temporary_directory)
        subprocess.run(["tar", "-xf", str(args.archive.resolve()), "-C", str(root)], check=True)
        data_directory = root / "smoke-data"
        data_directory.mkdir()
        log = data_directory / "smoke.log"
        try:
            subprocess.run(
                [str(root / args.executable), "--smoke-test", str(data_directory)],
                cwd=root,
                check=True,
                timeout=90,
            )
        finally:
            if log.is_file():
                print(log.read_text(encoding="utf-8"), end="", flush=True)
            else:
                print("AstroShem exited or timed out before writing its smoke log.", flush=True)
        if not log.is_file():
            raise SystemExit(1)


if __name__ == "__main__":
    main()
