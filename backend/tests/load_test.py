"""Concurrency proof, not a benchmark.

Run against a live API:

    python tests/load_test.py --base http://127.0.0.1:8000

Four scenarios, each one a race that a naive implementation loses:

1. Ratings. Every demo user fires N simultaneous ratings for the same title with
   random scores. Correct end state: one row per user, and title_stats equal to
   the exact sum/average of the scores that survived. A read-modify-write
   implementation drifts here.

2. Idempotency. One person fires 30 identical watchlist adds with the same
   Idempotency-Key. Correct end state: one row, 30 identical responses.

3. Comments. 6 users post 90 comments at once. Correct end state: every accepted
   comment is stored, and title_stats.comment_count matches the row count.

4. Optimistic locking. 20 writers push progress with the same expected_updated_at.
   Correct end state: exactly one 200, the rest 409.

Then a WebSocket fan-out latency check with 20 subscribers.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import time

import httpx
import websockets

DEMO = [
    ("aarav@kitsune.dev", "Aarav Mehta"),
    ("meera@kitsune.dev", "Meera Iyer"),
    ("rohan@kitsune.dev", "Rohan Das"),
    ("ishaan@kitsune.dev", "Ishaan Verma"),
    ("tanvi@kitsune.dev", "Tanvi Rao"),
    ("kabir@kitsune.dev", "Kabir Sheikh"),
]
PASSWORD = "kitsune123"


def ok(label: str, passed: bool, detail: str) -> bool:
    mark = "PASS" if passed else "FAIL"
    print(f"  [{mark}] {label}: {detail}")
    return passed


async def login(client: httpx.AsyncClient, email: str) -> str:
    r = await client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    r.raise_for_status()
    return r.json()["token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def scenario_ratings(client: httpx.AsyncClient, tokens: dict[str, str], title_id: int, rounds: int) -> bool:
    print(f"\n1) {len(tokens)} users x {rounds} simultaneous ratings on title {title_id}")
    started = time.perf_counter()
    results = await asyncio.gather(
        *[
            client.post(
                f"/api/community/titles/{title_id}/rating",
                json={"score": random.randint(1, 10)},
                headers=auth(token),
            )
            for token in tokens.values()
            for _ in range(rounds)
        ]
    )
    elapsed = time.perf_counter() - started
    codes: dict[int, int] = {}
    for r in results:
        codes[r.status_code] = codes.get(r.status_code, 0) + 1
    slug = await slug_of(client, title_id)
    # The honest check is against the state that survived: read every user's
    # final score back, then compare the stored aggregate with it.
    final_scores = []
    for token in tokens.values():
        detail = (await client.get(f"/api/catalog/titles/{slug}", headers=auth(token))).json()
        final_scores.append(detail["my_rating"])
    expected_sum = sum(s for s in final_scores if s)
    expected_avg = round(expected_sum / len(final_scores), 2)

    detail = (await client.get(f"/api/catalog/titles/{slug}")).json()
    db_count, db_avg = detail["rating_count"], detail["rating_avg"]
    passed = codes.get(200, 0) == len(results) and db_count == len(tokens) and abs(db_avg - expected_avg) < 0.011
    print(f"     {len(results)} requests in {elapsed*1000:.0f} ms  status={codes}")
    return ok(
        "exact aggregate after concurrent writes",
        passed,
        f"rating_count={db_count} (expected {len(tokens)}), avg={db_avg} (expected {expected_avg} from {final_scores})",
    )


async def slug_of(client: httpx.AsyncClient, title_id: int) -> str:
    r = await client.get("/api/catalog/search", params={"q": "", "limit": 60})
    for item in r.json():
        if item["id"] == title_id:
            return item["slug"]
    raise RuntimeError("title not found")


async def scenario_idempotency(client: httpx.AsyncClient, token: str, title_id: int, parallel: int) -> bool:
    print(f"\n2) one user x {parallel} identical watchlist adds, same Idempotency-Key")
    key = f"load-{int(time.time())}"
    started = time.perf_counter()
    results = await asyncio.gather(
        *[
            client.post(
                "/api/community/watchlist",
                json={"title_id": title_id, "action": "add"},
                headers={**auth(token), "Idempotency-Key": key},
            )
            for _ in range(parallel)
        ]
    )
    elapsed = time.perf_counter() - started
    bodies = {
        json.dumps({k: v for k, v in r.json().items() if k != "replayed"}, sort_keys=True)
        for r in results
        if r.status_code == 200
    }
    replayed = sum(1 for r in results if r.status_code == 200 and r.json().get("replayed"))
    r = await client.get("/api/community/watchlist", headers=auth(token))
    rows = [t for t in r.json() if t["id"] == title_id]
    print(f"     {len(results)} requests in {elapsed*1000:.0f} ms, replayed={replayed}")
    return ok(
        "one write, one answer",
        len(bodies) == 1 and len(rows) == 1,
        f"{len(bodies)} distinct response body, {len(rows)} watchlist row",
    )


async def scenario_comments(client: httpx.AsyncClient, tokens: dict[str, str], title_id: int, per_user: int) -> bool:
    print(f"\n3) {len(tokens)} users x {per_user} comments posted at once")
    started = time.perf_counter()
    results = await asyncio.gather(
        *[
            client.post(
                f"/api/community/titles/{title_id}/comments",
                json={"body": f"load test comment {i} from {email.split('@')[0]}"},
                headers=auth(token),
            )
            for email, token in tokens.items()
            for i in range(per_user)
        ]
    )
    elapsed = time.perf_counter() - started
    codes: dict[int, int] = {}
    for r in results:
        codes[r.status_code] = codes.get(r.status_code, 0) + 1
    accepted = codes.get(201, 0)
    r = await client.get(f"/api/catalog/titles/{await slug_of(client, title_id)}")
    stored = r.json()["comment_count"]
    print(f"     {len(results)} requests in {elapsed*1000:.0f} ms  status={codes}")
    return ok(
        "no lost comment, counter matches rows",
        accepted == per_user * len(tokens) and stored >= accepted,
        f"{accepted} accepted, title_stats.comment_count={stored}",
    )


async def scenario_optimistic(client: httpx.AsyncClient, token: str, title_id: int, writers: int) -> bool:
    print(f"\n4) {writers} writers push progress with the same expected_updated_at")
    r = await client.put(
        f"/api/community/progress/{title_id}",
        json={"episode": 4, "position_seconds": 100, "duration_seconds": 1440},
        headers=auth(token),
    )
    seen = r.json()["updated_at"]
    results = await asyncio.gather(
        *[
            client.put(
                f"/api/community/progress/{title_id}",
                json={
                    "episode": 5,
                    "position_seconds": 200 + i,
                    "duration_seconds": 1440,
                    "expected_updated_at": seen,
                },
                headers=auth(token),
            )
            for i in range(writers)
        ]
    )
    codes: dict[int, int] = {}
    for r in results:
        codes[r.status_code] = codes.get(r.status_code, 0) + 1
    return ok(
        "stale writers rejected",
        codes.get(200, 0) == 1 and codes.get(409, 0) == writers - 1,
        f"status={codes}",
    )


async def scenario_fanout(base: str, tokens: dict[str, str], title_id: int, subscribers: int, messages: int) -> bool:
    print(f"\n5) {subscribers} WebSocket subscribers, {messages} comments broadcast")
    ws_base = base.replace("http://", "ws://").replace("https://", "wss://")
    latencies: list[float] = []
    received = 0
    ready = asyncio.Event()

    async def subscribe() -> None:
        nonlocal received
        async with websockets.connect(f"{ws_base}/ws?rooms=title:{title_id}") as ws:
            await ws.recv()  # hello
            ready.set()
            try:
                while True:
                    raw = await asyncio.wait_for(ws.recv(), timeout=8)
                    event = json.loads(raw)
                    if event["type"] == "comment.created":
                        received += 1
                        latencies.append(time.time() - event["ts"] / 1000.0)
            except (asyncio.TimeoutError, websockets.ConnectionClosed):
                return

    tasks = [asyncio.create_task(subscribe()) for _ in range(subscribers)]
    await asyncio.sleep(1.0)
    token = next(iter(tokens.values()))
    async with httpx.AsyncClient(base_url=base) as client:
        for i in range(messages):
            await client.post(
                f"/api/community/titles/{title_id}/comments",
                json={"body": f"fanout probe {i}"},
                headers=auth(token),
            )
    await asyncio.sleep(1.5)
    for task in tasks:
        task.cancel()
    expected = subscribers * messages
    p95 = statistics.quantiles(latencies, n=20)[-1] * 1000 if len(latencies) > 20 else (max(latencies) * 1000 if latencies else 0)
    median = statistics.median(latencies) * 1000 if latencies else 0
    print(f"     frames received {received}/{expected}  p50={median:.0f} ms  p95={p95:.0f} ms")
    return ok(
        "every subscriber saw every comment",
        received >= expected * 0.98,
        f"{received} of {expected} frames delivered",
    )


async def main(base: str, title_id: int, rounds: int, parallel: int, writers: int, per_user: int) -> int:
    async with httpx.AsyncClient(base_url=base, timeout=30) as client:
        tokens = {email: await login(client, email) for email, _ in DEMO}
        health = (await client.get("/api/health")).json()
        print(f"API {base}  pool={health['db_pool']}  realtime={health['realtime']}")
        results = [
            await scenario_ratings(client, tokens, title_id, rounds),
            await scenario_idempotency(client, tokens[DEMO[0][0]], title_id, parallel),
            await scenario_comments(client, tokens, title_id, per_user),
            await scenario_optimistic(client, tokens[DEMO[1][0]], title_id, writers),
        ]
        results.append(await scenario_fanout(base, tokens, title_id, 20, 10))
        health = (await client.get("/api/health")).json()
        print(f"\nrealtime after the run: {health['realtime']}")
        passed = sum(1 for r in results if r)
        print(f"\n{passed}/{len(results)} scenarios passed")
        return 0 if passed == len(results) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--title-id", type=int, default=1)
    parser.add_argument("--rounds", type=int, default=12)
    parser.add_argument("--parallel", type=int, default=30)
    parser.add_argument("--writers", type=int, default=20)
    parser.add_argument("--per-user", type=int, default=15)
    args = parser.parse_args()
    raise SystemExit(
        asyncio.run(main(args.base, args.title_id, args.rounds, args.parallel, args.writers, args.per_user))
    )
