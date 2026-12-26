// SPDX-License-Identifier: GPL-3.0-or-later
// NoOnboardingDelay: how long a server's welcome stays before its questions.

// NOD_POLL is the async block that waits and then opens the first step. Found by watching the step (+0xc0 of the
// onboarding view, 0 = welcome) change. It gives the timer 3 seconds; the patch makes that 0, which gpui answers at once.

enum { NOD_POLL, NOD_NFN };
enum { NOD_NDATA };

static const struct native_build NOD_BUILDS[] = {
#if NATIVE_LINUX
    {"2.0.102170",
     .fn = {
        [NOD_POLL] = {0x1109e705, 0x1a, 0x0d9b0b72e4d9a891},
     },
     .patch = {
        // mov edx, 3; xor ecx, ecx; mov [rsp + 8], r13
        {0x1109e811, FROM(0xba, 0x03, 0x00, 0x00, 0x00, 0x31, 0xc9, 0x4c, 0x89, 0x6c, 0x24, 0x08),
         TO(0xba, 0x00, 0x00, 0x00, 0x00, 0x31, 0xc9, 0x4c, 0x89, 0x6c, 0x24, 0x08)},
     }},
    {"2.0.102204",
     .fn = {
        [NOD_POLL] = {0x110a4a45, 0x4bf, 0x53eafd1048e156a8},
     },
     .patch = {
        // mov edx, 3; xor ecx, ecx; mov [rsp + 8], r13
        {0x110a4b51, FROM(0xba, 0x03, 0x00, 0x00, 0x00, 0x31, 0xc9, 0x4c, 0x89, 0x6c, 0x24, 0x08),
         TO(0xba, 0x00, 0x00, 0x00, 0x00, 0x31, 0xc9, 0x4c, 0x89, 0x6c, 0x24, 0x08)},
     }},
#elif NATIVE_WINDOWS
    {"2.0.102170",
     .fn = {
        [NOD_POLL] = {0x7c8b050, 0x542, 0xd72b79dadf1ac236},
     },
     .patch = {
        // mov r8d, 3
        {0x7c8b192, FROM(0x41, 0xb8, 0x03, 0x00, 0x00, 0x00), TO(0x41, 0xb8, 0x00, 0x00, 0x00, 0x00)},
     }},
#elif NATIVE_MAC
    {"2.0.102170",
     .fn = {
        [NOD_POLL] = {0x10642b6d8, 0x410, 0x79ce7633c8a90a46},
     },
     .patch = {
        // mov w1, #3
        {0x10642b7a8, FROM(A64(0x52800061)), TO(A64(0x52800001))},
     }},
#endif
    {0},
};
