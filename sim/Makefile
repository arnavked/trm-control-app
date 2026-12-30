# Builds the program that apply() uses to run the real Verilog.
# Run it from the repo folder with:  make -C sim

VERILOG := $(sort $(wildcard ../rtl/*.v))

obj_dir/trm_sim: main.cpp $(VERILOG)
	verilator --cc --exe --build -j 4 -Wall --top-module trm_controller --Mdir obj_dir -o trm_sim $(VERILOG) main.cpp

.PHONY: clean
clean:
	rm -rf obj_dir
