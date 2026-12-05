from __future__ import annotations
from typing import Callable, Any
from collections.abc import Iterator

from .libcachesim_python import Reader, ReqOp, TraceType, SamplerType
from .protocols import ReaderProtocol

class Request:
    clock_time: int
    hv: int
    obj_id: int
    obj_size: int
    ttl: int
    op: ReqOp
    valid: bool
    next_access_vtime: int

    def __init__(
        self,
        obj_size: int = 1,
        op: ReqOp = ReqOp.OP_NOP,
        valid: bool = True,
        obj_id: int = 0,
        clock_time: int = 0,
        hv: int = 0,
        next_access_vtime: int = -2,
        ttl: int = 0,
    ): ...
    def __init__(self): ...

class CacheObject:
    obj_id: int
    obj_size: int

class CommonCacheParams:
    cache_size: int
    default_ttl: int
    hashpower: int
    consider_obj_metadata: bool
    n_total_req: int

class ReaderInitParam:
    ignore_obj_size: bool
    ignore_size_zero_req: bool
    obj_id_is_num: bool
    obj_id_is_num_set: bool
    cap_at_n_req: int
    time_field: int
    obj_id_field: int
    obj_size_field: int
    op_field: int
    ttl_field: int
    cnt_field: int
    tenant_field: int
    next_access_vtime_field: int
    n_feature_fields: int
    block_size: int
    has_header: bool
    has_header_set: bool
    delimiter: str
    trace_start_offset: int
    binary_fmt_str: str
    def __init__(
        self,
        binary_fmt_str: str = "",
        ignore_obj_size: bool = False,
        ignore_size_zero_req: bool = True,
        obj_id_is_num: bool = True,
        obj_id_is_num_set: bool = False,
        cap_at_n_req: int = -1,
        block_size: int = -1,
        has_header: bool = False,
        has_header_set: bool = False,
        delimiter: str = ",",
        trace_start_offset: int = 0,
        sampler: Any | None = None,
    ): ...

class AnalysisParam:
    access_pattern_sample_ratio_inv: int
    track_n_popular: int
    track_n_hit: int
    time_window: int
    warmup_time: int
    def __init__(
        self,
        access_pattern_sample_ratio_inv: int = 10,
        track_n_popular: int = 10,
        track_n_hit: int = 5,
        time_window: int = 60,
        warmup_time: int = 0,
    ): ...

class AnalysisOption:
    req_rate: bool
    access_pattern: bool
    size: bool
    reuse: bool
    popularity: bool
    ttl: bool
    popularity_decay: bool
    lifetime: bool
    create_future_reuse_ccdf: bool
    prob_at_age: bool
    size_change: bool
    def __init__(
        self,
        req_rate: bool = True,
        access_pattern: bool = True,
        size: bool = True,
        reuse: bool = True,
        popularity: bool = True,
        ttl: bool = False,
        popularity_decay: bool = False,
        lifetime: bool = False,
        create_future_reuse_ccdf: bool = False,
        prob_at_age: bool = False,
        size_change: bool = False,
    ): ...

class Cache:
    cache_size: int
    default_ttl: int
    obj_md_size: int
    n_req: int
    cache_name: str
    init_params: CommonCacheParams

    def __init__(self, init_params: CommonCacheParams, cache_specific_params: str = ""): ...
    def get(self, req: Request) -> bool: ...
    def find(self, req: Request, update_cache: bool = True) -> CacheObject: ...
    def can_insert(self, req: Request) -> bool: ...
    def insert(self, req: Request) -> CacheObject: ...
    def need_eviction(self, req: Request) -> bool: ...
    def evict(self, req: Request) -> None: ...
    def remove(self, obj_id: int) -> bool: ...
    def to_evict(self, req: Request) -> CacheObject: ...
    def get_occupied_byte(self) -> int: ...
    def get_n_obj(self) -> int: ...
    def print_cache(self) -> str: ...

class CacheBase:
    """Base class for all cache implementations"""
    def __init__(self, _cache: Cache, admissioner: "AdmissionerBase" | None = None): ...
    def get(self, req: Request) -> bool: ...
    def find(self, req: Request, update_cache: bool = True) -> CacheObject: ...
    def can_insert(self, req: Request) -> bool: ...
    def insert(self, req: Request) -> CacheObject: ...
    def need_eviction(self, req: Request) -> bool: ...
    def evict(self, req: Request) -> None: ...
    def remove(self, obj_id: int) -> bool: ...
    def to_evict(self, req: Request) -> CacheObject: ...
    def get_occupied_byte(self) -> int: ...
    def get_n_obj(self) -> int: ...
    def set_cache_size(self, new_size: int) -> None: ...
    def print_cache(self) -> str: ...
    def process_trace(self, reader: ReaderProtocol, start_req: int = 0, max_req: int = -1) -> tuple[float, float]: ...
    @property
    def cache_size(self) -> int: ...
    @property
    def cache_name(self) -> str: ...

# Core cache algorithms
class LHD(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class LRU(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class FIFO(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class LFU(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class ARC(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class Clock(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, init_freq: int = 0, n_bit_counter: int = 1, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class Random(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class LRUK(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, k: int = 2, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

# Advanced algorithms
class S3FIFO(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, small_size_ratio: float = 0.1, ghost_size_ratio: float = 0.9, move_to_main_threshold: int = 2, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class S4FIFO(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, small_size_ratio: float = 0.1, ghost_size_ratio: float = 0.9, move_to_main_threshold: int = 2, ghost_to_main_threshold: int = 0, small_skip_ratio: float = 0.0, auto_tune: bool = True, feature_collect_reqs: int | float = 0.2, prediction_interval: int = 0, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class Sieve(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class LIRS(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class TwoQ(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, a_in_size_ratio: float = 0.25, a_out_size_ratio: float = 0.5, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class SLRU(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class MQ(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, n_queue: int = 8, lifetime: int = 10000, qout_size_ratio: float = 4.0, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class WTinyLFU(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, main_cache: str = "SLRU", window_size: float = 0.01, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class LeCaR(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, update_weight: bool = True, lru_weight: float = 0.5, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class LFUDA(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class ClockPro(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, init_ref: int = 0, init_ratio_cold: float = 0.5, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class Clock2QPlus(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, fifo_size_ratio: float = 0.1, ghost_size_ratio: float = 0.9, move_to_main_threshold: int = 1, corr_window_ratio: float = 0.5, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class Cacheus(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

# Optimal algorithms
class Belady(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class BeladySize(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, n_samples: int = 128, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

# Probabilistic algorithms
class LRUProb(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, prob: float = 0.5, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class FlashProb(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, ram_size_ratio: float = 0.05, disk_admit_prob: float = 0.2, ram_cache: str = "LRU", disk_cache: str = "FIFO", admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

# Size-based algorithms
class Size(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class GDSF(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

# Hyperbolic algorithms
class Hyperbolic(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

# Extra deps
class ThreeLCache(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, objective: str = "byte-miss-ratio", admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class GLCache(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, segment_size: int = 100, n_merge: int = 2, type: str = "learned", rank_intvl: float = 0.02, merge_consecutive_segs: bool = True, train_source_y: str = "online", retrain_intvl: int = 86400, admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

class LRB(CacheBase):
    def __init__(
        self, cache_size: int | float, default_ttl: int = 25920000, hashpower: int = 24, consider_obj_metadata: bool = False, objective: str = "byte-miss-ratio", admissioner: "AdmissionerBase" | None = None, reader: ReaderProtocol | None = None
    ): ...

# Plugin cache
class PluginCache(CacheBase):
    def __init__(
        self,
        cache_size: int | float,
        cache_init_hook: Callable,
        cache_hit_hook: Callable,
        cache_miss_hook: Callable,
        cache_eviction_hook: Callable,
        cache_remove_hook: Callable,
        cache_free_hook: Callable | None = None,
        cache_name: str = "PythonHookCache",
        default_ttl: int = 25920000,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: "AdmissionerBase" | None = None,
        reader: ReaderProtocol | None = None,
    ): ...

# Readers
class TraceReader(ReaderProtocol):
    c_reader: bool
    def __init__(
        self,
        trace: Reader | str,
        trace_type: TraceType = TraceType.UNKNOWN_TRACE,
        reader_init_params: ReaderInitParam | None = None,
    ): ...

class PySyntheticReader(ReaderProtocol):
    c_reader: bool
    def __init__(
        self,
        num_of_req: int,
        obj_size: int = 4000,
        time_span: int = 604800,
        start_obj_id: int = 0,
        seed: int | None = None,
        alpha: float = 1.0,
        dist: str = "zipf",
        num_objects: int | None = None,
    ): ...

class SyntheticReader(PySyntheticReader): ...

# Trace generators
def create_zipf_requests(
    num_objects: int,
    num_requests: int,
    alpha: float = 1.0,
    obj_size: int = 4000,
    time_span: int = 604800,
    start_obj_id: int = 0,
    seed: int | None = None,
) -> Iterator[Request]: ...
def create_uniform_requests(
    num_objects: int,
    num_requests: int,
    obj_size: int = 4000,
    time_span: int = 604800,
    start_obj_id: int = 0,
    seed: int | None = None,
) -> Iterator[Request]: ...

# Analyzer
class TraceAnalyzer:
    def __init__(
        self,
        reader: ReaderProtocol,
        output_path: str,
        analysis_param: AnalysisParam | None = None,
        analysis_option: AnalysisOption | None = None,
    ): ...
    def run(self) -> None: ...
    def cleanup(self) -> None: ...

# Utilities
class Util:
    @staticmethod
    def convert_to_oracleGeneral(reader, ofilepath, output_txt: bool = False, remove_size_change: bool = False): ...
    @staticmethod
    def convert_to_lcs(
        reader, ofilepath, output_txt: bool = False, remove_size_change: bool = False, lcs_ver: int = 1
    ): ...
    @staticmethod
    def process_trace(
        cache: CacheBase, reader: ReaderProtocol, start_req: int = 0, max_req: int = -1
    ) -> tuple[float, float]: ...

# Admissioners
class AdmissionerBase:
    def __init__(self, _admissioner): ...
    def clone(self): ...
    def update(self, req: Request, cache_size: int): ...
    def admit(self, req: Request) -> bool: ...
    def free(self): ...

class BloomFilterAdmissioner(AdmissionerBase):
    def __init__(self): ...

class ProbAdmissioner(AdmissionerBase):
    def __init__(self, prob: float | None = None): ...

class SizeAdmissioner(AdmissionerBase):
    def __init__(self, size_threshold: int | None = None): ...

class SizeProbabilisticAdmissioner(AdmissionerBase):
    def __init__(self, exponent: float | None = None): ...

class AdaptSizeAdmissioner(AdmissionerBase):
    def __init__(self, max_iteration: int | None = None, reconf_interval: int | None = None): ...

class PluginAdmissioner(AdmissionerBase):
    def __init__(
        self,
        admissioner_name: str,
        admissioner_init_hook: Callable,
        admissioner_admit_hook: Callable,
        admissioner_clone_hook: Callable,
        admissioner_update_hook: Callable,
        admissioner_free_hook: Callable,
    ): ...
