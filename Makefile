IVERILOG ?= iverilog
VVP ?= vvp
PYTHON ?= python3

LOCAL_BIN := $(firstword $(wildcard build/cocotb-env/bin build/venv/bin))
ifneq ($(LOCAL_BIN),)
RUN := PATH="$(CURDIR)/$(LOCAL_BIN):$$PATH"
endif

RTL := $(wildcard rtl/*.v)

.PHONY: test test-grade4 check-assembler test-assembled-reverse test-reaction demo-reaction
.PHONY: test-grade5 test-pipeline test-racing demo-racing synth-racing
.PHONY: gui-racing gui-reaction gui-reverse
test: build/reverse.vvp
	$(RUN) $(VVP) $<

test-grade4: check-assembler test-assembled-reverse test-reaction
test-grade5: test-grade4 test-pipeline test-cache test-racing test-stress test-isa

check-assembler: build/reverse.bin
	$(RUN) $(PYTHON) tb/check_reverse_image.py programs/reverse.bin $<
	$(RUN) $(PYTHON) -m unittest discover -s tb -p test_assembler.py

test-assembled-reverse: build/reverse_assembled.vvp build/reverse.bin
	$(RUN) $(VVP) $<

test-reaction: build/reaction.bin
	$(RUN) $(PYTHON) tb/run_sim.py reaction

demo-reaction: build/reaction.bin
	$(RUN) $(PYTHON) tb/run_sim.py reaction --interactive

test-racing: build/racing.bin
	$(RUN) $(PYTHON) tb/run_sim.py racing

.PHONY: test-cache test-isa test-stress
test-stress: build/racing.bin
	$(RUN) $(PYTHON) tb/run_sim.py racing --stress

test-cache:
	$(RUN) $(PYTHON) tb/run_cache.py

test-isa:
	$(RUN) $(PYTHON) tb/check_isa.py

test-pipeline: build/pipeline.bin
	$(RUN) $(PYTHON) tb/run_sim.py pipeline

demo-racing: build/racing.bin
	$(RUN) $(PYTHON) tb/run_sim.py racing --interactive

gui-racing: build/racing.bin
	$(RUN) $(PYTHON) tb/run_sim.py racing --gui

gui-reaction: build/reaction.bin
	$(RUN) $(PYTHON) tb/run_sim.py reaction --gui

gui-reverse:
	$(RUN) $(PYTHON) tb/run_sim.py reverse --gui

synth-racing: export YOWASP_MOUNT := /workspace=$(CURDIR)
synth-racing: export YOWASP_CACHE_DIR := $(CURDIR)/build/yowasp-cache
synth-racing: build/racing.bin
	$(RUN) yowasp-yosys -ql /workspace/build/synthesis.log -p 'read_verilog -defer -I/workspace/rtl /workspace/rtl/*.v /workspace/synth/soc_racing.v; synth_ice40 -top soc_racing -json /workspace/build/racing_ice40.json; check -assert'
	$(RUN) yowasp-nextpnr-ice40 --hx8k --package ct256 --json /workspace/build/racing_ice40.json --pcf-allow-unconstrained --freq 25 --seed 1 --report /workspace/build/racing_timing.json > build/racing_nextpnr.log 2>&1

build/%.bin: programs/%.asm assembler.py
	mkdir -p build
	$(RUN) $(PYTHON) assembler.py $< -o $@

build/pipeline.bin: tb/pipeline.asm assembler.py
	mkdir -p build
	$(RUN) $(PYTHON) assembler.py $< -o $@

build/reverse_assembled.vvp: REVERSE_PARAMETERS := -P 'reverse_tb.PROGRAM_FILE="build/reverse.bin"' -P 'reverse_tb.WAVE_FILE="build/reverse_assembled.vcd"' -P reverse_tb.PIPELINED=1
build/reverse.vvp build/reverse_assembled.vvp: $(RTL) rtl/opcodes.vh tb/reverse_tb.v
	mkdir -p build
	$(RUN) $(IVERILOG) -g2005 -Wall -I rtl -s reverse_tb $(REVERSE_PARAMETERS) -o $@ $(RTL) tb/reverse_tb.v
