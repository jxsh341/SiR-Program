"""The checkpoint store (CTR-PERSIST-1) and the independent scorer.

`persistence.py` writes versioned checkpoint blobs to disk atomically.
`evaluation.py` scores from environment ground truth only — it never reads the
coordinator's beliefs, its explanations, or the ALS/Icarus internals — and it
runs the learning-verification probe (CTR-EVAL-1) that decides whether an
update is actually learning.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from typing import Any, Dict, List, Optional

CHECKPOINT_SCHEMA = "m1_checkpoint.v1"


class CheckpointStore:
    """A tiny, atomic, versioned checkpoint store on the filesystem."""

    def __init__(self, root: str):
        self.root = root
        os.makedirs(self.root, exist_ok=True)

    def put(self, checkpoint_id: str, checkpoint: Dict[str, Any]) -> str:
        payload = dict(checkpoint)
        payload["schema_version"] = payload.get("schema_version", CHECKPOINT_SCHEMA)
        body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        payload["content_hash"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
        path = os.path.join(self.root, f"{checkpoint_id}.json")
        fd, tmp = tempfile.mkstemp(dir=self.root, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, sort_keys=True, indent=1)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return path

    def get(self, checkpoint_id: str) -> Dict[str, Any]:
        path = os.path.join(self.root, f"{checkpoint_id}.json")
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        stored = payload.pop("content_hash", None)
        body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        expected = hashlib.sha256(body.encode("utf-8")).hexdigest()
        if stored is not None and stored != expected:
            raise ValueError(f"checkpoint {checkpoint_id} failed its content hash")
        return payload

    def list_ids(self) -> List[str]:
        return sorted(
            f[:-5] for f in os.listdir(self.root) if f.endswith(".json")
        )
