// SPDX-License-Identifier: GPL-3.0-or-later
// AlwaysTrust: where Phoenix decides what a link click does.

// AT_CLASSIFY, classify(out, ...) -> out (ops-chat masked_links.rs), writes a verdict to *out: 0x4c
// opens, 0x4d asks first (+0x38: web link or app protocol), 0x4f warns about a download, 0x50
// refuses a blocked domain. It checks the download, the blocked domain, then the trusted sites or
// protocols.

// The first AT_NDOMAIN patches of a build are the domain set, the rest the file set:
//   domain  no trusted site found: go to the "open" exit, where the verdict register already holds
//           0x4c and the url is still owned
//   file    instead of 0x4f, go on to the blocked-domain check
// Never patch the blocked-domain check or the protocol check.

enum { AT_CLASSIFY, AT_NFN };
enum { AT_NDATA };

#define AT_NDOMAIN 1
static const struct native_build AT_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [AT_CLASSIFY] = {0x1738b48c, 0xef0, 0x670074ad8ec594b6},    // the whole function
     },
     .patch = {
        // domain: mov rsi, [rsp+0x28] (on to the 0x4d question) -> jmp open
        {0x1738bfc3, FROM(0x48, 0x8b, 0x74, 0x24, 0x28), TO(0xe9, 0x8d, 0xf8, 0xff, 0xff)},
        // file: jmp out with 0x4f -> jmp to the blocked-domain check
        {0x1738b795, FROM(0xe9, 0xbb, 0x00, 0x00, 0x00), TO(0xe9, 0x7e, 0x00, 0x00, 0x00)},
     }},
    {"2.0.102170",
     .fn = {
        [AT_CLASSIFY] = {0x1738b7cc, 0xef0, 0x29cb6c463af0b65d},    // the whole function
     },
     .patch = {
        // domain: mov rsi, [rsp+0x28] (on to the 0x4d question) -> jmp open
        {0x1738c303, FROM(0x48, 0x8b, 0x74, 0x24, 0x28), TO(0xe9, 0x8d, 0xf8, 0xff, 0xff)},
        // file: jmp out with 0x4f -> jmp to the blocked-domain check
        {0x1738bad5, FROM(0xe9, 0xbb, 0x00, 0x00, 0x00), TO(0xe9, 0x7e, 0x00, 0x00, 0x00)},
     }},
    {"2.0.102204",
     .fn = {
        [AT_CLASSIFY] = {0x17394e0c, 0xef0, 0xf4720700dd7dc0a1},    // the whole function
     },
     .patch = {
        // domain: mov rsi, [rsp+0x28] (on to the 0x4d question) -> jmp open
        {0x17395943, FROM(0x48, 0x8b, 0x74, 0x24, 0x28), TO(0xe9, 0x8d, 0xf8, 0xff, 0xff)},
        // file: jmp out with 0x4f -> jmp to the blocked-domain check
        {0x17395115, FROM(0xe9, 0xbb, 0x00, 0x00, 0x00), TO(0xe9, 0x7e, 0x00, 0x00, 0x00)},
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [AT_CLASSIFY] = {0x10c2b809, 0xf88, 0x4cdfe427657ed095},    // the whole function
     },
     .patch = {
        // domain: mov rdx, [rbp+0x328] (on to the 0x4d question) -> jmp open; xchg ax, ax
        {0x10c2c41c, FROM(0x48, 0x8b, 0x95, 0x28, 0x03, 0x00, 0x00), TO(0xe9, 0x67, 0xf9, 0xff, 0xff, 0x66, 0x90)},
        // file: jmp out with 0x4f -> jmp to the blocked-domain check (the next instruction)
        {0x10c2bd3e, FROM(0xeb, 0x48), TO(0xeb, 0x00)},
     }},
    {"2.0.102170",
     .fn = {
        [AT_CLASSIFY] = {0x10c31329, 0xf88, 0xef3aac9fe90854a4},    // the whole function
     },
     .patch = {
        // domain: mov rdx, [rbp+0x328] (on to the 0x4d question) -> jmp open; xchg ax, ax
        {0x10c31f3c, FROM(0x48, 0x8b, 0x95, 0x28, 0x03, 0x00, 0x00), TO(0xe9, 0x67, 0xf9, 0xff, 0xff, 0x66, 0x90)},
        // file: jmp out with 0x4f -> jmp to the blocked-domain check (the next instruction)
        {0x10c3185e, FROM(0xeb, 0x48), TO(0xeb, 0x00)},
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [AT_CLASSIFY] = {0x10b73b27c, 0xdf4, 0x00fb649aee9d14d3},   // the whole function
     },
     .patch = {
        // domain: tbnz w0, #0, open (a trusted site) -> b open
        {0x10b73bce0, FROM(A64(0x3707d580)), TO(A64(0x17fffeac))},
        // file: b out with 0x4f -> b to the blocked-domain check (the next instruction)
        {0x10b73b730, FROM(A64(0x14000019)), TO(A64(0x14000001))},
     }},
    {"2.0.102170",
     .fn = {
        [AT_CLASSIFY] = {0x10b73b27c, 0xdf4, 0xffa59bc46ecebd74},   // the whole function
     },
     .patch = {
        // domain: tbnz w0, #0, open (a trusted site) -> b open
        {0x10b73bce0, FROM(A64(0x3707d580)), TO(A64(0x17fffeac))},
        // file: b out with 0x4f -> b to the blocked-domain check (the next instruction)
        {0x10b73b730, FROM(A64(0x14000019)), TO(A64(0x14000001))},
     }},
#endif
    {0},
};
