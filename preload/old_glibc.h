// SPDX-License-Identifier: GPL-3.0-or-later
// The Makefile puts this before each file: a library built on a new Linux would otherwise ask for
// C23 versions that glibc has only since 2.38. Phoenix runs from 2.35 on.
#if defined(__linux__) && defined(__x86_64__)
#define OLD(name, was) __asm__(".symver " #name "," #was "@GLIBC_2.2.5")
#elif defined(__linux__) && defined(__aarch64__)
#define OLD(name, was) __asm__(".symver " #name "," #was "@GLIBC_2.17")
#endif
#ifdef OLD
OLD(__isoc23_strtol, strtol);
OLD(__isoc23_strtoul, strtoul);
OLD(__isoc23_strtoll, strtoll);
OLD(__isoc23_strtoull, strtoull);
OLD(__isoc23_sscanf, sscanf);
#undef OLD
#endif
