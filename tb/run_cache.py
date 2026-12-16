"""Run focused cache-controller tests, independently of the CPU firmware."""
from pathlib import Path
from cocotb_tools.runner import get_results, get_runner

root = Path(__file__).resolve().parents[1]
build = root / "build/cache_sim"
runner = get_runner("icarus")
runner.build(sources=[root / "rtl/instruction_cache.v"], hdl_toplevel="instruction_cache",
             build_args=["-Wall"], build_dir=build, always=True, waves=True)
results = runner.test(test_module="cache_tb", hdl_toplevel="instruction_cache",
                      test_dir=root / "tb", results_xml=str(build / "results.xml"), waves=True)
tests, failures = get_results(results)
if not tests or failures:
    raise SystemExit(1)
