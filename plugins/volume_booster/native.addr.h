// SPDX-License-Identifier: GPL-3.0-or-later
// VolumeBooster: the 200 % ceilings of user and stream volume. A volume is an amplitude in percent,
// shown on a curve (docs/phoenix-notes.md): the slider's 400 % is 794.3.

// Limits on the slider's percent, 200.0 -> 400.0:
//   MENU          the menus' volume slider, range(0, 200, value), called by the function holding
//                 "USER_VOLUME"
//   DRAG, FILL, KEYS  the stream button's slider (voice/stream_volume.rs: line 313 drag, 142/503
//                     fill, 269 keys)
//   SHOWN         amplitude -> slider percent, min(200, v). Called by the callers of MENU, and by
//                 FILL and KEYS.
// Limits on the amplitude, 200.0 -> 800.0 (native.c holds the exact top):
//   USER_CLAMP, STREAM_CLAMP  the voice store's (ops/local_audio.rs, lines 104/245/263; they load
//                             "user" and "stream")
//   ENGINE        the voice driver's clamp of a keyed local volume (call/driver.rs lines
//                 2349/2378/2773)

// ACTION, hooked: (media engine, its vtable, action) hands a voice action to the media engine. A
// jump table over the action's tag; its caller holds "voice: dropped a media action queued". The
// tags and vtable offsets are the same on every OS.

// x86-64 reads each limit through [rip + disp32], which is pointed at a 400.0 or 800.0 already in
// rodata (a data entry, checked). arm64 has it as an immediate.

enum { VB_USER_CLAMP, VB_STREAM_CLAMP, VB_ENGINE, VB_MENU, VB_DRAG, VB_FILL, VB_KEYS, VB_SHOWN, VB_ACTION, VB_NFN };
// x86-64 only: the numbers the loads are pointed at (arm64 needs none)
enum { VB_NDATA, VB_400 = VB_NDATA, VB_400D, VB_800 };

static const struct native_build VB_BUILDS[] = {
#if NATIVE_LINUX
    // 200.0 at 0x1942400 (rodata), as f64 at 0x192f918
    {"2.0.101989",
     .fn = {
        [VB_USER_CLAMP]   = {0x17ab41d0, 0x530,  0xa0bf7b4beb07c6c8},   // the whole function
        [VB_STREAM_CLAMP] = {0x17ab5040, 0x530,  0x7f3d32ac84dbea14},   // the whole function
        [VB_ENGINE]       = {0x18b25b25, 0x259,  0x670fc83c7a2f617a},   // the whole function (caller 0x16a305cb, call/driver.rs)
        [VB_MENU]         = {0xedc37da,  0x25f,  0xab11c6ae919dd9b1},   // the whole function (caller 0xf015b14, "USER_VOLUME")
        [VB_DRAG]         = {0xf02665c,  0x141,  0x0cec87a9c30e1e62},   // the whole function
        [VB_FILL]         = {0xf02679d,  0x16a4, 0x5577f653f65b5ff7},   // the whole function
        [VB_KEYS]         = {0xee10e15,  0x1ec,  0x54f52f22055ad290},   // the whole function
        [VB_SHOWN]        = {0x140bb42c, 0x70,   0xdd16369e84c87957},   // the whole function
        [VB_ACTION]       = {0x18b96118, 0x533,  0xb5e9a85d12d43a55},   // the whole function
     },
     .start = {
        [VB_ACTION] = START(0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x20, 0x48, 0x89, 0xd3, 0x49, 0x89, 0xf6),   // push r15; push r14; push rbx; sub rsp, 0x20; mov rbx, rdx; mov r14, rsi
     },
     .data = {
        [VB_400]          = {0x17437e4,  0x4,    0x4a7d837f9b8c2a14},   // 400.0f
        [VB_400D]         = {0x1928a40,  0x8,    0xa8e00232282edca4},   // 400.0
        [VB_800]          = {0x193402c,  0x4,    0x4c30827f9cfdbce1},   // 800.0f
     },
     .patch = {
        {0x17ab4249, FROM(0xf3, 0x0f, 0x10, 0x15, 0xaf, 0xe1, 0xe8, 0xe9), TO(0xf3, 0x0f, 0x10, 0x15, 0xdb, 0xfd, 0xe7, 0xe9)},   // movss xmm2, [200.0] -> [800.0]
        {0x17ab50b9, FROM(0xf3, 0x0f, 0x10, 0x15, 0x3f, 0xd3, 0xe8, 0xe9), TO(0xf3, 0x0f, 0x10, 0x15, 0x6b, 0xef, 0xe7, 0xe9)},   // movss xmm2
        {0x18b25b67, FROM(0xf3, 0x0f, 0x10, 0x05, 0x91, 0xc8, 0xe1, 0xe8), TO(0xf3, 0x0f, 0x10, 0x05, 0xbd, 0xe4, 0xe0, 0xe8)},   // movss xmm0
        {0xedc388b,  FROM(0xf3, 0x0f, 0x10, 0x0d, 0x6d, 0xeb, 0xb7, 0xf2), TO(0xf3, 0x0f, 0x10, 0x0d, 0x51, 0xff, 0x97, 0xf2)},   // movss xmm1 (the slider's max)
        {0xf02672e,  FROM(0xf3, 0x0f, 0x59, 0x05, 0xca, 0xbc, 0x91, 0xf2), TO(0xf3, 0x0f, 0x59, 0x05, 0xae, 0xd0, 0x71, 0xf2)},   // mulss xmm0
        {0xf02698d,  FROM(0xf3, 0x0f, 0x5e, 0x05, 0x6b, 0xba, 0x91, 0xf2), TO(0xf3, 0x0f, 0x5e, 0x05, 0x4f, 0xce, 0x71, 0xf2)},   // divss xmm0
        {0xee10f63,  FROM(0xf3, 0x0f, 0x5d, 0x05, 0x95, 0x14, 0xb3, 0xf2), TO(0xf3, 0x0f, 0x5d, 0x05, 0x79, 0x28, 0x93, 0xf2)},   // minss xmm0
        {0x140bb48b, FROM(0xf2, 0x0f, 0x5d, 0x05, 0x85, 0x44, 0x87, 0xed), TO(0xf2, 0x0f, 0x5d, 0x05, 0xad, 0xd5, 0x86, 0xed)},   // minsd xmm0, [200.0] -> [400.0]
     }},
#elif NATIVE_WINDOWS
    // 200.0 at 0x1412cb78 (.rdata), as f64 at 0x141ef7c0
    {"2.0.101989",
     .fn = {
        [VB_USER_CLAMP]   = {0xc5f6080,  0x7c1,  0xde85af990df6183c},   // the whole function
        [VB_STREAM_CLAMP] = {0xc5f7ac0,  0x7c1,  0x362db8cdc2d5277f},   // the whole function
        [VB_ENGINE]       = {0x104f57a7, 0x259,  0xacb57bbc5f022409},   // the whole function
        [VB_MENU]         = {0x456fef7,  0x1f0,  0xff23860fac124f24},   // the whole function
        [VB_DRAG]         = {0x4add678,  0x12b,  0x273f499392cd9104},   // the whole function
        [VB_FILL]         = {0x4add7fa,  0x15a7, 0x70dba54b626b58d5},   // the whole function
        [VB_KEYS]         = {0x4ae07fa,  0x1be,  0x292e9b2d3ed2568e},   // the whole function
        [VB_SHOWN]        = {0xa2d92a4,  0x71,   0x59e84ac0975fff95},   // the whole function
        [VB_ACTION]       = {0x10549533, 0x874,  0x087ea328dd271b23},   // the whole function
     },
     .start = {
        [VB_ACTION] = START(0x55, 0x56, 0x57, 0x48, 0x83, 0xec, 0x70, 0x48, 0x8d, 0x6c, 0x24, 0x70, 0x48, 0xc7, 0x45, 0xf8, 0xfe, 0xff, 0xff, 0xff),   // push rbp; push rsi; push rdi; sub rsp, 0x70; lea rbp, [rsp + 0x70]; mov qword ptr [rbp - 8], -2
     },
     .data = {
        [VB_400]          = {0x1414d8ec, 0x4,    0x4a7d837f9b8c2a14},   // 400.0f
        [VB_400D]         = {0x14827700, 0x8,    0xa8e00232282edca4},   // 400.0
        [VB_800]          = {0x1410f470, 0x4,    0x4c30827f9cfdbce1},   // 800.0f
     },
     .patch = {
        {0xc5f61da, FROM(0xf3, 0x0f, 0x10, 0x35, 0x96, 0x69, 0xb3, 0x07), TO(0xf3, 0x0f, 0x10, 0x35, 0x8e, 0x92, 0xb1, 0x07)},   // movss xmm6, [200.0] -> [800.0]
        {0xc5f7c1a, FROM(0xf3, 0x0f, 0x10, 0x35, 0x56, 0x4f, 0xb3, 0x07), TO(0xf3, 0x0f, 0x10, 0x35, 0x4e, 0x78, 0xb1, 0x07)},   // movss xmm6
        {0x104f5806, FROM(0xf3, 0x0f, 0x10, 0x35, 0x6a, 0x73, 0xc3, 0x03), TO(0xf3, 0x0f, 0x10, 0x35, 0x62, 0x9c, 0xc1, 0x03)},   // movss xmm6
        {0x456ffbf,  FROM(0xf3, 0x0f, 0x10, 0x15, 0xb1, 0xcb, 0xbb, 0x0f), TO(0xf3, 0x0f, 0x10, 0x15, 0x25, 0xd9, 0xbd, 0x0f)},   // movss xmm2 (the slider's max)
        {0x4add741,  FROM(0xf3, 0x0f, 0x59, 0x35, 0x2f, 0xf4, 0x64, 0x0f), TO(0xf3, 0x0f, 0x59, 0x35, 0xa3, 0x01, 0x67, 0x0f)},   // mulss xmm6
        {0x4add9fb,  FROM(0xf3, 0x0f, 0x5e, 0x05, 0x75, 0xf1, 0x64, 0x0f), TO(0xf3, 0x0f, 0x5e, 0x05, 0xe9, 0xfe, 0x66, 0x0f)},   // divss xmm0
        {0x4ae0940,  FROM(0xf3, 0x0f, 0x5d, 0x35, 0x30, 0xc2, 0x64, 0x0f), TO(0xf3, 0x0f, 0x5d, 0x35, 0xa4, 0xcf, 0x66, 0x0f)},   // minss xmm6
        {0xa2d9304, FROM(0xf2, 0x0f, 0x5d, 0x05, 0xb4, 0x64, 0xf1, 0x09), TO(0xf2, 0x0f, 0x5d, 0x05, 0xf4, 0xe3, 0x54, 0x0a)},   // minsd xmm0, [200.0] -> [400.0]
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [VB_USER_CLAMP]   = {0x10baf5290, 0x610,  0x7c49ff18535797e6},  // the whole function
        [VB_STREAM_CLAMP] = {0x10baf64a4, 0x63c,  0x770154ade9aae859},  // the whole function
        [VB_ENGINE]       = {0x10ccca3ec, 0x24c,  0x5dd61c9a54d3ea4a},  // the whole function (caller 0x10ade0ac4, call/driver.rs)
        [VB_MENU]         = {0x10416d3fc, 0x214,  0x96ffda7506373b23},  // the whole function (caller 0x103f29b00, "USER_VOLUME")
        [VB_DRAG]         = {0x103f3150c, 0x14c,  0xe3ec576b72bc2c27},  // the whole function
        [VB_FILL]         = {0x103f31658, 0x12a0, 0x49e0726f8b839590},  // the whole function
        [VB_KEYS]         = {0x103f32f28, 0x200,  0x3dc35cf9d0013fc8},  // the whole function
        [VB_SHOWN]        = {0x10926b7c0, 0x88,   0xfce3dd32dc120d6d},  // the whole function
        [VB_ACTION]       = {0x10cd04364, 0x4d4,  0xfa310cf97bb4907d},  // the whole function
     },
     .start = {
        [VB_ACTION] = START(A64(0xd10143ff), A64(0xa90257f6), A64(0xa9034ff4), A64(0xa9047bfd)),   // sub sp, sp, #0x50; stp x22, x21, [sp, #0x20]; stp x20, x19, [sp, #0x30]; stp x29, x30, [sp, #0x40]
     },
     .patch = {
        {0x10baf53ec, FROM(A64(0x52a86908)), TO(A64(0x52a88908))},   // mov w8, #0x43480000 (200.0) -> #0x44480000 (800.0)
        {0x10baf6600, FROM(A64(0x52a86908)), TO(A64(0x52a88908))},
        {0x10ccca434, FROM(A64(0x52a86909)), TO(A64(0x52a88909))},   // mov w9
        {0x10416d47c, FROM(A64(0x52a86908)), TO(A64(0x52a87908))},   // mov w8, #0x43480000 (200.0) -> #0x43c80000 (400.0): the slider's max
        {0x103f315d0, FROM(A64(0x52a86908)), TO(A64(0x52a87908))},   // -> fmul
        {0x103f31814, FROM(A64(0x52a86908)), TO(A64(0x52a87908))},   // -> fdiv
        {0x103f33074, FROM(A64(0x52a86908)), TO(A64(0x52a87908))},   // -> fminnm
        {0x10926b82c, FROM(A64(0xd2e80d28)), TO(A64(0xd2e80f28))},   // mov x8, #0x4069000000000000 (200.0) -> #0x4079000000000000 (400.0)
     }},
#endif
    {0},
};
