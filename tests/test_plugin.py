"""
Test cases for the Python plugin cache (PluginCache).
"""

import gc
from collections import OrderedDict

from libcachesim import LRU, PluginCache, SyntheticReader


def _lru_hooks():
    return dict(
        cache_init_hook=lambda params: OrderedDict(),
        cache_hit_hook=lambda data, req: data.move_to_end(req.obj_id),
        cache_miss_hook=lambda data, req: data.__setitem__(req.obj_id, req.obj_size),
        cache_eviction_hook=lambda data, req: data.popitem(last=False)[0],
        cache_remove_hook=lambda data, obj_id: data.pop(obj_id, None),
    )


class TestPluginCache:
    def test_free_hook_is_optional(self):
        """cache_free_hook defaults to None, which the binding must accept"""
        cache = PluginCache(cache_size=1024, cache_name="PyLRU", **_lru_hooks())
        reader = SyntheticReader(num_of_req=1000, num_objects=200, obj_size=10, seed=42)
        miss_ratio, _ = cache.process_trace(reader)
        assert 0.0 <= miss_ratio <= 1.0

    def test_free_hook_called_on_free(self):
        """A given cache_free_hook should run when the cache is freed"""
        freed = []
        cache = PluginCache(
            cache_size=1024, cache_name="PyLRU", cache_free_hook=lambda data: freed.append(True), **_lru_hooks()
        )
        del cache
        gc.collect()
        assert freed == [True]

    def test_plugin_lru_matches_native_lru(self):
        """A plugin LRU should make exactly the same decisions as the native LRU"""
        plugin = PluginCache(cache_size=1024, cache_name="PyLRU", **_lru_hooks())
        native = LRU(cache_size=1024)
        reader = SyntheticReader(num_of_req=5000, num_objects=500, obj_size=10, alpha=0.8, dist="zipf", seed=42)
        for req in reader:
            assert plugin.get(req) == native.get(req)
