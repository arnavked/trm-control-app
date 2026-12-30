// Receives one 16-bit SPI message (mode 0, highest bit first).
// A message that is not exactly 16 bits long is reported as an error.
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
    // One of these two is high for one clk cycle after a message ends.
    output wire        message_done,  // it had exactly 16 bits
    output wire        message_error  // it was too short or too long
);

    // Bit 0 is the newest value and the highest bit is the oldest.
    // The third register for sclk and cs_n lets us see when they change.
    reg [2:0] sclk_sync;
    reg [2:0] cs_n_sync;
    reg [1:0] mosi_sync;

    // Counts the bits of this message. It stops at 17, which means "too many",
    // so that a very long message can never count round to 16 again.
    reg [4:0] bit_count;

    wire sclk_rise = (sclk_sync[2:1] == 2'b01);
    wire selected  = !cs_n_sync[1];
    wire ended     = (cs_n_sync[2:1] == 2'b01);

    assign message_done  = ended && (bit_count == 5'd16);
    assign message_error = ended && (bit_count != 5'd16);

    always @(posedge clk) begin
        if (rst) begin
            sclk_sync <= 3'b000;
            cs_n_sync <= 3'b111;
            mosi_sync <= 2'b00;
            message   <= 16'd0;
            bit_count <= 5'd0;
        end else begin
            sclk_sync <= {sclk_sync[1:0], spi_sclk};
            cs_n_sync <= {cs_n_sync[1:0], spi_cs_n};
            mosi_sync <= {mosi_sync[0], spi_mosi};

            // SPI mode 0: read the data bit when sclk goes up.
            if (!selected) begin
                bit_count <= 5'd0;
            end else if (sclk_rise) begin
                message <= {message[14:0], mosi_sync[1]};
                if (bit_count != 5'd17)
                    bit_count <= bit_count + 5'd1;
            end
        end
    end

endmodule
