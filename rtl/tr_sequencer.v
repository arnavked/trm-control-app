// Switches safely between transmit (PA on) and receive (LNA on).
//
// The PA and LNA must never be on together, because the strong outgoing
// signal could destroy the LNA. Two things make sure of this:
//   1. The single register tx_selected picks PA or LNA, so both can never be
//      picked at once.
//   2. tx_selected only changes while everything is off, and everything stays
//      off for OFF_CYCLES clock cycles.
//
// A reset also starts with a full off time, because the PA may have been on
// just before it. tx_mode must be in step with clk.
module tr_sequencer (
    input  wire clk,
    input  wire rst,
    input  wire tx_mode,       // 1 = transmit, 0 = receive
    output wire pa_allowed,
    output wire lna_allowed
);

    localparam [3:0] OFF_CYCLES = 4'd10;   // 200 ns at 50 MHz

    reg       amps_on;
    reg       tx_selected;
    reg [3:0] off_count;

    assign pa_allowed  = amps_on && tx_selected;
    assign lna_allowed = amps_on && !tx_selected;

    always @(posedge clk) begin
        if (rst) begin
            amps_on     <= 1'b0;
            tx_selected <= 1'b0;
            off_count   <= 4'd0;
        end else if (amps_on) begin
            if (tx_mode != tx_selected) begin
                amps_on   <= 1'b0;
                off_count <= 4'd0;
            end
        end else if (off_count == OFF_CYCLES - 4'd1) begin
            amps_on <= 1'b1;
        end else begin
            // tx_selected keeps following tx_mode here, so it has settled at
            // least one full cycle before anything turns on.
            tx_selected <= tx_mode;
            off_count   <= off_count + 4'd1;
        end
    end

endmodule
