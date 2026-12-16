"""Build the SoC and launch the selected firmware's cocotb entry point."""

import argparse
from pathlib import Path
import sys

from cocotb_tools.runner import get_results, get_runner


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=("reaction", "racing", "control", "reverse"))
    display = parser.add_mutually_exclusive_group()
    display.add_argument("--interactive", action="store_true")
    display.add_argument("--gui", action="store_true")
    display.add_argument("--stress", action="store_true", help="racing memory test without waveform buffers")
    args = parser.parse_args()
    if args.stress and args.program != "racing":
        parser.error("--stress is only available for racing")
    if (args.interactive or args.gui) and args.program == "control":
        parser.error("control firmware is for automated tests")
    if args.program == "reverse" and not args.gui:
        parser.error("use --gui for the reverse demo or make test for its automated test")
    if args.interactive and not sys.stdin.isatty():
        parser.error("--interactive requires a terminal on stdin")

    root = Path(__file__).resolve().parents[1]
    if args.gui:
        try:
            import tkinter
        except ImportError:
            parser.error("--gui requires Tkinter in the selected Python interpreter")
        sys.path.append(str(root))

    mode = "gui" if args.gui else "demo" if args.interactive else "stress" if args.stress else "sim"
    build_dir = root / "build" / f"{args.program}_{mode}"
    parameters = {"PROGRAM_FILE": f'"build/{args.program}.bin"', "DATA_FILE": '""'}
    if args.program == "control":
        parameters = {"PROGRAM_FILE": '""', "DATA_FILE": '""'}
        test_module = "control_tb"
    elif args.program == "reverse":
        parameters = {"PROGRAM_FILE": '"programs/reverse.bin"',
                      "DATA_FILE": '"programs/reverse_ram.bin"'}
        test_module = "gui_reverse"
    elif args.gui:
        test_module = "gui_demo"
    else:
        test_module = f"{args.program}_{'demo' if args.interactive else 'stress' if args.stress else 'tb'}"
    runner = get_runner("icarus")
    runner.build(
        sources=sorted((root / "rtl").glob("*.v")),
        includes=[root / "rtl"],
        hdl_toplevel="soc_top",
        parameters=parameters,
        build_args=["-Wall", "-Wno-timescale"],
        build_dir=build_dir,
        always=True,
        waves=mode == "sim",
    )
    results = runner.test(
        test_module=test_module,
        hdl_toplevel="soc_top",
        test_dir=root,
        results_xml=str(build_dir / "results.xml"),
        extra_env={"SOC_GUI_PROGRAM": args.program} if args.gui else {},
        waves=mode == "sim",
    )
    tests, failures = get_results(results)
    if tests == 0 or failures:
        raise SystemExit(1)
