// Receives one 16-bit SPI message (mode 0, highest bit first).
//
// The SPI pins are not in step with our clock, so each one first passes
// through two registers. After that they are safe to use.
// Each half of the SPI clock must last at least 2 cycles of clk, so with a
// 50 MHz clk the SPI clock can be at most 12.5 MHz.
module spi_receiver (
    input  wire        clk,
    input  wire        rst,
    input  wire        spi_sclk,
    input  wire        spi_cs_n,      // low while a message is being sent
    input  wire        spi_mosi,
    output reg  [15:0] message,
    output wire        message_done   // high for one clk cycle after a message ends
);

    // Bit 0 is the newest value and the highest bit is the oldest.
    // The third register for sclk and cs_n lets us see when they change.
    reg [2:0] sclk_sync;
    reg [2:0] cs_n_sync;
    reg [1:0] mosi_sync;

    wire sclk_rise = (sclk_sync[2:1] == 2'b01);
    wire selected  = !cs_n_sync[1];

    assign message_done = (cs_n_sync[2:1] == 2'b01);

    always @(posedge clk) begin
        if (rst) begin
            sclk_sync <= 3'b000;
            cs_n_sync <= 3'b111;
            mosi_sync <= 2'b00;
            message   <= 16'd0;
        end else begin
            sclk_sync <= {sclk_sync[1:0], spi_sclk};
            cs_n_sync <= {cs_n_sync[1:0], spi_cs_n};
            mosi_sync <= {mosi_sync[0], spi_mosi};

            // SPI mode 0: read the data bit when sclk goes up.
            if (selected && sclk_rise)
                message <= {message[14:0], mosi_sync[1]};
        end
    end

endmodule
