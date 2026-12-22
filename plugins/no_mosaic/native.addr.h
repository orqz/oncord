// SPDX-License-Identifier: GPL-3.0-or-later

enum { NM_MOSAIC, NM_ROWS, NM_CHILD, NM_NFN };
enum { NM_NDATA };

static const struct native_build NM_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NM_MOSAIC] = {0x1137242e, 0xa15, 0x3505d0acdc78bce3},   // the whole function
        [NM_ROWS]   = {0x112dc7ff, 0x175, 0x121c0b44c0ff9b0d},   // the whole function
        [NM_CHILD]  = {0x13eaff1b, 0x40, 0xda634f25fba59ea2},    // its start only
     },
     .start = {
        [NM_MOSAIC] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x08, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x308
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NM_MOSAIC] = {0x7fdd643, 0xa20, 0x4a0aac2b61a98831},    // the whole function
        [NM_ROWS]   = {0x7f1e5ac, 0x138, 0x8243b84365a6aa3f},    // the whole function
        [NM_CHILD]  = {0xa0055ad, 0x40, 0x0dbb316e47a0bfc9},     // its start only
     },
     .start = {
        [NM_MOSAIC] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x88, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rsi, rdi, rbx; sub rsp, 0x388
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [NM_MOSAIC] = {0x10677bd34, 0x798, 0xe4689fe53101fb5e},  // the whole function
        [NM_ROWS]   = {0x1067260b8, 0x13c, 0xbf66af1cd6e78cee},  // the whole function
        [NM_CHILD]  = {0x10916c898, 0x40, 0xb3fc660e336936a0},   // its start only
     },
     .start = {
        [NM_MOSAIC] = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8 / x28, x27 / x26, x25
     }},
#endif
    {0},
};
