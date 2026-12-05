from abc import ABC
import logging
from typing import Callable
from .libcachesim_python import (
    CommonCacheParams,
    Request,
    CacheObject,
    Cache,
    # Core cache algorithms
    LHD_init,
    LRU_init,
    FIFO_init,
    LFU_init,
    ARC_init,
    Clock_init,
    Random_init,
    LIRS_init,
    TwoQ_init,
    SLRU_init,
    LRU_K_init,
    MQ_init,
    # Advanced algorithms
    S3FIFO_init,
    Sieve_init,
    WTinyLFU_init,
    LeCaR_init,
    LFUDA_init,
    ClockPro_init,
    Clock2QPlus_init,
    Cacheus_init,
    # Optimal algorithms
    Belady_init,
    BeladySize_init,
    # Probabilistic algorithms
    LRU_Prob_init,
    flashProb_init,
    # Size-based algorithms
    Size_init,
    GDSF_init,
    # Hyperbolic algorithms
    Hyperbolic_init,
    # Plugin cache
    pypluginCache_init,
    # Process trace function
    c_process_trace,
)

# The native synthetic trace loop needs an extension built against libCacheSim
# with synthetic trace support; SyntheticReader falls back to the Python loop
try:
    from .libcachesim_python import c_process_synthetic_trace
except ImportError:
    c_process_synthetic_trace = None

# S4FIFO is only compiled in when the package is built with ENABLE_S4FIFO (on by default)
try:
    from .libcachesim_python import S4FIFO_init
except ImportError:
    S4FIFO_init = None

from .admissioner import AdmissionerBase
from .protocols import ReaderProtocol


logger = logging.getLogger(__name__)


class CacheBase(ABC):
    """Base class for all cache implementations"""

    _cache: Cache  # Internal C++ cache object

    def __init__(self, _cache: Cache, admissioner: AdmissionerBase = None):
        if admissioner is not None:
            _cache.admissioner = admissioner._admissioner
        self._cache = _cache

    def get(self, req: Request) -> bool:
        return self._cache.get(req)

    def find(self, req: Request, update_cache: bool = True) -> CacheObject | None:
        return self._cache.find(req, update_cache)

    def can_insert(self, req: Request) -> bool:
        return self._cache.can_insert(req)

    def insert(self, req: Request) -> CacheObject:
        return self._cache.insert(req)

    def need_eviction(self, req: Request) -> bool:
        return self._cache.need_eviction(req)

    def evict(self, req: Request) -> None:
        # The C eviction callback returns void, so this is always None; use
        # to_evict() to inspect the victim before it is removed.
        return self._cache.evict(req)

    def remove(self, obj_id: int) -> bool:
        return self._cache.remove(obj_id)

    def to_evict(self, req: Request) -> CacheObject:
        return self._cache.to_evict(req)

    def get_occupied_byte(self) -> int:
        return self._cache.get_occupied_byte()

    def get_n_obj(self) -> int:
        return self._cache.get_n_obj()

    def set_cache_size(self, new_size: int) -> None:
        self._cache.set_cache_size(new_size)

    def print_cache(self) -> str:
        return self._cache.print_cache()

    def process_trace(self, reader: ReaderProtocol, start_req: int = 0, max_req: int = -1) -> tuple[float, float]:
        """Process trace with this cache and return miss ratios"""
        if getattr(reader, "_synthetic_spec", None) and c_process_synthetic_trace is not None:
            # SyntheticReader: generate and simulate in C without materializing the trace
            try:
                return c_process_synthetic_trace(
                    self._cache, reader._synthetic_spec, reader.obj_size, reader.start_obj_id, reader.time_span,
                    start_req, max_req,
                )
            except RuntimeError as e:
                # raised before any request reaches the cache, so the Python loop starts clean
                logger.warning("native synthetic trace failed (%s), falling back to the Python loop", e)
        if hasattr(reader, "c_reader") and reader.c_reader:
            # C++ reader with _reader attribute
            if hasattr(reader, "_reader"):
                return c_process_trace(self._cache, reader._reader, start_req, max_req)
            else:
                raise ValueError("C++ reader missing _reader attribute")
        else:
            # Python reader - use Python implementation
            return self._process_trace_python(reader, start_req, max_req)

    def _process_trace_python(
        self, reader: ReaderProtocol, start_req: int = 0, max_req: int = -1
    ) -> tuple[float, float]:
        """Python fallback for processing traces"""
        reader.reset()
        if start_req > 0:
            reader.skip_n_req(start_req)

        n_req = 0
        n_hit = 0
        bytes_req = 0
        bytes_hit = 0

        # read_one_req rather than iterating: __iter__ resets the reader, which
        # would undo the skip above
        while True:
            req = reader.read_one_req()
            if not req.valid:
                break

            n_req += 1
            bytes_req += req.obj_size

            if self.get(req):
                n_hit += 1
                bytes_hit += req.obj_size

            if max_req > 0 and n_req >= max_req:
                break

        obj_miss_ratio = 1.0 - (n_hit / n_req) if n_req > 0 else 0.0
        byte_miss_ratio = 1.0 - (bytes_hit / bytes_req) if bytes_req > 0 else 0.0
        return obj_miss_ratio, byte_miss_ratio

    # Properties
    @property
    def cache_size(self) -> int:
        return self._cache.cache_size

    @property
    def cache_name(self) -> str:
        return self._cache.cache_name


def _create_common_params(
    cache_size: int | float, default_ttl: int = 86400 * 300, hashpower: int = 24, consider_obj_metadata: bool = False,
    reader: ReaderProtocol = None
) -> CommonCacheParams:
    """Helper to create common cache parameters.
    
    If ``cache_size`` is provided as a float, it is interpreted as a ratio
    (0 < cache_size <= 1) of the total working set size in bytes as
    returned by ``reader.get_working_set_size()``.
    """
    if cache_size < 0:
        raise ValueError(f"cache_size must be non-negative; got {cache_size!r}")

    if isinstance(cache_size, float):
        if not (0 < cache_size <= 1):
            raise ValueError(
                f"When provided as a float, cache_size is interpreted as a ratio "
                f"of total working set bytes and must satisfy 0 < cache_size <= 1; "
                f"got {cache_size!r}"
            )
        logger.debug(
            f"Cache size provided as float {cache_size}, interpreting as ratio of total working set bytes"
        )
        if reader is None:
            raise ValueError(
                "Cache size provided as float ratio but no trace reader provided "
                "to determine total working set size"
            )
        total_wss_bytes = reader.get_working_set_size()[1]
        cache_size_bytes = int(cache_size * total_wss_bytes)
        logger.debug(
            f"Interpreted cache size ratio {cache_size} as {cache_size_bytes} bytes "
            f"based on total working set size of {total_wss_bytes} bytes"
        )
        cache_size = cache_size_bytes

    return CommonCacheParams(
        cache_size=cache_size,
        default_ttl=default_ttl,
        hashpower=hashpower,
        consider_obj_metadata=consider_obj_metadata,
    )


# ------------------------------------------------------------------------------------------------
# Core cache algorithms
# ------------------------------------------------------------------------------------------------
class LHD(CacheBase):
    """Least Hit Density cache (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=LHD_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class LRU(CacheBase):
    """Least Recently Used cache (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=LRU_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class LRUK(CacheBase):
    """LRU-K: evict the object with the largest backward K-distance

    Objects accessed fewer than K times have an infinite backward K-distance
    and are evicted first in FIFO order.

    Special parameters:
    k: the number of recent accesses to track (default: 2)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        k: int = 2,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"k={k}"
        super().__init__(
            _cache=LRU_K_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class FIFO(CacheBase):
    """First In First Out cache (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=FIFO_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class LFU(CacheBase):
    """Least Frequently Used cache (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=LFU_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class ARC(CacheBase):
    """Adaptive Replacement Cache (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=ARC_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class Clock(CacheBase):
    """Clock replacement algorithm

    Special parameters:
    init_freq: initial frequency of the object (default: 0)
    n_bit_counter: number of bits for the counter (default: 1)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        init_freq: int = 0,
        n_bit_counter: int = 1,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"init-freq={init_freq}, n-bit-counter={n_bit_counter}"
        super().__init__(
            _cache=Clock_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class Random(CacheBase):
    """Random replacement cache (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=Random_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


# Advanced algorithms
class S3FIFO(CacheBase):
    """S3-FIFO cache algorithm

    Special parameters:
    small_size_ratio: ratio of small cache size to total cache size (default: 0.1)
    ghost_size_ratio: ratio of ghost cache size to total cache size (default: 0.9)
    move_to_main_threshold: threshold for moving objects from ghost to main cache (default: 2)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        small_size_ratio: float = 0.1,
        ghost_size_ratio: float = 0.9,
        move_to_main_threshold: int = 2,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"small-size-ratio={small_size_ratio}, ghost-size-ratio={ghost_size_ratio}, move-to-main-threshold={move_to_main_threshold}"
        super().__init__(
            _cache=S3FIFO_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader), cache_specific_params),
            admissioner=admissioner
        )


class S4FIFO(CacheBase):
    """S4-FIFO cache algorithm

    S3-FIFO with two extra knobs, plus an optional learned control plane that
    tunes them per workload ("Learning-Augmented Heuristics", OSDI 2026). With
    auto_tune=False and the two extra knobs at their defaults it behaves
    exactly like S3FIFO.

    Special parameters:
    small_size_ratio: ratio of small cache size to total cache size (default: 0.1)
    ghost_size_ratio: ratio of ghost cache size to total cache size (default: 0.9)
    move_to_main_threshold: hits needed to promote from the small to the main FIFO (default: 2)
    ghost_to_main_threshold: 0 promotes a ghost hit straight to main as S3-FIFO does;
        a positive value re-admits it to the small FIFO instead (default: 0)
    small_skip_ratio: fraction of the small FIFO's most recent inserts whose
        re-requests do not count towards promotion (default: 0.0)
    auto_tune: let the compiled-in model pick the knobs after observing the
        workload (default: True)
    feature_collect_reqs: requests to observe before tuning, either an absolute
        count (>= 1) or a fraction of the trace (0 < v < 1). A fraction needs the
        trace length, which is taken from ``reader``; without a reader it falls
        back to 10000 requests (default: 0.2)
    prediction_interval: re-tune every this many requests, 0 tunes once (default: 0)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        small_size_ratio: float = 0.1,
        ghost_size_ratio: float = 0.9,
        move_to_main_threshold: int = 2,
        ghost_to_main_threshold: int = 0,
        small_skip_ratio: float = 0.0,
        auto_tune: bool = True,
        feature_collect_reqs: int | float = 0.2,
        prediction_interval: int = 0,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        if S4FIFO_init is None:
            raise RuntimeError("S4FIFO is not available: libcachesim was built with ENABLE_S4FIFO=OFF")
        common_params = _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)
        if reader is not None:
            common_params.n_total_req = reader.get_num_of_req()
        cache_specific_params = (
            f"small-size-ratio={small_size_ratio}, ghost-size-ratio={ghost_size_ratio}, "
            f"move-to-main-threshold={move_to_main_threshold}, ghost-to-main-threshold={ghost_to_main_threshold}, "
            f"small-skip-ratio={small_skip_ratio}, auto-tune={int(auto_tune)}, "
            f"feature-collect-reqs={feature_collect_reqs}, prediction-interval={prediction_interval}"
        )
        super().__init__(
            _cache=S4FIFO_init(common_params, cache_specific_params),
            admissioner=admissioner
        )


class Sieve(CacheBase):
    """Sieve cache algorithm (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=Sieve_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class LIRS(CacheBase):
    """Low Inter-reference Recency Set (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=LIRS_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )

    def insert(self, req: Request) -> CacheObject | None:
        return super().insert(req)


class TwoQ(CacheBase):
    """2Q replacement algorithm

    Special parameters:
    a_in_size_ratio: ratio of Ain queue size to total cache size (default: 0.25)
    a_out_size_ratio: ratio of Aout queue size to total cache size (default: 0.5)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        a_in_size_ratio: float = 0.25,
        a_out_size_ratio: float = 0.5,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"Ain-size-ratio={a_in_size_ratio}, Aout-size-ratio={a_out_size_ratio}"
        super().__init__(
            _cache=TwoQ_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class SLRU(CacheBase):
    """Segmented LRU (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=SLRU_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class MQ(CacheBase):
    """Multi-Queue replacement algorithm

    Objects are held in a hierarchy of LRU queues ordered by access frequency;
    an object that is not re-accessed within its lifetime is demoted to the
    next lower queue. Evicted objects keep their frequency in a FIFO ghost
    queue (Qout).

    Special parameters:
    n_queue: number of queues in the hierarchy, must be in [1, 64] (default: 8)
    lifetime: number of requests an object may stay in its queue without being
        accessed before it is demoted (default: 10000)
    qout_size_ratio: size of the Qout ghost queue relative to the cache size,
        must be in (0, 64] (default: 4.0)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        n_queue: int = 8,
        lifetime: int = 10000,
        qout_size_ratio: float = 4.0,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"n-queue={n_queue}, lifetime={lifetime}, Qout-size-ratio={qout_size_ratio}"
        super().__init__(
            _cache=MQ_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class WTinyLFU(CacheBase):
    """Window TinyLFU

    Special parameters:
    main_cache: the type of the main cache (default: "SLRU")
    window_size: ratio of the window LRU size to the total cache size, must be
        in [0, 1); the main cache receives the remainder (default: 0.01)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        main_cache: str = "SLRU",
        window_size: float = 0.01,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"main-cache={main_cache}, window-size={window_size}"
        super().__init__(
            _cache=WTinyLFU_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class LeCaR(CacheBase):
    """Learning Cache Replacement

    Special parameters:
    update_weight (bool): whether to update the weight (default: True)
    lru_weight (float): the initial weight (probability) of the LRU (default: 0.5), 1 - lru_weight = lfu_weight, i.e, the probability of the LRU being selected
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        update_weight: bool = True,
        lru_weight: float = 0.5,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"update-weight={int(update_weight)}, lru-weight={lru_weight}"
        super().__init__(
            _cache=LeCaR_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class LFUDA(CacheBase):
    """LFU with Dynamic Aging (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=LFUDA_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class ClockPro(CacheBase):
    """Clock-Pro replacement algorithm

    Special parameters:
    init_ref: initial reference count (default: 0)
    init_ratio_cold: initial ratio of cold pages (default: 1)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        init_ref: int = 0,
        init_ratio_cold: float = 0.5,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"init-ref={init_ref}, init-ratio-cold={init_ratio_cold}"
        super().__init__(
            _cache=ClockPro_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class Clock2QPlus(CacheBase):
    """Clock-2Q+ replacement algorithm

    A 2Q variant that uses a small FIFO probationary queue in front of a Clock
    main cache, with a ghost queue and an adaptive correlation window.

    Special parameters:
    fifo_size_ratio: ratio of the FIFO queue size to the total cache size (default: 0.1)
    ghost_size_ratio: ratio of the ghost queue size to the total cache size (default: 0.9)
    move_to_main_threshold: number of hits before an object is promoted to the main cache (default: 1)
    corr_window_ratio: initial ratio of the correlation window to the FIFO queue size (default: 0.5)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        fifo_size_ratio: float = 0.1,
        ghost_size_ratio: float = 0.9,
        move_to_main_threshold: int = 1,
        corr_window_ratio: float = 0.5,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = (
            f"fifo-size-ratio={fifo_size_ratio}, ghost-size-ratio={ghost_size_ratio}, "
            f"move-to-main-threshold={move_to_main_threshold}, corr-window-ratio={corr_window_ratio}"
        )
        super().__init__(
            _cache=Clock2QPlus_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class Cacheus(CacheBase):
    """Cacheus algorithm (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=Cacheus_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


# Optimal algorithms
class Belady(CacheBase):
    """Belady's optimal algorithm (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=Belady_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class BeladySize(CacheBase):
    """Belady's optimal algorithm with size consideration

    Special parameters:
    n_samples: number of samples for the size consideration (default: 128)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        n_samples: int = 128,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        # NOTE: the C parser accepts "n-sample" (singular)
        cache_specific_params = f"n-sample={n_samples}"
        super().__init__(
            _cache=BeladySize_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class LRUProb(CacheBase):
    """LRU with Probabilistic Replacement

    Special parameters:
    prob: probability of promoting an object to the head of the queue (default: 0.5)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        prob: float = 0.5,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"prob={prob}"
        super().__init__(
            _cache=LRU_Prob_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class FlashProb(CacheBase):
    """FlashProb replacement algorithm

    Special parameters:
    ram_size_ratio: ratio of the RAM size to the total cache size (default: 0.05)
    disk_admit_prob: probability of admitting a disk page to the RAM (default: 0.2)
    ram_cache: the type of the RAM cache (default: "LRU")
    disk_cache: the type of the disk cache (default: "FIFO")
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        ram_size_ratio: float = 0.05,
        disk_admit_prob: float = 0.2,
        ram_cache: str = "LRU",
        disk_cache: str = "FIFO",
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        cache_specific_params = f"ram-size-ratio={ram_size_ratio}, disk-admit-prob={disk_admit_prob}, ram-cache={ram_cache}, disk-cache={disk_cache}"
        super().__init__(
            _cache=flashProb_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class Size(CacheBase):
    """Size-based replacement algorithm (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=Size_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class GDSF(CacheBase):
    """GDSF replacement algorithm (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=GDSF_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


class Hyperbolic(CacheBase):
    """Hyperbolic replacement algorithm (no special parameters)"""

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        super().__init__(
            _cache=Hyperbolic_init(_create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)),
            admissioner=admissioner
        )


# Extra deps
class ThreeLCache(CacheBase):
    """Three-Level Cache

    Special parameters:
    objective: the objective of the ThreeLCache (default: "byte-miss-ratio")
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        objective: str = "byte-miss-ratio",
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        # Try to import ThreeLCache_init
        try:
            from .libcachesim_python import ThreeLCache_init
        except ImportError:
            raise ImportError(
                'ThreeLCache is not installed. Please install it with `CMAKE_ARGS="-DENABLE_3L_CACHE=ON" pip install libcachesim --force-reinstall`'
            )

        cache_specific_params = f"objective={objective}"
        super().__init__(
            _cache=ThreeLCache_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class GLCache(CacheBase):
    """GLCache replacement algorithm

    Special parameters:
    segment-size: the size of the segment (default: 100)
    n-merge: the number of merges (default: 2)
    type: the type of the GLCache (default: "learned")
    rank-intvl: the interval for ranking (default: 0.02)
    merge-consecutive-segs: whether to merge consecutive segments (default: True)
    train-source-y: the source of the training data (default: "online")
    retrain-intvl: the interval for retraining (default: 86400)
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        segment_size: int = 100,
        n_merge: int = 2,
        type: str = "learned",
        rank_intvl: float = 0.02,
        merge_consecutive_segs: bool = True,
        train_source_y: str = "online",
        retrain_intvl: int = 86400,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        # Try to import GLCache_init
        try:
            from .libcachesim_python import GLCache_init
        except ImportError:
            raise ImportError(
                'GLCache is not installed. Please install it with `CMAKE_ARGS="-DENABLE_GLCACHE=ON" pip install libcachesim --force-reinstall`'
            )

        cache_specific_params = f"segment-size={segment_size}, n-merge={n_merge}, type={type}, rank-intvl={rank_intvl}, merge-consecutive-segs={merge_consecutive_segs}, train-source-y={train_source_y}, retrain-intvl={retrain_intvl}"
        super().__init__(
            _cache=GLCache_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


class LRB(CacheBase):
    """LRB replacement algorithm

    Special parameters:
    objective: the objective of the LRB (default: "byte-miss-ratio")
    """

    def __init__(
        self,
        cache_size: int | float,
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        objective: str = "byte-miss-ratio",
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        # Try to import LRB_init
        try:
            from .libcachesim_python import LRB_init
        except ImportError:
            raise ImportError(
                'LRB is not installed. Please install it with `CMAKE_ARGS="-DENABLE_LRB=ON" pip install libcachesim --force-reinstall`'
            )

        cache_specific_params = f"objective={objective}"
        super().__init__(
            _cache=LRB_init(
                _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader),
                cache_specific_params,
            ),
            admissioner=admissioner
        )


# Plugin cache for custom Python implementations
class PluginCache(CacheBase):
    """Python plugin cache for custom implementations"""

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
        default_ttl: int = 86400 * 300,
        hashpower: int = 24,
        consider_obj_metadata: bool = False,
        admissioner: AdmissionerBase = None,
        reader: ReaderProtocol = None,
    ):
        self.common_cache_params = _create_common_params(cache_size, default_ttl, hashpower, consider_obj_metadata, reader)

        super().__init__(
            _cache=pypluginCache_init(
                self.common_cache_params,
                cache_name,
                cache_init_hook,
                cache_hit_hook,
                cache_miss_hook,
                cache_eviction_hook,
                cache_remove_hook,
                cache_free_hook,
            ),
            admissioner=admissioner
        )
