// SPDX-License-Identifier: GPL-3.0-or-later
// NoMosaic: where Phoenix lays a message's pictures and videos out as a grid.

// NM_MOSAIC  mosaic(this, &model, cx) -> element (NULL for none): the one function loading
//            "MessageMediaMosaic.module__visualMediaIt...". The model's items are a Vec (pointer
//            +8, count +0x10); a count of 1 draws that item unscaled, larger ones call NM_ROWS.
//            Then come the other attachments (a list at +0x20/+0x28) and, unless the byte at +0x9f
//            or +0xa1 is set, a "clip-message-notice".
// NM_CHILD   (column, element) -> column: the callee NM_MOSAIC calls most
// NM_ROWS    rows(out, &model, items, count). Its `imul ..., 0x2d8` (arm64 `mov w8, #0x2d8`) is an
//            item's size, which the plugin steps by. Checked whole for it, as NM_MOSAIC is for the
//            offsets.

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
    {"2.0.102170",
     .fn = {
        [NM_MOSAIC] = {0x1137276e, 0xa15, 0x57080688000efa7d},   // the whole function
        [NM_ROWS]   = {0x112dcb3f, 0x175, 0x71e987956a637324},   // the whole function
        [NM_CHILD]  = {0x13eb025b, 0x40, 0x1e3ef34ae412e47c},    // its start only
     },
     .start = {
        [NM_MOSAIC] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x08, 0x03, 0x00, 0x00),   // push rbp, r15, r14, r13, r12, rbx; sub rsp, 0x308
     }},
    {"2.0.102204",
     .fn = {
        [NM_MOSAIC] = {0x11378aae, 0xa15, 0x3611d5053226c7f4},   // the whole function
        [NM_ROWS]   = {0x112e2e7f, 0x175, 0x7e796e889eec5cdd},   // the whole function
        [NM_CHILD]  = {0x13eb98db, 0x40, 0x94169fc5aff105a4},    // its start only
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
    {"2.0.102170",
     .fn = {
        [NM_MOSAIC] = {0x7fdd643, 0xa20, 0xd6c196cbc858b4ee},    // the whole function
        [NM_ROWS]   = {0x7f1e5ac, 0x138, 0x588107bfddaa2de9},    // the whole function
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
    {"2.0.102170",
     .fn = {
        [NM_MOSAIC] = {0x10677bd34, 0x798, 0x9abf2183b485de7a},  // the whole function
        [NM_ROWS]   = {0x1067260b8, 0x13c, 0xd113e4aa4962a614},  // the whole function
        [NM_CHILD]  = {0x10916c898, 0x40, 0xb3fc660e336936a0},   // its start only
     },
     .start = {
        [NM_MOSAIC] = START(A64(0x6db82beb), A64(0x6d0123e9), A64(0xa9026ffc), A64(0xa90367fa)),   // stp d11, d10, [sp, #-0x80]!; stp d9, d8 / x28, x27 / x26, x25
     }},
#endif
    {0},
};
