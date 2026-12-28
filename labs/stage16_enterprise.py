"""Stage 16 · Enterprise Assembly: Idempotent Multi-Channel REST Publishing & Backoff Retry."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from labs._bootstrap import check, finish, header


class MockChannelReceiver:
    def __init__(self, fail_first_n: int = 1) -> None:
        self.fail_left = fail_first_n
        self.seen_keys: set[str] = set()
        self.delivered: list[str] = []

    def post(self, idempotency_key: str, body: str) -> int:
        if self.fail_left > 0:
            self.fail_left -= 1
            return 503
        if idempotency_key in self.seen_keys:
            return 200  # Idempotent replay
        self.seen_keys.add(idempotency_key)
        self.delivered.append(body)
        return 201


def publish_with_retry(receiver: MockChannelReceiver, article_id: str, channel: str, body: str, max_attempts: int = 3) -> tuple[int, int]:
    key = hashlib.sha256(f"{article_id}:{channel}".encode()).hexdigest()[:16]
    for attempt in range(1, max_attempts + 1):
        code = receiver.post(key, body)
        if code in (200, 201):
            return code, attempt
    return 503, max_attempts


def main() -> None:
    header(16, "Enterprise Integration & Idempotent Publishing",
           official="Idempotency-Key + 5xx Backoff Retry",
           start="Verify transient 503 recovery and duplicate-free idempotent replay")

    rx = MockChannelReceiver(fail_first_n=1)
    code1, attempts1 = publish_with_retry(rx, "art-99", "webhook-main", "Gold flash brief")
    code2, attempts2 = publish_with_retry(rx, "art-99", "webhook-main", "Gold flash brief")

    check("Transient 503 recovers on retry attempt 2", code1 == 201 and attempts1 == 2)
    check("Idempotent replay returns 200 without duplicate delivery", code2 == 200 and attempts2 == 1 and len(rx.delivered) == 1)
    finish()


if __name__ == "__main__":
    main()
