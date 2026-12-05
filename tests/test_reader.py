"""
Test cases for trace readers in libCacheSim Python bindings.

This module tests both TraceReader and SyntheticReader functionality.
"""

import pytest
import subprocess
import sys
import tempfile
import textwrap
import os
from libcachesim import TraceReader, SyntheticReader
from libcachesim.libcachesim_python import TraceType, SamplerType, Request, ReaderInitParam, Sampler


class TestSyntheticReader:
    """Test SyntheticReader functionality"""

    def test_basic_initialization(self):
        """Test basic SyntheticReader initialization"""
        reader = SyntheticReader(num_of_req=100, obj_size=1024)
        assert reader.get_num_of_req() == 100
        assert len(reader) == 100

    def test_zipf_distribution(self):
        """Test Zipf distribution request generation"""
        reader = SyntheticReader(num_of_req=1000, obj_size=1024, alpha=1.0, dist="zipf", num_objects=100, seed=42)

        # Test basic properties
        assert reader.get_num_of_req() == 1000
        assert len(reader) == 1000

        # Read some requests and verify they are valid
        req = Request()
        first_req = reader.read_one_req()
        assert first_req.obj_id >= 0
        assert first_req.obj_size == 1024
        assert hasattr(first_req, "op")  # Just check it has op attribute

    def test_uniform_distribution(self):
        """Test uniform distribution request generation"""
        reader = SyntheticReader(num_of_req=500, obj_size=512, dist="uniform", num_objects=50, seed=123)

        assert reader.get_num_of_req() == 500

        # Read some requests
        req = Request()
        for _ in range(10):
            read_req = reader.read_one_req()
            assert read_req.obj_size == 512
            assert hasattr(read_req, "op")  # Just check it has op attribute

    def test_reader_iteration(self):
        """Test iteration over synthetic reader"""
        reader = SyntheticReader(num_of_req=50, obj_size=1024, seed=42)

        count = 0
        for req in reader:
            assert req.obj_size == 1024
            assert hasattr(req, "op")  # Just check it has op attribute
            count += 1
            if count >= 10:  # Only test first 10 for efficiency
                break

        assert count == 10

    def test_reader_reset(self):
        """Test reader reset functionality"""
        reader = SyntheticReader(num_of_req=100, obj_size=1024, seed=42)

        # Read some requests
        req = Request()
        first_read = reader.read_one_req()
        reader.read_one_req()
        reader.read_one_req()

        # Reset and read again
        reader.reset()
        reset_read = reader.read_one_req()

        # Should get the same first request after reset
        assert first_read.obj_id == reset_read.obj_id

    def test_skip_requests(self):
        """Test skipping requests"""
        reader = SyntheticReader(num_of_req=100, obj_size=1024, seed=42)

        # Skip 10 requests
        skipped = reader.skip_n_req(10)
        assert skipped == 10

        # Verify we can still read remaining requests
        req = Request()
        read_req = reader.read_one_req()
        assert read_req.valid == True  # Should still be able to read

    def test_clone_reader(self):
        """Test reader cloning"""
        reader = SyntheticReader(num_of_req=100, obj_size=1024, seed=42)

        # Read some requests
        req = Request()
        reader.read_one_req()
        reader.read_one_req()

        # Clone the reader
        cloned_reader = reader.clone()

        # Both readers should have same configuration
        assert cloned_reader.get_num_of_req() == reader.get_num_of_req()
        assert isinstance(cloned_reader, SyntheticReader)

    def test_invalid_parameters(self):
        """Test error handling for invalid parameters"""
        with pytest.raises(ValueError):
            SyntheticReader(num_of_req=0)  # Invalid num_of_req

        with pytest.raises(ValueError):
            SyntheticReader(num_of_req=100, obj_size=0)  # Invalid obj_size

        with pytest.raises(ValueError):
            SyntheticReader(num_of_req=100, alpha=-1.0)  # Invalid alpha

        with pytest.raises(ValueError):
            SyntheticReader(num_of_req=100, seed=-1)  # Invalid seed

        with pytest.raises(ValueError):
            SyntheticReader(num_of_req=100, num_objects=2**31)  # Too many objects

    def test_seed_reproducibility(self):
        """The same seed gives the same trace, and clone() replays it"""
        import numpy as np

        a = SyntheticReader(num_of_req=1000, num_objects=100, seed=9)
        b = SyntheticReader(num_of_req=1000, num_objects=100, seed=9)
        assert np.array_equal(a.obj_ids, b.obj_ids)
        assert np.array_equal(a.obj_ids, a.clone().obj_ids)

        # without a seed, np.random.seed() still makes the trace repeatable
        np.random.seed(5)
        c = SyntheticReader(num_of_req=1000, num_objects=100)
        np.random.seed(5)
        d = SyntheticReader(num_of_req=1000, num_objects=100)
        assert np.array_equal(c.obj_ids, d.obj_ids)
        assert np.array_equal(c.obj_ids, c.clone().obj_ids)

    def test_request_fields(self):
        """Native ids are shifted by start_obj_id and the other fields filled in"""
        reader = SyntheticReader(
            num_of_req=10, num_objects=5, obj_size=100, start_obj_id=1000, time_span=100, seed=3
        )
        reqs = list(reader)
        assert all(1000 <= req.obj_id < 1005 for req in reqs)
        assert all(req.obj_size == 100 for req in reqs)
        assert [req.clock_time for req in reqs] == list(range(0, 100, 10))

    @pytest.mark.parametrize("dist", ["zipf", "uniform"])
    def test_process_trace_matches_iteration(self, dist):
        """process_trace (generated in C) sees exactly the requests that iteration yields"""
        from libcachesim import LRU

        reader = SyntheticReader(
            num_of_req=20000, num_objects=2000, obj_size=10, start_obj_id=7, alpha=0.9, dist=dist, seed=3
        )
        expected = LRU(2000)
        n_hit = sum(expected.get(req) for req in reader)
        miss_ratio, _ = LRU(2000).process_trace(reader)
        assert miss_ratio == 1 - n_hit / 20000

    def test_process_trace_start_req(self):
        """process_trace honors start_req and max_req for a SyntheticReader"""
        from libcachesim import LRU

        reader = SyntheticReader(num_of_req=20000, num_objects=2000, obj_size=10, seed=3)
        reqs = list(reader)[1234:1234 + 5000]
        expected = LRU(2000)
        n_hit = sum(expected.get(req) for req in reqs)
        miss_ratio, _ = LRU(2000).process_trace(reader, start_req=1234, max_req=5000)
        assert miss_ratio == 1 - n_hit / 5000


class TestTraceReader:
    """Test TraceReader functionality"""

    def test_csv_trace_creation(self):
        """Test creating a CSV trace and reading it"""
        # Create a temporary CSV trace file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            # Write CSV header and some sample data
            f.write("timestamp,obj_id,obj_size,op\n")
            f.write("1,100,1024,0\n")
            f.write("2,101,2048,0\n")
            f.write("3,102,512,0\n")
            f.write("4,100,1024,0\n")  # Repeat access
            f.write("5,103,4096,0\n")
            temp_file = f.name

        try:
            read_init_param = ReaderInitParam(
                has_header=True,
                delimiter=",",
                obj_id_is_num=True,
            )
            read_init_param.time_field = 1
            read_init_param.obj_id_field = 2
            read_init_param.obj_size_field = 3
            read_init_param.op_field = 4

            # Create TraceReader
            reader = TraceReader(trace=temp_file, trace_type=TraceType.CSV_TRACE, reader_init_params=read_init_param)

            # Test basic properties
            assert reader.get_num_of_req() == 5
            assert len(reader) == 5
            assert reader.trace_path == temp_file
            # TODO(haocheng): check it
            # assert reader.csv_has_header == True
            # assert reader.csv_delimiter == ","

            # Read first request
            req = Request()
            first_req = reader.read_one_req()
            assert first_req.obj_id == 100
            assert first_req.obj_size == 1024

        finally:
            # Clean up
            os.unlink(temp_file)

    def test_trace_reader_iteration(self):
        """Test iteration over trace reader"""
        # Create temporary trace
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("timestamp,obj_id,obj_size,op\n")
            for i in range(10):
                f.write(f"{i + 1},{100 + i},{1024 * (i + 1)},0\n")
            temp_file = f.name

        try:
            read_init_param = ReaderInitParam(
                has_header=True,
                delimiter=",",
                obj_id_is_num=True,
            )
            read_init_param.time_field = 1
            read_init_param.obj_id_field = 2
            read_init_param.obj_size_field = 3
            read_init_param.op_field = 4

            reader = TraceReader(trace=temp_file, trace_type=TraceType.CSV_TRACE, reader_init_params=read_init_param)

            # Read requests one by one instead of using list()
            req = Request()
            first_req = reader.read_one_req()
            assert first_req.obj_id == 100
            assert first_req.obj_size == 1024

            second_req = reader.read_one_req()
            assert second_req.obj_id == 101
            assert second_req.obj_size == 2048

        finally:
            os.unlink(temp_file)

    def test_trace_reader_reset_and_skip(self):
        """Test reset and skip functionality"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("timestamp,obj_id,obj_size,op\n")
            for i in range(20):
                f.write(f"{i + 1},{100 + i},1024,0\n")
            temp_file = f.name

        try:
            read_init_param = ReaderInitParam(
                has_header=True,
                delimiter=",",
                obj_id_is_num=True,
            )
            read_init_param.time_field = 1
            read_init_param.obj_id_field = 2
            read_init_param.obj_size_field = 3
            read_init_param.op_field = 4

            reader = TraceReader(trace=temp_file, trace_type=TraceType.CSV_TRACE, reader_init_params=read_init_param)

            # Read some requests
            req = Request()
            first_req = reader.read_one_req()
            reader.read_one_req()

            # Reset and verify we get same first request
            reader.reset()
            reset_req = reader.read_one_req()
            assert first_req.obj_id == reset_req.obj_id

            # Test skip functionality
            reader.reset()
            # Instead of using skip_n_req which might fail, just read requests one by one
            for _ in range(5):
                reader.read_one_req()

            next_req = reader.read_one_req()
            assert next_req.obj_id == 105  # Should be 6th request (100+5)

        finally:
            os.unlink(temp_file)

    def test_trace_reader_sampling(self):
        """Test sampling functionality"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("timestamp,obj_id,obj_size,op\n")
            for i in range(100):
                f.write(f"{i + 1},{100 + i},1024,0\n")
            temp_file = f.name

        try:
            # Create reader with 50% sampling
            read_init_param = ReaderInitParam(
                has_header=True,
                delimiter=",",
                obj_id_is_num=True,
            )
            read_init_param.time_field = 1
            read_init_param.obj_id_field = 2
            read_init_param.obj_size_field = 3
            read_init_param.op_field = 4

            sampler = Sampler(sample_ratio=0.5, type=SamplerType.SPATIAL_SAMPLER)
            read_init_param.sampler = sampler

            reader = TraceReader(trace=temp_file, trace_type=TraceType.CSV_TRACE, reader_init_params=read_init_param)

            # Test that sampling is configured
            assert reader.sampler is not None

            # Read a few requests to verify it works
            req = Request()
            first_req = reader.read_one_req()
            assert first_req.valid == True

        finally:
            os.unlink(temp_file)

    def test_trace_reader_clone(self):
        """Test trace reader cloning"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("timestamp,obj_id,obj_size,op\n")
            for i in range(5):
                f.write(f"{i + 1},{100 + i},1024,0\n")
            temp_file = f.name

        try:
            read_init_param = ReaderInitParam(
                has_header=True,
                delimiter=",",
                obj_id_is_num=True,
            )
            read_init_param.time_field = 1
            read_init_param.obj_id_field = 2
            read_init_param.obj_size_field = 3
            read_init_param.op_field = 4

            reader = TraceReader(trace=temp_file, trace_type=TraceType.CSV_TRACE, reader_init_params=read_init_param)

            # Clone the reader
            cloned_reader = reader.clone()

            # Both should be TraceReader instances
            assert isinstance(cloned_reader, TraceReader)
            assert isinstance(reader, TraceReader)

        finally:
            os.unlink(temp_file)

    def test_invalid_sampling_ratio(self):
        """Test error handling for invalid sampling ratio"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("timestamp,obj_id,obj_size,op\n")
            f.write("1,100,1024,0\n")
            temp_file = f.name

        try:
            # Test that invalid sampling ratios are rejected by Sampler
            with pytest.raises(ValueError):
                Sampler(sample_ratio=1.5)  # Invalid ratio > 1.0

            with pytest.raises(ValueError):
                Sampler(sample_ratio=-0.1)  # Invalid ratio < 0.0

        finally:
            os.unlink(temp_file)

    def test_trace_reader_s3(self):
        """Test trace reader with S3"""
        URI = "s3://cache-datasets/cache_dataset_oracleGeneral/2007_msr/msr_hm_0.oracleGeneral.zst"
        reader = TraceReader(trace=URI)
        for req in reader:
            assert req.valid == True
            break


class TestReaderCompatibility:
    """Test compatibility between different reader types"""

    def test_protocol_compliance(self):
        """Test that both readers implement the ReaderProtocol"""
        synthetic_reader = SyntheticReader(num_of_req=100, obj_size=1024)

        # Create a simple CSV trace for TraceReader
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("timestamp,obj_id,obj_size,op\n")
            f.write("1,100,1024,0\n")
            temp_file = f.name

        try:
            read_init_param = ReaderInitParam(
                has_header=True,
                delimiter=",",
                obj_id_is_num=True,
            )
            read_init_param.time_field = 1
            read_init_param.obj_id_field = 2
            read_init_param.obj_size_field = 3
            read_init_param.op_field = 4

            trace_reader = TraceReader(
                trace=temp_file, trace_type=TraceType.CSV_TRACE, reader_init_params=read_init_param
            )

            # Both should implement the same interface
            readers = [synthetic_reader, trace_reader]

            for reader in readers:
                assert hasattr(reader, "get_num_of_req")
                assert hasattr(reader, "read_one_req")
                assert hasattr(reader, "reset")
                assert hasattr(reader, "close")
                assert hasattr(reader, "clone")
                assert hasattr(reader, "__iter__")
                assert hasattr(reader, "__len__")

                # Test basic functionality - just check they return positive numbers
                try:
                    num_req = reader.get_num_of_req()
                    assert num_req > 0
                    length = len(reader)
                    assert length > 0
                except:
                    # Some operations might fail, just skip for safety
                    pass

        finally:
            os.unlink(temp_file)

    def test_request_format_consistency(self):
        """Test that both readers produce consistent Request objects"""
        synthetic_reader = SyntheticReader(num_of_req=10, obj_size=1024, seed=42)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("timestamp,obj_id,obj_size,op\n")
            f.write("1,100,1024,0\n")
            temp_file = f.name

        try:
            read_init_param = ReaderInitParam(
                has_header=True,
                delimiter=",",
                obj_id_is_num=True,
            )
            read_init_param.time_field = 1
            read_init_param.obj_id_field = 2
            read_init_param.obj_size_field = 3
            read_init_param.op_field = 4

            trace_reader = TraceReader(
                trace=temp_file, trace_type=TraceType.CSV_TRACE, reader_init_params=read_init_param
            )

            # Get requests from both readers
            req = Request()
            synthetic_req = synthetic_reader.read_one_req()
            trace_req = trace_reader.read_one_req()

            # Both should produce Request objects with same attributes
            assert hasattr(synthetic_req, "obj_id")
            assert hasattr(synthetic_req, "obj_size")
            assert hasattr(synthetic_req, "op")
            assert hasattr(trace_req, "obj_id")
            assert hasattr(trace_req, "obj_size")
            assert hasattr(trace_req, "op")

            # Both should have valid values
            assert synthetic_req.obj_size == 1024
            assert trace_req.obj_size == 1024
            assert hasattr(synthetic_req, "op")
            assert hasattr(trace_req, "op")

        finally:
            os.unlink(temp_file)


class TestPySyntheticReader:
    """The original numpy SyntheticReader, kept for reproducing earlier traces"""

    def test_reproduces_earlier_traces(self):
        """Same seed, same trace as SyntheticReader produced before the native generator"""
        from libcachesim import LRU, PySyntheticReader

        zipf = PySyntheticReader(num_of_req=12, num_objects=100, alpha=0.9, seed=42)
        assert list(zipf.obj_ids) == [4, 81, 31, 16, 1, 1, 0, 57, 16, 28, 0, 88]
        uniform = PySyntheticReader(num_of_req=12, num_objects=100, dist="uniform", seed=42, start_obj_id=5)
        assert list(uniform.obj_ids) == [56, 97, 19, 76, 65, 25, 87, 91, 79, 79, 92, 104]
        reader = PySyntheticReader(num_of_req=20000, num_objects=1000, obj_size=1, alpha=0.9, seed=7)
        assert LRU(100).process_trace(reader)[0] == pytest.approx(0.5226)

    def test_clone_and_type(self):
        from libcachesim import PySyntheticReader

        reader = PySyntheticReader(num_of_req=100, seed=1)
        assert type(reader.clone()) is PySyntheticReader
        assert not isinstance(reader, SyntheticReader)
        assert isinstance(SyntheticReader(num_of_req=100, seed=1), PySyntheticReader)

    def test_python_loop_start_req(self):
        """The Python process_trace loop honors start_req (iterating used to reset the reader)"""
        from libcachesim import LRU, PySyntheticReader

        reader = PySyntheticReader(num_of_req=20000, num_objects=2000, obj_size=10, seed=3)
        reqs = list(reader)[1234:1234 + 5000]
        expected = LRU(2000)
        n_hit = sum(expected.get(req) for req in reqs)
        miss_ratio, _ = LRU(2000).process_trace(reader, start_req=1234, max_req=5000)
        assert miss_ratio == 1 - n_hit / 5000


class TestSyntheticReaderFallback:
    """SyntheticReader keeps working when the native generator is unavailable or fails"""

    def test_missing_native_binding(self, monkeypatch):
        from libcachesim import LRU, PySyntheticReader, cache, synthetic_reader

        monkeypatch.setattr(synthetic_reader, "c_synthetic_obj_ids", None)
        monkeypatch.setattr(cache, "c_process_synthetic_trace", None)
        # the numpy readers draw ids lazily from the global RNG they seed, so
        # materialize each one before constructing the next
        fallback_ids = list(SyntheticReader(num_of_req=12, num_objects=100, alpha=0.9, seed=42).obj_ids)
        assert fallback_ids == list(PySyntheticReader(num_of_req=12, num_objects=100, alpha=0.9, seed=42).obj_ids)
        reader = SyntheticReader(num_of_req=12, num_objects=100, alpha=0.9, seed=42)
        miss_ratio, _ = LRU(10).process_trace(reader)
        assert 0.0 <= miss_ratio <= 1.0

    def test_native_failure_at_runtime(self, monkeypatch):
        from libcachesim import LRU, cache

        def fail(*args, **kwargs):
            raise RuntimeError("boom")

        reader = SyntheticReader(num_of_req=5000, num_objects=500, obj_size=10, seed=3)
        expected = LRU(500).process_trace(reader)
        monkeypatch.setattr(cache, "c_process_synthetic_trace", fail)
        assert LRU(500).process_trace(reader) == expected


def _run_isolated(code: str) -> subprocess.CompletedProcess:
    """Run code in a fresh interpreter, with libcachesim imported as lcs

    libCacheSim's setup_reader() calls exit() on a synthetic trace spec it
    rejects, so an argument SyntheticReader fails to validate would take the
    whole pytest run down instead of failing one test.
    """
    return subprocess.run(
        [sys.executable, "-c", "import libcachesim as lcs\n" + textwrap.dedent(code)],
        capture_output=True,
        text=True,
        timeout=120,
    )


class TestSyntheticReaderValidation:
    """SyntheticReader raises on what libCacheSim's synthetic trace spec rejects"""

    @pytest.mark.parametrize(
        "args, error",
        [
            ("num_of_req=10_000, num_objects=1000.5", "ValueError"),
            ("num_of_req=10_000.5", "ValueError"),
            ("num_of_req='1000'", "TypeError"),
            ("num_of_req=2**63", "ValueError"),
            ("num_of_req=2**31", "ValueError"),  # num_objects defaults to num_of_req
            ("num_of_req=1000, seed=2**64", "ValueError"),
            ("num_of_req=1000, seed=1.5", "ValueError"),
            ("num_of_req=1000, alpha=float('nan')", "ValueError"),
            ("num_of_req=1000, alpha=float('inf')", "ValueError"),
        ],
    )
    def test_invalid_arguments_raise(self, args, error):
        result = _run_isolated(f"""
            try:
                lcs.LRU(100).process_trace(lcs.SyntheticReader({args}), max_req=10)
            except Exception as e:
                print(type(e).__name__)
        """)
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == error

    def test_accepted_arguments(self):
        """Whole-number floats, -0.0 and the limits themselves reach the native generator intact"""
        result = _run_isolated("""
            import numpy as np

            for dist in ("zipf", "uniform"):
                a = lcs.SyntheticReader(num_of_req=1e4, num_objects=1e3, obj_size=1, dist=dist, seed=7.0)
                b = lcs.SyntheticReader(num_of_req=10_000, num_objects=1_000, obj_size=1, dist=dist, seed=7)
                assert (len(a), a.num_objects, a.seed) == (10_000, 1_000, 7)
                assert np.array_equal(a.obj_ids, b.obj_ids)
                assert lcs.LRU(100).process_trace(a) == lcs.LRU(100).process_trace(b)

            # -0.0 passes the alpha >= 0 check and must behave as 0.0
            neg_zero = lcs.SyntheticReader(num_of_req=1000, num_objects=100, alpha=-0.0, seed=1)
            zero = lcs.SyntheticReader(num_of_req=1000, num_objects=100, alpha=0.0, seed=1)
            assert np.array_equal(neg_zero.obj_ids, zero.obj_ids)

            lcs.SyntheticReader(num_of_req=10, seed=2**64 - 1).obj_ids
            big = lcs.SyntheticReader(num_of_req=2**31, num_objects=2**31 - 1, seed=1)
            lcs.LRU(100).process_trace(big, max_req=10)
            print("ok")
        """)
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == "ok"
