// SPDX-License-Identifier: GPL-3.0-or-later

enum { NTA_DOT, NTA_NFN };
enum { NTA_NDATA };

static const struct native_build NTA_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [NTA_DOT] = {0x150c9e70, 0x1e0, 0x129ccfa76608b3d1},       // the whole function
     },
     .patch = {
        {0x150c9e95, FROM(0x75, 0x31), TO(0xeb, 0x31)},            // cmp dword [state], 1; jne still -> jmp still
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NTA_DOT] = {0xaffdfe0, 0x1fa, 0xe95018aeec78a65f},        // the whole function
     },
     .patch = {
        {0xaffe02e, FROM(0x75, 0x24), TO(0xeb, 0x24)},             // cmp dword [state], 1; jne still -> jmp still
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [NTA_DOT] = {0x109d28d68, 0x174, 0x540b51ef6c735775},      // the whole function
     },
     .patch = {
        {0x109d28da8, FROM(A64(0x34000109)), TO(A64(0x14000008))},   // ldr w9, [state]; cbz w9, still -> b still
     }},
#endif
    {0},
};
