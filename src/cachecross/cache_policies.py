"""Serving policies. Each has serve(keys): it produces the result of every key in `out`, in order, and counts what it did.

    Recompute       never stores
    Fifo            first in, first out; used for the controlled hit-rate streams
    Lru, Lfu        classical eviction; Lru with capacity = universe is "store everything"
    CrossGate       CacheCross at workload level. A key-only LRU directory always runs, so the hit rate the cache would
                    have is observed even while nothing is stored. Every `epoch` requests the gate opens if that hit rate
                    exceeds the predicted h*, and closes otherwise. Results already stored are still used.
    CrossAdmit      CacheCross per key. A result is written only once its key has been re-requested often enough that the
                    recomputations already paid exceed one write: (past requests) >= m*(key class) = e_w / (e_c - e_r).
                    This is the rent-or-buy rule; a class with e_c <= e_r is never stored.
    Scripted        plays a precomputed decision list. The clairvoyant comparator uses it: it sees the future, so it is
                    an upper-bound comparator, not a policy, and its decision cost is not measured.

Results are pure functions of their key, so a stored result never becomes stale and no invalidation is needed.
"""
from __future__ import annotations

import heapq
import math
from collections import OrderedDict

import numpy as np

from .computation import aligned


class Server:
    name = "server"

    def __init__(self, compute, tier, capacity: int, shape) -> None:
        self.compute, self.tier, self.capacity = compute, tier, capacity
        self.out = aligned(shape)
        self.requests = self.hits = self.writes = 0

    def counts(self) -> dict:
        return {"requests": self.requests, "hits": self.hits, "writes": self.writes,
                "computes": self.requests - self.hits}

    def reset_counts(self) -> None:
        self.requests = self.hits = self.writes = 0


class Recompute(Server):
    name = "recompute"

    def serve(self, keys) -> None:
        compute, out = self.compute, self.out
        for k in keys:
            compute(k, out)
        self.requests += len(keys)


class Fifo(Server):
    name = "fifo"

    def prefill(self, first_key: int = 0) -> None:
        self.slot_key = [first_key + s for s in range(self.capacity)]
        self.where = {k: s for s, k in enumerate(self.slot_key)}
        self.pointer = 0
        for s, k in enumerate(self.slot_key):
            self.compute(k, self.out)
            self.tier.write(s, self.out)

    def serve(self, keys) -> None:
        compute, out, read, write = self.compute, self.out, self.tier.read, self.tier.write
        where, slot_key, w, cap, writes = self.where, self.slot_key, self.pointer, self.capacity, 0
        for k in keys:
            s = where.get(k)
            if s is None:
                compute(k, out)
                del where[slot_key[w]]
                write(w, out)
                where[k] = w
                slot_key[w] = k
                w = w + 1 if w + 1 < cap else 0
                writes += 1
            else:
                read(s, out)
        self.pointer = w
        self.requests += len(keys)
        self.writes += writes
        self.hits += len(keys) - writes

    def write_only(self, keys) -> None:
        """The write half of a miss: evict, store `out`, update the directory. Used to calibrate e_w."""
        out, write = self.out, self.tier.write
        where, slot_key, w, cap = self.where, self.slot_key, self.pointer, self.capacity
        for k in keys:
            del where[slot_key[w]]
            write(w, out)
            where[k] = w
            slot_key[w] = k
            w = w + 1 if w + 1 < cap else 0
        self.pointer = w


class Lru(Server):
    name = "lru"

    def __init__(self, *a) -> None:
        super().__init__(*a)
        self.where: OrderedDict[int, int] = OrderedDict()

    def serve(self, keys) -> None:
        compute, out, read, write = self.compute, self.out, self.tier.read, self.tier.write
        where, cap, writes = self.where, self.capacity, 0
        for k in keys:
            s = where.get(k)
            if s is None:
                compute(k, out)
                s = len(where) if len(where) < cap else where.popitem(last=False)[1]
                write(s, out)
                where[k] = s
                writes += 1
            else:
                where.move_to_end(k)
                read(s, out)
        self.requests += len(keys)
        self.writes += writes
        self.hits += len(keys) - writes


class Lfu(Server):
    """In-cache LFU with ties broken by age, on a lazily cleaned heap."""

    name = "lfu"

    def __init__(self, *a) -> None:
        super().__init__(*a)
        self.where: dict[int, int] = {}
        self.freq: dict[int, int] = {}
        self.heap: list[tuple[int, int, int]] = []
        self.clock = 0

    def serve(self, keys) -> None:
        compute, out, read, write = self.compute, self.out, self.tier.read, self.tier.write
        where, freq, heap, cap, clock, writes = self.where, self.freq, self.heap, self.capacity, self.clock, 0
        push, pop = heapq.heappush, heapq.heappop
        for k in keys:
            clock += 1
            s = where.get(k)
            if s is None:
                compute(k, out)
                if len(where) < cap:
                    s = len(where)
                else:
                    while True:  # an entry is current only if its count matches; otherwise refresh it
                        f, _, old = pop(heap)
                        now = freq.get(old)
                        if now is None:
                            continue
                        if now == f:
                            break
                        push(heap, (now, clock, old))
                    s = where.pop(old)
                    del freq[old]
                write(s, out)
                where[k] = s
                freq[k] = 1
                push(heap, (1, clock, k))
                writes += 1
            else:
                freq[k] += 1
                read(s, out)
        self.clock = clock
        self.requests += len(keys)
        self.writes += writes
        self.hits += len(keys) - writes


class CrossGate(Server):
    name = "cachecross_gate"

    def __init__(self, compute, tier, capacity, shape, h_star: float, epoch: int) -> None:
        super().__init__(compute, tier, capacity, shape)
        self.where: OrderedDict[int, int] = OrderedDict()  # key -> slot, or -1 when only the key is remembered
        self.free = list(range(capacity))
        self.h_star, self.epoch = h_star, epoch
        self.open, self.seen, self.known = False, 0, 0
        self.switches = 0

    def serve(self, keys) -> None:
        compute, out, read, write = self.compute, self.out, self.tier.read, self.tier.write
        where, free, cap, epoch = self.where, self.free, self.capacity, self.epoch
        is_open, seen, known, hits, writes = self.open, self.seen, self.known, 0, 0
        for k in keys:
            s = where.get(k)
            if s is None:
                compute(k, out)
                if len(where) >= cap:
                    old = where.popitem(last=False)[1]
                    if old >= 0:
                        free.append(old)
                s = -1
                if is_open:
                    s = free.pop()
                    write(s, out)
                    writes += 1
                where[k] = s
            else:
                known += 1
                where.move_to_end(k)
                if s >= 0:
                    read(s, out)
                    hits += 1
                else:
                    compute(k, out)
                    if is_open:
                        s = where[k] = free.pop()
                        write(s, out)
                        writes += 1
            seen += 1
            if seen == epoch:
                decision = known / epoch > self.h_star
                self.switches += decision != is_open
                is_open, seen, known = decision, 0, 0
        self.open, self.seen, self.known = is_open, seen, known
        self.requests += len(keys)
        self.hits += hits
        self.writes += writes


class CrossAdmit(Server):
    name = "cachecross_admit"

    def __init__(self, compute, tier, capacity, shape, reuses: list[float], key_class: list[int]) -> None:
        super().__init__(compute, tier, capacity, shape)
        self.where: OrderedDict[int, int] = OrderedDict()  # key -> slot >= 0, or -(number of past requests)
        self.free = list(range(capacity))
        self.need = [max(1, math.ceil(m)) if math.isfinite(m) else 1 << 60 for m in reuses]
        self.key_class = key_class

    def serve(self, keys) -> None:
        compute, out, read, write = self.compute, self.out, self.tier.read, self.tier.write
        where, free, cap, need, cls = self.where, self.free, self.capacity, self.need, self.key_class
        hits = writes = 0
        for k in keys:
            s = where.get(k)
            if s is None:
                compute(k, out)
                if len(where) >= cap:
                    old = where.popitem(last=False)[1]
                    if old >= 0:
                        free.append(old)
                where[k] = -1
            else:
                where.move_to_end(k)
                if s >= 0:
                    read(s, out)
                    hits += 1
                else:
                    compute(k, out)
                    if -s >= need[cls[k]]:
                        s = where[k] = free.pop()
                        write(s, out)
                        writes += 1
                    else:
                        where[k] = s - 1
        self.requests += len(keys)
        self.hits += hits
        self.writes += writes


class Scripted(Server):
    name = "clairvoyant"

    def load(self, ops: list[int]) -> None:
        """ops[t] = slot >= 0 to read; -1 to compute; -(slot + 2) to compute and write."""
        self.ops, self.at = ops, 0

    def serve(self, keys) -> None:
        compute, out, read, write = self.compute, self.out, self.tier.read, self.tier.write
        hits = writes = 0
        for k, op in zip(keys, self.ops[self.at:self.at + len(keys)]):
            if op >= 0:
                read(op, out)
                hits += 1
            else:
                compute(k, out)
                if op < -1:
                    write(-op - 2, out)
                    writes += 1
        self.at += len(keys)
        self.requests += len(keys)
        self.hits += hits
        self.writes += writes


def clairvoyant_ops(keys, capacity: int) -> list[int]:
    """Belady's rule with bypass: a result is stored only if its key returns before the resident key that returns last,
    which it then replaces. Nothing is stored that will not be requested again."""
    keys = [int(k) for k in keys]
    n = len(keys)
    nxt, last = [n] * n, {}
    for t in range(n - 1, -1, -1):
        nxt[t] = last.get(keys[t], n)
        last[keys[t]] = t
    where: dict[int, int] = {}
    due: dict[int, int] = {}
    heap: list[tuple[int, int]] = []
    free = list(range(capacity))
    ops = [0] * n
    for t, k in enumerate(keys):
        if k in where:
            ops[t] = where[k]
            if nxt[t] == n:
                free.append(where.pop(k))
                del due[k]
                continue
        elif nxt[t] == n:
            ops[t] = -1
            continue
        else:
            if not free:
                while heap and due.get(heap[0][1]) != -heap[0][0]:
                    heapq.heappop(heap)
                far, old = -heap[0][0], heap[0][1]
                if far <= nxt[t]:
                    ops[t] = -1
                    continue
                heapq.heappop(heap)
                free.append(where.pop(old))
                del due[old]
            where[k] = free.pop()
            ops[t] = -(where[k] + 2)
        due[k] = nxt[t]
        heapq.heappush(heap, (-nxt[t], k))
    return ops


def simulate_lru(keys, capacity: int) -> int:
    """Hits of an LRU directory, without any data."""
    where: OrderedDict[int, None] = OrderedDict()
    hits = 0
    for k in keys:
        if k in where:
            where.move_to_end(k)
            hits += 1
        else:
            if len(where) >= capacity:
                where.popitem(last=False)
            where[k] = None
    return hits


def check_outputs(server: Server, keys) -> int:
    """Serve keys one at a time and compare each result with a fresh computation. Returns the number of mismatches."""
    reference = np.empty_like(server.out)
    bad = 0
    for k in keys:
        server.serve([k])
        got = server.out.copy()
        server.compute(k, reference)
        bad += not np.array_equal(got, reference)
    return bad
