// SPDX-License-Identifier: GPL-3.0-or-later
// NoMaskedUrlPaste: the composer's "paste over a selection" callback.

// cb(out, selection, pasted) -> Option<String>: the one function loading the "[selection](link)"
// format template. It trims the pasted text; None means "paste as usual". The patch jumps from
// right after the trim to its own None exit, before anything is allocated.

enum { NMUP_CB, NMUP_NFN };
enum { NMUP_NDATA };

static const struct native_build NMUP_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NMUP_CB] = {0x1960a150, 0x1b0, 0x4180f9ac6e84bfe5},        // the whole callback
     },
     .patch = {
        // lea rdi, [rsp+0x38] (the link parse) -> jmp 0x1960a1e2 (out = None; return)
        {0x1960a17b, FROM(0x48, 0x8d, 0x7c, 0x24, 0x38), TO(0xeb, 0x65, 0x90, 0x90, 0x90)},
     }},
    {"2.0.102170",
     .fn = {
        [NMUP_CB] = {0x1960a670, 0x1b0, 0x9626d38699a0e314},        // the whole callback
     },
     .patch = {
        {0x1960a69b, FROM(0x48, 0x8d, 0x7c, 0x24, 0x38), TO(0xeb, 0x65, 0x90, 0x90, 0x90)},
     }},
    {"2.0.102204",
     .fn = {
        [NMUP_CB] = {0x19613c10, 0x1b0, 0x407e35c00d9f8c7b},        // the whole callback
     },
     .patch = {
        {0x19613c3b, FROM(0x48, 0x8d, 0x7c, 0x24, 0x38), TO(0xeb, 0x65, 0x90, 0x90, 0x90)},
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NMUP_CB] = {0x115e20a0, 0x13c, 0xc5759fe6bc781256},        // the whole callback
     },
     .patch = {
        // mov r8, rdx (the link parse) -> jmp 0x115e2148 (out = None; return)
        {0x115e20db, FROM(0x49, 0x89, 0xd0), TO(0xeb, 0x6b, 0x90)},
     }},
    {"2.0.102170",
     .fn = {
        [NMUP_CB] = {0x11704ed0, 0x13c, 0x864a67db83ead3e6},        // the whole callback
     },
     .patch = {
        {0x11704f0b, FROM(0x49, 0x89, 0xd0), TO(0xeb, 0x6b, 0x90)},
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [NMUP_CB] = {0x10d73d3ec, 0x180, 0x4b535c016118509e},       // the whole callback
     },
     .patch = {
        // sub x8, x29, #0x40; bl parse -> mov x8, #-1; b 0x10d73d47c (str x8, [out]; return)
        {0x10d73d41c, FROM(A64(0xd10103a8), A64(0x97ffdc32)), TO(A64(0x92800008), A64(0x14000017))},
     }},
    {"2.0.102170",
     .fn = {
        [NMUP_CB] = {0x10d73de2c, 0x180, 0x15daf8d52571b268},       // the whole callback
     },
     .patch = {
        {0x10d73de5c, FROM(A64(0xd10103a8), A64(0x97ffdc32)), TO(A64(0x92800008), A64(0x14000017))},
     }},
#endif
    {0},
};
