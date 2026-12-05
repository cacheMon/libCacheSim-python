# libCacheSim Python Binding

[![Build](https://github.com/cacheMon/libCacheSim-python/actions/workflows/build.yml/badge.svg)](https://github.com/cacheMon/libCacheSim-python/actions/workflows/build.yml)
[![Documentation](https://github.com/cacheMon/libCacheSim-python/actions/workflows/docs.yml/badge.svg)](https://github.com/cacheMon/libCacheSim-python/actions/workflows/docs.yml)
[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/cacheMon/libCacheSim-python)


libCacheSim is fast with the features from [underlying libCacheSim lib](https://github.com/1a1a11a/libCacheSim):

- **High performance** - over 20M requests/sec for a realistic trace replay
- **High memory efficiency** - predictable and small memory footprint
- **Parallelism out-of-the-box** - uses the many CPU cores to speed up trace analysis and cache simulations

libCacheSim is flexible and easy to use with:

- **Seamless integration** with [open-source cache dataset](https://github.com/cacheMon/cache_dataset) consisting of thousands traces hosted on S3
- **High-throughput simulation** with the [underlying libCacheSim lib](https://github.com/1a1a11a/libCacheSim)
- **Detailed cache requests** and other internal data control
- **Customized plugin cache development** without any compilation

## Installation

```bash
pip install libcachesim
```

We recommend [uv](https://docs.astral.sh/uv/) to manage the environment:

```bash
uv venv --python 3.12 --seed && source .venv/bin/activate
uv pip install libcachesim
```

To build from source (e.g., when no wheel fits your platform), install the native dependencies with `bash scripts/install_deps.sh` and then:

```bash
git clone --recursive https://github.com/cacheMon/libCacheSim-python.git && cd libCacheSim-python
uv pip install -e ".[dev]"
python -m pytest tests/
```

See the [installation guide](https://cachemon.github.io/libCacheSim-python/getting_started/installation/) for per-platform dependencies and optional algorithms.

## Quick Start

```python
import libcachesim as lcs

# Open a trace hosted on S3 (more at https://github.com/cacheMon/cache_dataset)
reader = lcs.TraceReader(
    trace="s3://cache-datasets/cache_dataset_oracleGeneral/2007_msr/msr_hm_0.oracleGeneral.zst",
    trace_type=lcs.TraceType.ORACLE_GENERAL_TRACE,
    reader_init_params=lcs.ReaderInitParam(ignore_obj_size=False),
)

# A float cache_size is a fraction of the trace's working set size and needs the reader
cache = lcs.S3FIFO(cache_size=0.1, reader=reader)

req_miss_ratio, byte_miss_ratio = cache.process_trace(reader)  # runs in C++
print(f"Request miss ratio: {req_miss_ratio:.4f}, Byte miss ratio: {byte_miss_ratio:.4f}")
```

## Plugin Caches

Prototype your own eviction algorithm in Python, without compiling anything, by supplying callbacks:

```python
from collections import OrderedDict
import libcachesim as lcs

lru = lcs.PluginCache(
    cache_size=128,
    cache_init_hook=lambda params: OrderedDict(),
    cache_hit_hook=lambda data, req: data.move_to_end(req.obj_id),
    cache_miss_hook=lambda data, req: data.__setitem__(req.obj_id, req.obj_size),
    cache_eviction_hook=lambda data, req: data.popitem(last=False)[0],  # id to evict
    cache_remove_hook=lambda data, obj_id: data.pop(obj_id, None),
    cache_name="PluginLRU",
)
reader = lcs.SyntheticReader(num_of_req=10_000, num_objects=1_000, obj_size=1, alpha=1.0)
print(lru.process_trace(reader))
```

## Learn More

- [Documentation](https://cachemon.github.io/libCacheSim-python/): simulation, [plugins](https://cachemon.github.io/libCacheSim-python/examples/plugins/), readers and trace analysis
- [Examples](examples/)
- [Open an issue](https://github.com/cacheMon/libCacheSim-python/issues/new/choose)

---
## Reference
<details>
<summary> Please cite the following papers if you use libCacheSim. </summary>

```
@inproceedings{yang2020-workload,
    author = {Juncheng Yang and Yao Yue and K. V. Rashmi},
    title = {A large-scale analysis of hundreds of in-memory cache clusters at Twitter},
    booktitle = {14th USENIX Symposium on Operating Systems Design and Implementation (OSDI 20)},
    year = {2020},
    isbn = {978-1-939133-19-9},
    pages = {191--208},
    url = {https://www.usenix.org/conference/osdi20/presentation/yang},
    publisher = {USENIX Association},
}

@inproceedings{yang2023-s3fifo,
  title = {FIFO Queues Are All You Need for Cache Eviction},
  author = {Juncheng Yang and Yazhuo Zhang and Ziyue Qiu and Yao Yue and K.V. Rashmi},
  isbn = {9798400702297},
  publisher = {Association for Computing Machinery},
  booktitle = {Symposium on Operating Systems Principles (SOSP'23)},
  pages = {130–149},
  numpages = {20},
  year={2023}
}

@inproceedings{yang2023-qdlp,
  author = {Juncheng Yang and Ziyue Qiu and Yazhuo Zhang and Yao Yue and K.V. Rashmi},
  title = {FIFO Can Be Better than LRU: The Power of Lazy Promotion and Quick Demotion},
  year = {2023},
  isbn = {9798400701955},
  publisher = {Association for Computing Machinery},
  doi = {10.1145/3593856.3595887},
  booktitle = {Proceedings of the 19th Workshop on Hot Topics in Operating Systems (HotOS23)},
  pages = {70–79},
  numpages = {10},
}
```
If you used libCacheSim in your research, please cite the above papers.

</details>

---

## License
See [LICENSE](LICENSE) for details.

---
