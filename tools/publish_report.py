"""Publish a private report atomically while preserving its source history."""

import os
import tempfile
from pathlib import Path


def publish_report(source: Path, output: Path, report: str, *other_inputs: Path | None) -> None:
    inputs = (source, *other_inputs)
    if output.is_symlink() or (output.exists() and any(
        item is not None and output.samefile(item) for item in inputs
    )):
        raise ValueError("choose a separate regular file for the report")
    if source.is_dir() and output.resolve().is_relative_to(source.resolve()):
        raise ValueError("save the report outside the source directory")
    pending = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=output.parent, delete=False
        ) as stream:
            pending = Path(stream.name)
            stream.write(report)
            stream.flush()
            os.fsync(stream.fileno())
        pending.replace(output)
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)
