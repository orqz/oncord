// SPDX-License-Identifier: GPL-3.0-or-later
// profile.h: where Phoenix builds a person's profile. One table for every plugin that uses it.
#ifndef ONCORD_PROFILE_ADDR_H
#define ONCORD_PROFILE_ADDR_H

// To find it: PF_POPOUT loads "panel-member-since" and "profile_upsell.profile_popout". PF_LAST is
// its last call before the column becomes an element, and loads "ROLES". PF_TO_ANY is what it calls
// right after making the "panel-member-since" id. PF_FULL_VIEW loads "fp-card-column", PF_COLUMN loads
// "fp-host-buttons". PF_CALL is node_host.h's: among the functions that call the panic with "a view
// tree held a message of the wrong type" and the type name "()", the one that is in its vtable as call
// and call_mut (two slots next to each other); its call_once is in the slot before.

// In the view (self), read by PF_POPOUT's first lines
#define PF_SELF_GUILD 0x778    // Option<server id>: u64 tag 1, then the id
#define PF_MODEL_USER 0x788     // in PF_FULL_VIEW's model, read by its first lines
#define PF_COLUMN_SECTIONS 0x88 // in what PF_COLUMN returns: the Vec with the note, written at its end
#if NATIVE_WINDOWS
#define PF_SELF_USER 0x2660    // the person's id
#define PF_SELF_KIND 0x2c71    // u8: 0 the popout
#else
#define PF_SELF_USER 0x2630
#define PF_SELF_KIND 0x2c41
#endif

static const struct native_build PF_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.101989",
     .fn = {
        [PF_POPOUT] = {0xbc69464, 0x40, 0x2c8b7c28f37fef67},
        [PF_LAST]   = {0xbb58a05, 0x40, 0x3cd6cfb56c7d5f85},
        [PF_FULL_VIEW] = {0x12191b94, 0x40, 0x2cfe80e46bfa7705},
        [PF_COLUMN] = {0x1209d751, 0x40, 0xe9615359969813e8},
        [PF_TO_ANY] = {0x12023c99, 0x40, 0xe6bc66c9fd753144},
        [PF_CALL] = {0x14c4c8c0, 0x40, 0x88e658a6c35528f5},
        [PF_NOTIFY] = {0x166a2580, 0x40, 0xcdcc3d5dd8ee6ac9},
        [PF_STYLE]  = {0xb1079c2, 0x7a, 0x0cbba21df3cd5971},
        [PF_WAIT]   = {0x189ef94a, 0x40, 0x7f5fe6232d446847},
     },
     .start = {
        [PF_POPOUT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PF_LAST]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x60, 0x09, 0x00, 0x00),   // push rbp; push r15; push r14; push r12; push rbx; sub rsp, 0x960
        [PF_FULL_VIEW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x00, 0x10, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x1000
        [PF_COLUMN] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x81, 0xec, 0x58, 0x01, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x158
        [PF_CALL] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48, 0x83, 0xec, 0x18),   // push rbp; push r15; push r14; push r13; push r12; push rbx; sub rsp, 0x18
        [PF_WAIT]   = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x53, 0x48, 0x83, 0xec, 0x18, 0x48, 0x89, 0xf3, 0x49, 0x89, 0xfe),   // push rbp; push r15; push r14; push rbx; sub rsp, 0x18; mov rbx, rsi; mov r14, rdi
     }},
#elif NATIVE_WINDOWS
    {"2.0.101989",
     .fn = {
        [PF_POPOUT] = {0x116bc43, 0x40, 0x5def79d40be8c860},
        [PF_LAST] = {0x106b9fb, 0x40, 0x6363409789dde618},
        [PF_FULL_VIEW] = {0x8fb2cd5, 0x40, 0x719fe0bbe0ccfc14},
        [PF_COLUMN] = {0x8eee07f, 0x40, 0x73cddda027493ea7},
        [PF_TO_ANY] = {0x8e7f05f, 0x40, 0xa11df8e4f255b8a2},
        [PF_CALL] = {0xad63940, 0x40, 0x3bbaa3af0f8e000c},
        [PF_NOTIFY] = {0xb929330, 0x40, 0x8e002300204e6eb8},
        [PF_STYLE] = {0x7947d3f, 0x7d, 0x3ae37d0a47d64b44},
     },
     .start = {
        [PF_POPOUT] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x38, 0x29, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x2938
        [PF_LAST] = START(0x55, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa0, 0x09, 0x00, 0x00, 0x48, 0x8d, 0xac, 0x24, 0x80, 0x00, 0x00, 0x00),   // push rbp; push r14; push rsi; push rdi; push rbx; sub rsp, 0x9a0; lea rbp, [rsp + 0x80]
        [PF_FULL_VIEW] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0xa8, 0x32, 0x00, 0x00),   // push rbp; push r15; push r14; push r13; push r12; push rsi; push rdi; push rbx; mov eax, 0x32a8
        [PF_COLUMN] = START(0x55, 0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0xa8, 0x01, 0x00, 0x00),   // push rbp; push r15; push r14; push rsi; push rdi; push rbx; sub rsp, 0x1a8
        [PF_CALL] = START(0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x58, 0x4c, 0x89, 0xce),   // push r15; push r14; push r12; push rsi; push rdi; push rbx; sub rsp, 0x58; mov rsi, r9
     }},
#elif NATIVE_MAC
    {"2.0.101989",
     .fn = {
        [PF_POPOUT] = {0x100cc59e8, 0x40, 0xa007a446c612ec93},
        [PF_LAST] = {0x100c11a68, 0x40, 0x395487db769c7dd6},
        [PF_FULL_VIEW] = {0x10757f90c, 0x40, 0x1301a19fd15e38ab},
        [PF_COLUMN] = {0x107502324, 0x40, 0xc7a73a63e6f4f662},
        [PF_TO_ANY] = {0x1074b6938, 0x40, 0x0323d63bf69797d2},
        [PF_CALL] = {0x109bb94ec, 0x40, 0x4efa6e82a51ba79f},
        [PF_NOTIFY] = {0x10a9e8e0c, 0x40, 0x52321b65838ca427},
        [PF_STYLE] = {0x105e987a0, 0x9c, 0x8de5ce92f50e181c},
     },
     .start = {
        [PF_POPOUT] = START(A64(0x6db923e9), A64(0xa9016ffc), A64(0xa90267fa), A64(0xa9035ff8)),   // stp d9, d8, [sp, #-0x70]!; stp x28, x27, [sp, #0x10]; stp x26, x25, [sp, #0x20]; stp x24, x23, [sp, #0x30]
        [PF_LAST] = START(A64(0xa9bc6ffc), A64(0xa90157f6), A64(0xa9024ff4), A64(0xa9037bfd)),   // stp x28, x27, [sp, #-0x40]!; stp x22, x21, [sp, #0x10]; stp x20, x19, [sp, #0x20]; stp x29, x30, [sp, #0x30]
        [PF_FULL_VIEW] = START(A64(0x6db733ed), A64(0x6d012beb), A64(0x6d0223e9), A64(0xa9036ffc)),   // stp d13, d12, [sp, #-0x90]!; stp d11, d10, [sp, #0x10]; stp d9, d8, [sp, #0x20]; stp x28, x27, [sp, #0x30]
        [PF_COLUMN] = START(A64(0xd10703ff), A64(0xa9166ffc), A64(0xa91767fa), A64(0xa9185ff8)),   // sub sp, sp, #0x1c0; stp x28, x27, [sp, #0x160]; stp x26, x25, [sp, #0x170]; stp x24, x23, [sp, #0x180]
        [PF_CALL] = START(A64(0xd10203ff), A64(0xa9045ff8), A64(0xa90557f6), A64(0xa9064ff4)),   // sub sp, sp, #0x80; stp x24, x23, [sp, #0x40]; stp x22, x21, [sp, #0x50]; stp x20, x19, [sp, #0x60]
     }},
#endif
    {0},
};
#endif
