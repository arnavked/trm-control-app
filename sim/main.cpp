// Runs the real Verilog controller once and prints its final state.
//
// Input, as command-line numbers:
//   tx_mode, then for each of the 16 modules: phase_code atten_code enable temp_c
//
// Output, as numbers:
//   pa_on lna_on spi_error, then for each module: phase_code atten_code enable
//
// trm_controller/bridge.py is the only user of this program. It checks all the
// values before they get here.

#include <cstdint>
#include <iostream>
#include <string>
#include <vector>

#include "Vtrm_controller.h"
#include "verilated.h"

constexpr int NUM_MODULES = 16;
constexpr int NUM_INPUTS = 1 + NUM_MODULES * 4;
constexpr int HALF_SPI_CYCLES = 2;  // the fastest SPI clock the controller allows
constexpr int SETTLE_CYCLES = 20;   // more than the 10 off cycles of a mode change

void run_cycles(Vtrm_controller& dut, int cycles) {
    for (int i = 0; i < cycles; i++) {
        dut.clk = 0;
        dut.eval();
        dut.clk = 1;
        dut.eval();
    }
}

// Sends one 16-bit message in SPI mode 0, highest bit first.
void send_message(Vtrm_controller& dut, uint32_t message) {
    dut.spi_cs_n = 0;
    for (int bit = 15; bit >= 0; bit--) {
        dut.spi_mosi = (message >> bit) & 1;
        run_cycles(dut, HALF_SPI_CYCLES);
        dut.spi_sclk = 1;
        run_cycles(dut, HALF_SPI_CYCLES);
        dut.spi_sclk = 0;
    }
    run_cycles(dut, HALF_SPI_CYCLES);
    dut.spi_cs_n = 1;
    run_cycles(dut, 4);  // time to pass through the input registers
}

// Verilator stores a wide signal as a list of 32-bit words. This reads the
// value of one module out of it.
template <typename Words>
uint32_t read_module(const Words& words, int module, int width) {
    uint32_t value = 0;
    for (int i = 0; i < width; i++) {
        const int bit = module * width + i;
        value |= ((words[bit / 32] >> (bit % 32)) & 1) << i;
    }
    return value;
}

int main(int argc, char** argv) {
    if (argc != 1 + NUM_INPUTS) {
        std::cerr << "expected " << NUM_INPUTS << " numbers, got " << argc - 1 << "\n";
        return 2;
    }
    std::vector<uint32_t> input;
    for (int i = 1; i < argc; i++) input.push_back(std::stoul(argv[i]));

    VerilatedContext context;
    Vtrm_controller dut{&context};

    // Set the mode and temperatures during reset, so that a hot module never
    // turns on, not even for a moment.
    dut.rst = 1;
    dut.load = 0;
    dut.spi_sclk = 0;
    dut.spi_cs_n = 1;
    dut.spi_mosi = 0;
    dut.tx_mode = input[0];
    for (int word = 0; word < 4; word++) dut.temp_c[word] = 0;
    for (int n = 0; n < NUM_MODULES; n++) {
        const uint32_t temp_c = input[1 + n * 4 + 3];
        dut.temp_c[n / 4] |= temp_c << (8 * (n % 4));
    }
    run_cycles(dut, 3);
    dut.rst = 0;
    run_cycles(dut, 1);

    for (uint32_t n = 0; n < NUM_MODULES; n++) {
        const uint32_t phase_code = input[1 + n * 4];
        const uint32_t atten_code = input[1 + n * 4 + 1];
        const uint32_t enable = input[1 + n * 4 + 2];
        send_message(dut, n << 12 | phase_code << 6 | atten_code << 1 | enable);
    }

    dut.load = 1;
    run_cycles(dut, 1);
    dut.load = 0;
    run_cycles(dut, SETTLE_CYCLES);

    std::cout << dut.pa_on << " " << dut.lna_on << " " << int(dut.spi_error) << "\n";
    for (int n = 0; n < NUM_MODULES; n++) {
        std::cout << read_module(dut.phase_code, n, 6) << " "
                  << read_module(dut.atten_code, n, 5) << " "
                  << ((dut.enable >> n) & 1) << "\n";
    }
    dut.final();
    return 0;
}
