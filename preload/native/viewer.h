// SPDX-License-Identifier: GPL-3.0-or-later
// Phoenix's own picture viewer, for one picture by its address. A plugin's table finds the two functions;
// everything here runs in a click handler, on the UI thread.
#pragma once

// VIEWER_OPEN: open(target, launch, has_from, from, window, app) -> bool takes both structs over. The target
// is an enum of six; the fifth is a list of pictures. `launch` is the Vec of places they grow from.
// VIEWER_MAP: map() -> Arc of an empty map, which that target also wants.
#define VIEWER_PICTURES 0x8000000000000004ull

struct viewer_text {
    size_t cap;                   // 0: Rust never frees the text
    const char *ptr;
    size_t len;
};
struct viewer_picture {
    struct viewer_text url, name;
    uint32_t has_w, w, has_h, h;
    uint8_t resize;               // Discord's servers can send it smaller: adds that to the address
};
_Static_assert(sizeof(struct viewer_picture) == 0x48, "as Phoenix reads it");
struct viewer_vec {
    size_t cap;                   // 0: Rust never frees the list
    void *ptr;
    size_t len;
};
struct viewer_target {
    uint64_t kind;
    struct viewer_vec pictures;
    void *map;
    const char *source;           // a &'static str for Discord's own notes
    size_t source_len, first;
    uint64_t none[4];             // an Option
};
_Static_assert(sizeof(struct viewer_target) == 0x60, "as Phoenix reads it");

typedef int (*viewer_open_fn)(struct viewer_target *target, struct viewer_vec *launch, uint64_t has_from,
    uint64_t from, void *window, void *app);
typedef void *(*viewer_map_fn)(void);

// url and name must stay valid for good: keep().
static void viewer_open(viewer_open_fn open, viewer_map_fn map, const char *url, const char *name, uint32_t w,
    uint32_t h, void *window, void *app) {
    static const char SOURCE[] = "user_profile_avatar";
    struct viewer_picture *picture = malloc(sizeof *picture);   // never freed, as Phoenix keeps the list
    if (!picture) return;
    *picture = (struct viewer_picture){{0, url, strlen(url)}, {0, name, strlen(name)}, 1, w, 1, h, 0};
    struct viewer_target target = {.kind = VIEWER_PICTURES, .pictures = {0, picture, 1}, .map = map(), .source = SOURCE, .source_len = sizeof SOURCE - 1};
    struct viewer_vec launch = {0, (void *)8, 0};   // none
    open(&target, &launch, 0, 0, window, app);
}
