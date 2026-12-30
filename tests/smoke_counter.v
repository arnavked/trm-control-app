// A tiny counter, used only to prove that Verilator and cocotb work together.
// It is not part of the radar controller.
module smoke_counter (
    input  wire       clk,
    input  wire       rst,
    output reg  [3:0] count
);

    always @(posedge clk) begin
        if (rst)
            count <= 4'd0;
        else
            count <= count + 4'd1;
    end

endmodule
