# -*- coding: utf-8 -*-
"""
Crash-safe JSON file helpers.

- atomic_write_json: write to a unique temp file in the same directory, fsync,
  then os.replace() so readers never see a half-written file.
- load_json_safe: on corruption, move the bad file aside to
  `<path>.corrupt.<timestamp>` (instead of silently overwriting it later with
  empty data) and return the provided default.
"""
import json
import logging
import os
import time

logger = logging.getLogger(__name__)


def atomic_write_json(path, data, ensure_ascii=False, indent=2):
    tmp_path = f"{path}.tmp.{os.getpid()}.{int(time.time() * 1000)}"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=ensure_ascii, indent=indent)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, path)


def load_json_safe(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as e:
        backup = f"{path}.corrupt.{int(time.time())}"
        try:
            os.replace(path, backup)
            logger.error("JSON file %s is corrupt (%s); moved aside to %s", path, e, backup)
        except OSError:
            logger.error("JSON file %s is corrupt (%s) and could not be backed up", path, e)
        return default
    except OSError as e:
        logger.error("Cannot read %s: %s", path, e)
        return default
