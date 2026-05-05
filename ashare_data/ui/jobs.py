from __future__ import annotations

import traceback
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime
from threading import RLock
from typing import Any, Callable


@dataclass
class JobSnapshot:
    job_id: str
    name: str
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    result: Any = None
    error: str | None = None

    @property
    def elapsed_seconds(self) -> float | None:
        if self.started_at is None:
            return None
        end = self.finished_at or datetime.utcnow()
        return round((end - self.started_at).total_seconds(), 2)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["elapsed_seconds"] = self.elapsed_seconds
        return payload


class JobManager:
    def __init__(self, max_workers: int = 2) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._lock = RLock()
        self._jobs: dict[str, JobSnapshot] = {}
        self._futures: dict[str, Future] = {}

    def submit(self, name: str, func: Callable[[], Any]) -> dict[str, Any]:
        job_id = uuid.uuid4().hex[:12]
        snapshot = JobSnapshot(
            job_id=job_id,
            name=name,
            status="PENDING",
            started_at=None,
            finished_at=None,
        )
        with self._lock:
            self._jobs[job_id] = snapshot

        future = self._executor.submit(self._run, job_id, func)
        with self._lock:
            self._futures[job_id] = future
        return self.get(job_id)

    def _run(self, job_id: str, func: Callable[[], Any]) -> None:
        with self._lock:
            job = self._jobs[job_id]
            job.status = "RUNNING"
            job.started_at = datetime.utcnow()
        try:
            result = func()
        except Exception:
            with self._lock:
                job = self._jobs[job_id]
                job.status = "FAILED"
                job.finished_at = datetime.utcnow()
                job.error = traceback.format_exc(limit=8)
        else:
            with self._lock:
                job = self._jobs[job_id]
                job.status = "SUCCESS"
                job.finished_at = datetime.utcnow()
                job.result = result

    def get(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            if job_id not in self._jobs:
                raise ValueError(f"Unknown job_id: {job_id}")
            return self._jobs[job_id].to_dict()

    def list_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            jobs = list(self._jobs.values())[-limit:]
            return [job.to_dict() for job in reversed(jobs)]


JOB_MANAGER = JobManager()
