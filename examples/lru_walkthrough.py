"""Show a hit and an eviction in libCacheSim's built-in LRU.

Run from the repository root with libcachesim installed:
    python examples/lru_walkthrough.py
"""

import libcachesim as lcs


def main() -> None:
    trace = (1, 2, 1, 3)
    # A two-byte cache can hold two of these one-byte objects.
    cache = lcs.LRU(cache_size=2)
    requests = {obj_id: lcs.Request(obj_id=obj_id, obj_size=1) for obj_id in sorted(set(trace))}
    resident: set[int] = set()
    last_access: dict[int, int] = {}

    print("step  request  result  cache (MRU -> LRU)  evicted")
    for step, obj_id in enumerate(trace, start=1):
        hit = cache.get(requests[obj_id])
        last_access[obj_id] = step

        # Inspect membership without moving objects in the native cache.
        current = {key for key, request in requests.items() if cache.find(request, update_cache=False) is not None}
        evicted = sorted(resident - current)

        # The API exposes membership, not order. Use the timestamps of this
        # trace to display LRU order; the native cache decides what stays.
        order = sorted(current, key=last_access.__getitem__, reverse=True)
        result = "hit" if hit else "miss"
        evicted_text = ", ".join(map(str, evicted)) if evicted else "-"
        print(f"{step:>4}  {obj_id:>7}  {result:<6}  {str(order):<18}  {evicted_text}")
        resident = current


if __name__ == "__main__":
    main()
