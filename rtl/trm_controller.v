// Holds the settings of all 16 TR modules and switches their amplifiers.
//
// Message bits:  15 to 12 = module ID
//                11 to 6  = phase code
//                 5 to 1  = attenuator code
//                 0       = enable
//
// A new message goes into a waiting register first. The outputs only change
// when load is high, and then all 16 modules change on the same clock edge.
// load must be in step with clk. A message that finishes in the same cycle as
// load has to wait for the next load.
//
// tr_sequencer decides when the PAs or the LNAs may be on. A module's own
// amplifier then turns on only if that module is enabled.
module trm_controller (
    input  wire        clk,
    input  wire        rst,
    input  wire        spi_sclk,
    input  wire        spi_cs_n,
    input  wire        spi_mosi,
    input  wire        load,
    input  wire        tx_mode,      // 1 = transmit, 0 = receive, in step with clk
    output wire [95:0] phase_code,   // 6 bits per module, module 0 in the lowest bits
    output wire [79:0] atten_code,   // 5 bits per module, module 0 in the lowest bits
    output wire [15:0] enable,       // 1 bit per module, module 0 in the lowest bit
    output wire [15:0] pa_on,
    output wire [15:0] lna_on
);

    wire [15:0] message;
    wire        message_done;

    spi_receiver receiver (
        .clk          (clk),
        .rst          (rst),
        .spi_sclk     (spi_sclk),
        .spi_cs_n     (spi_cs_n),
        .spi_mosi     (spi_mosi),
        .message      (message),
        .message_done (message_done)
    );

    wire pa_allowed;
    wire lna_allowed;

    tr_sequencer sequencer (
        .clk         (clk),
        .rst         (rst),
        .tx_mode     (tx_mode),
        .pa_allowed  (pa_allowed),
        .lna_allowed (lna_allowed)
    );

    assign pa_on  = enable & {16{pa_allowed}};
    assign lna_on = enable & {16{lna_allowed}};

    // Each entry holds message bits 11 to 0 for one module.
    reg [11:0] waiting [0:15];
    reg [11:0] active  [0:15];

    integer i;

    always @(posedge clk) begin
        if (rst) begin
            for (i = 0; i < 16; i = i + 1) begin
                waiting[i] <= 12'd0;
                active[i]  <= 12'd0;
            end
        end else begin
            if (message_done)
                waiting[message[15:12]] <= message[11:0];

            if (load)
                for (i = 0; i < 16; i = i + 1)
                    active[i] <= waiting[i];
        end
    end

    genvar n;
    generate
        for (n = 0; n < 16; n = n + 1) begin : module_outputs
            assign phase_code[n*6 +: 6] = active[n][11:6];
            assign atten_code[n*5 +: 5] = active[n][5:1];
            assign enable[n]            = active[n][0];
        end
    endgenerate

endmodule
