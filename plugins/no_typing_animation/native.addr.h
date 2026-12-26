// SPDX-License-Identifier: GPL-3.0-or-later
// NoTypingAnimation: where the typing dots pick their animated look (leyline's
// typing_dots_native.rs).

// Each dot is made by the function whose panic Locations are lines 107 and 108: when the
// animation's tag says "running" it computes the bounce, else it takes the still look. The patch
// makes that branch always take the still look.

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
    {"2.0.102170",
     .fn = {
        [NTA_DOT] = {0x150ca1b0, 0x1e0, 0xae4cd84a1e3c7fd8},       // the whole function
     },
     .patch = {
        {0x150ca1d5, FROM(0x75, 0x31), TO(0xeb, 0x31)},            // cmp dword [state], 1; jne still -> jmp still
     }},
    {"2.0.102204",
     .fn = {
        [NTA_DOT] = {0x150d3800, 0x1e0, 0x11e4fc4784f48f73},       // the whole function
     },
     .patch = {
        {0x150d3825, FROM(0x75, 0x31), TO(0xeb, 0x31)},            // cmp dword [state], 1; jne still -> jmp still
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [NTA_DOT] = {0xaffdfe0, 0x1fa, 0xe95018aeec78a65f},        // the whole function
     },
     .patch = {
        {0xaffe02e, FROM(0x75, 0x24), TO(0xeb, 0x24)},             // cmp dword [state], 1; jne still -> jmp still
     }},
    {"2.0.102170",
     .fn = {
        [NTA_DOT] = {0xaffdfe0, 0x1fa, 0xe7b9f1a4e0d96bd0},        // the whole function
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
    {"2.0.102170",
     .fn = {
        [NTA_DOT] = {0x109d28d68, 0x174, 0xd8d2869036bac4c5},      // the whole function
     },
     .patch = {
        {0x109d28da8, FROM(A64(0x34000109)), TO(A64(0x14000008))},   // ldr w9, [state]; cbz w9, still -> b still
     }},
#endif
    {0},
};
