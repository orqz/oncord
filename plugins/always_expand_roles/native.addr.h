// SPDX-License-Identifier: GPL-3.0-or-later
// AlwaysExpandRoles: where a profile popout collapses its role list.

// Before the role section, the popout calls helper(expanded, roles...), which works out "collapsed"
// and how many roles to show, then picks the toggle's state, 2 (no toggle) when all fit. The
// patches:
//   collapsed is always 0: xor 1 -> xor 0 (arm64 eor #1 -> mov)
//   every role is shown: cmovne -> cmovae, which always moves after the test (arm64 csel ne -> al)
//   the state is always 2: cmovne -> cmovo, which never moves after the test (arm64 csel eq -> al)

// To find them: one function loads "Collapse Roles". Its only caller builds the list, that one's
// caller is the section, the section's caller the popout. The helper is called right before the
// section and has no other caller.

enum { AER_HELPER, AER_POPOUT, AER_NFN };
enum { AER_NDATA };

static const struct native_build AER_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [AER_HELPER] = {0x12153593, 0x8f,   0x9c1c22db77a487a1},   // the whole function
        [AER_POPOUT] = {0xbc69b80,  0x100,  0xc797c52652ed9257},   // 0x100 bytes around the patch (the popout 0xbc69464 is 0x86b8 long)
     },
     .patch = {
        {0x121535b8, FROM(0x41, 0x80, 0xf1, 0x01), TO(0x41, 0x80, 0xf1, 0x00)},   // xor r9b, 1 -> xor r9b, 0: never collapsed
        {0x121535c7, FROM(0x48, 0x0f, 0x45, 0xca), TO(0x48, 0x0f, 0x43, 0xca)},   // cmovne rcx, rdx -> cmovae: every role
        {0xbc69bf8,  FROM(0x44, 0x0f, 0x45, 0xd9), TO(0x44, 0x0f, 0x40, 0xd9)},   // cmovne r11d, ecx -> cmovo: state 2, no toggle
     }},
    {"2.0.102170",
     .fn = {
        [AER_HELPER] = {0x121538d3, 0x8f,   0x9714b4045148d29e},   // the whole function
        [AER_POPOUT] = {0xbc69ec0,  0x100,  0x5b1e01fb2ae520e2},
     },
     .patch = {
        {0x121538f8, FROM(0x41, 0x80, 0xf1, 0x01), TO(0x41, 0x80, 0xf1, 0x00)},   // xor r9b, 1 -> xor r9b, 0: never collapsed
        {0x12153907, FROM(0x48, 0x0f, 0x45, 0xca), TO(0x48, 0x0f, 0x43, 0xca)},   // cmovne rcx, rdx -> cmovae: every role
        {0xbc69f38,  FROM(0x44, 0x0f, 0x45, 0xd9), TO(0x44, 0x0f, 0x40, 0xd9)},   // cmovne r11d, ecx -> cmovo: state 2, no toggle
     }},
    {"2.0.102204",
     .fn = {
        [AER_HELPER] = {0x12159c13, 0x8f,   0x8498d1426f4f4bea},   // the whole function
        [AER_POPOUT] = {0xbc6be80,  0x100,  0x40a8a7668c1b7acc},
     },
     .patch = {
        {0x12159c38, FROM(0x41, 0x80, 0xf1, 0x01), TO(0x41, 0x80, 0xf1, 0x00)},   // xor r9b, 1 -> xor r9b, 0: never collapsed
        {0x12159c47, FROM(0x48, 0x0f, 0x45, 0xca), TO(0x48, 0x0f, 0x43, 0xca)},   // cmovne rcx, rdx -> cmovae: every role
        {0xbc6bef8,  FROM(0x44, 0x0f, 0x45, 0xd9), TO(0x44, 0x0f, 0x40, 0xd9)},   // cmovne r11d, ecx -> cmovo: state 2, no toggle
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [AER_HELPER] = {0x8f7e51d, 0xa0,   0x2dbc72e29f56a809},    // the whole function
        [AER_POPOUT] = {0x116c3c0, 0x100,  0x39deefef6e858254},    // 0x100 bytes around the patch (the popout 0x116bc43 is 0x8475 long)
     },
     .patch = {
        {0x8f7e554, FROM(0x41, 0x80, 0xf3, 0x01), TO(0x41, 0x80, 0xf3, 0x00)},   // xor r11b, 1 -> xor r11b, 0
        {0x8f7e562, FROM(0x4d, 0x0f, 0x45, 0xc8), TO(0x4d, 0x0f, 0x43, 0xc8)},   // cmovne r9, r8 -> cmovae
        {0x116c434, FROM(0x44, 0x0f, 0x45, 0xc2), TO(0x44, 0x0f, 0x40, 0xc2)},   // cmovne r8d, edx -> cmovo
     }},
    {"2.0.102170",
     .fn = {
        [AER_HELPER] = {0x8f7e51d, 0xa0,   0x2dbc72e29f56a809},    // the whole function
        [AER_POPOUT] = {0x116c3c0, 0x100,  0x02d8787362820334},
     },
     .patch = {
        {0x8f7e554, FROM(0x41, 0x80, 0xf3, 0x01), TO(0x41, 0x80, 0xf3, 0x00)},   // xor r11b, 1 -> xor r11b, 0
        {0x8f7e562, FROM(0x4d, 0x0f, 0x45, 0xc8), TO(0x4d, 0x0f, 0x43, 0xc8)},   // cmovne r9, r8 -> cmovae
        {0x116c434, FROM(0x44, 0x0f, 0x45, 0xc2), TO(0x44, 0x0f, 0x40, 0xc2)},   // cmovne r8d, edx -> cmovo
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [AER_HELPER] = {0x107565b6c, 0x7c,   0x8b83673cc293a6f0},  // the whole function
        [AER_POPOUT] = {0x100cc5f80, 0x100,  0xd23363d55f6dcea8},  // 0x100 bytes around the patch (the popout 0x100cc59e8 is 0x7024 long)
     },
     .patch = {
        {0x107565b8c, FROM(A64(0x52000068)), TO(A64(0x2a0303e8))},   // eor w8, w3, #1 -> mov w8, w3
        {0x107565b9c, FROM(A64(0x9a821028)), TO(A64(0x9a82e028))},   // csel x8, x1, x2, ne -> al: every role
        {0x100cc5ffc, FROM(A64(0x1a880128)), TO(A64(0x1a88e128))},   // csel w8, w9, w8, eq -> al: 2, no toggle
     }},
    {"2.0.102170",
     .fn = {
        [AER_HELPER] = {0x107565b6c, 0x7c,   0x8b83673cc293a6f0},  // the whole function
        [AER_POPOUT] = {0x100cc5f80, 0x100,  0xb147865fda2c452f},
     },
     .patch = {
        {0x107565b8c, FROM(A64(0x52000068)), TO(A64(0x2a0303e8))},   // eor w8, w3, #1 -> mov w8, w3
        {0x107565b9c, FROM(A64(0x9a821028)), TO(A64(0x9a82e028))},   // csel x8, x1, x2, ne -> al: every role
        {0x100cc5ffc, FROM(A64(0x1a880128)), TO(A64(0x1a88e128))},   // csel w8, w9, w8, eq -> al: 2, no toggle
     }},
#endif
    {0},
};
