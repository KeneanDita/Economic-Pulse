"""File-based storage for ingestion output.

* :class:`RawStore` archives every response verbatim, append-only. A snapshot is never
  overwritten; a re-fetch that returns byte-identical content is not stored twice.
* :class:`TidyStore` holds the current, de-duplicated tidy table per series. Merging is
  idempotent: running ingestion again yields the same rows, and revised source values
  replace old ones (the old value remains recoverable from the raw snapshots).
"""

from __future__ import annotations

import base64
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from economic_pulse.ingestion.http import RawResponse
from economic_pulse.ingestion.schema import (
    empty_observations,
    normalize_news,
    normalize_observations,
)


def _content_hash(responses: list[RawResponse]) -> str:
    h = hashlib.sha256()
    for r in responses:
        h.update(r.url.encode())
        h.update(json.dumps(r.params, sort_keys=True, default=str).encode())
        h.update(r.content)
    return h.hexdigest()


def _encode_body(content: bytes) -> dict:
    try:
        return {"encoding": "json", "body": json.loads(content)}
    except ValueError:
        pass
    try:
        return {"encoding": "text", "body": content.decode("utf-8")}
    except UnicodeDecodeError:
        return {"encoding": "base64", "body": base64.b64encode(content).decode("ascii")}


def _decode_body(item: dict) -> bytes:
    if item["encoding"] == "json":
        return json.dumps(item["body"]).encode()
    if item["encoding"] == "text":
        return item["body"].encode("utf-8")
    return base64.b64decode(item["body"])


@dataclass(frozen=True)
class SnapshotResult:
    path: Path
    created: bool  # False if identical content was already the latest snapshot


class RawStore:
    def __init__(self, raw_dir: Path) -> None:
        self.raw_dir = raw_dir

    def series_dir(self, source: str, slug: str) -> Path:
        return self.raw_dir / source / slug

    def latest(self, source: str, slug: str) -> Path | None:
        files = sorted(self.series_dir(source, slug).glob("*.json"))
        return files[-1] if files else None

    def save(
        self, source: str, slug: str, responses: list[RawResponse], extra: dict | None = None
    ) -> SnapshotResult:
        digest = _content_hash(responses)
        latest = self.latest(source, slug)
        if latest is not None and latest.stem.endswith(digest[:16]):
            return SnapshotResult(latest, created=False)

        directory = self.series_dir(source, slug)
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        path = directory / f"{stamp}_{digest[:16]}.json"
        payload = {
            "source": source,
            "series": slug,
            "saved_at": datetime.now(UTC).isoformat(),
            "sha256": digest,
            "extra": extra or {},
            "responses": [
                {
                    "url": r.url,
                    "params": r.params,
                    "status": r.status,
                    "fetched_at": r.fetched_at.isoformat(),
                    **_encode_body(r.content),
                }
                for r in responses
            ],
        }
        # "x" mode: fail loudly rather than ever overwrite an existing snapshot.
        with path.open("x", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, default=str)
        return SnapshotResult(path, created=True)

    @staticmethod
    def load(path: Path) -> list[RawResponse]:
        """Rebuild the responses of a snapshot, e.g. to re-parse history after a parser fix."""
        payload = json.loads(path.read_text(encoding="utf-8"))
        return [
            RawResponse(
                url=item["url"],
                params=item["params"],
                status=item["status"],
                content=_decode_body(item),
                fetched_at=datetime.fromisoformat(item["fetched_at"]),
            )
            for item in payload["responses"]
        ]


@dataclass(frozen=True)
class MergeResult:
    rows_total: int
    rows_added: int
    rows_revised: int


class TidyStore:
    def __init__(self, interim_dir: Path) -> None:
        self.obs_dir = interim_dir / "observations"
        self.news_path = interim_dir / "news" / "articles.csv"

    def obs_path(self, source: str, slug: str) -> Path:
        return self.obs_dir / source / f"{slug}.csv"

    def read_observations(self, source: str, slug: str) -> pd.DataFrame:
        path = self.obs_path(source, slug)
        if not path.is_file():
            return empty_observations()
        return normalize_observations(pd.read_csv(path))

    def read_all_observations(self) -> pd.DataFrame:
        frames = [normalize_observations(pd.read_csv(p)) for p in sorted(self.obs_dir.glob("*/*.csv"))]
        frames = [f for f in frames if not f.empty]
        return pd.concat(frames, ignore_index=True) if frames else empty_observations()

    def last_date(self, source: str, slug: str) -> pd.Timestamp | None:
        df = self.read_observations(source, slug).dropna(subset=["value"])
        return None if df.empty else df["date"].max()

    def merge_observations(self, source: str, slug: str, new: pd.DataFrame) -> MergeResult:
        new = normalize_observations(new)
        old = self.read_observations(source, slug)
        key = ["series", "date"]

        joined = old.merge(new, on=key, how="outer", suffixes=("_old", "_new"), indicator=True)
        added = int((joined["_merge"] == "right_only").sum())
        both = joined[joined["_merge"] == "both"]
        changed = ~(
            (both["value_old"] == both["value_new"]) | (both["value_old"].isna() & both["value_new"].isna())
        )
        revised = int(changed.sum())

        # New values win: they are the source's latest statement about that period.
        merged = normalize_observations(
            pd.concat([old, new], ignore_index=True).drop_duplicates(key, keep="last")
        )
        if added or revised or not self.obs_path(source, slug).is_file():
            self._write_atomic(merged, self.obs_path(source, slug))
        return MergeResult(rows_total=len(merged), rows_added=added, rows_revised=revised)

    def read_news(self) -> pd.DataFrame:
        if not self.news_path.is_file():
            return normalize_news(pd.DataFrame())
        return normalize_news(pd.read_csv(self.news_path))

    def merge_news(self, new: pd.DataFrame) -> MergeResult:
        old = self.read_news()
        new = normalize_news(new)
        added = int((~new["url"].isin(old["url"])).sum())
        merged = normalize_news(pd.concat([old, new], ignore_index=True))
        if added or not self.news_path.is_file():
            self._write_atomic(merged, self.news_path)
        return MergeResult(rows_total=len(merged), rows_added=added, rows_revised=0)

    @staticmethod
    def _write_atomic(df: pd.DataFrame, path: Path) -> None:
        """Write via a temp file + rename, so a crash mid-write never leaves a corrupt table."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        df.to_csv(tmp, index=False, date_format="%Y-%m-%d" if "date" in df.columns else None)
        tmp.replace(path)
