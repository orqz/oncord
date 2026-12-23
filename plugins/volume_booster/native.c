// SPDX-License-Identifier: GPL-3.0-or-later
// VolumeBooster: user and stream volume go up to 400 % instead of 200 %.

// Phoenix's own limits are patched at start, but the media engine, a library of its own, holds
// every volume to 200 again. It also multiplies with a source gain per person, up to 10x, so the
// part above 200 goes there. Phoenix uses the source gain too (0 to 1); vb_people remembers both
// parts.

#include "native.addr.h"

#define VB_ENGINE_MAX 200.0f              // the media engine's own limit
#define VB_TOP 794.33f                    // the amplitude of 400 % on the slider: 100 * 10^((4 - 1) * 6 / 20)
#define VB_PEOPLE 256
#define VB_ID_MAX 24                      // user ids have at most 20 digits
#define VB_SET_SOURCE_GAIN (0xe8 / 8)     // in the media engine's vtable

#define VB_TAG_ADD 11                     // the voice actions, by their place in Phoenix's enum
#define VB_TAG_VOLUME 18
#define VB_TAG_SOURCE_GAIN 19

// a voice action about one person
struct vb_action {
    uint64_t tag;                         // the top bit set
    size_t id_cap;
    const char *id;
    size_t id_len;
    float value;                          // the volume or the gain; not for VB_TAG_ADD
};

typedef void (*vb_action_fn)(void *engine, void *const *vtable, struct vb_action *a);
typedef void (*vb_gain_fn)(void *engine, const char *id, size_t id_len, float gain);
static vb_action_fn vb_action_orig;

// People whose boost or source gain isn't 1. Calls and streams have a thread each, hence the lock.
static struct vb_person {
    void *engine;                         // NULL: free
    char id[VB_ID_MAX];
    size_t id_len;
    float boost, source;
} vb_people[VB_PEOPLE];
static size_t vb_next;                    // the one to give up when all are taken
static char vb_busy;

static struct vb_person *vb_find(void *engine, const struct vb_action *a) {
    for (size_t i = 0; i < VB_PEOPLE; i++) {
        struct vb_person *p = &vb_people[i];
        if (p->engine == engine && p->id_len == a->id_len && !memcmp(p->id, a->id, a->id_len)) return p;
    }
    return NULL;
}

static struct vb_person *vb_add(void *engine, const struct vb_action *a) {
    struct vb_person *p = NULL;
    for (size_t i = 0; i < VB_PEOPLE && !p; i++)
        if (!vb_people[i].engine) p = &vb_people[i];
    if (!p) p = &vb_people[vb_next++ % VB_PEOPLE];
    p->engine = engine;
    memcpy(p->id, a->id, a->id_len);
    p->id_len = a->id_len;
    p->boost = p->source = 1;
    return p;
}

// Splits a volume into what the media engine takes and the boost on top.
static float vb_split(float *volume) {
    if (!(*volume > VB_ENGINE_MAX)) return 1;
    float boost = (*volume < VB_TOP ? *volume : VB_TOP) / VB_ENGINE_MAX;
    *volume = VB_ENGINE_MAX;
    return boost;
}

// Changes an action before the engine gets it. 1 if the source gain must be set to *gain as well.
static int vb_change(void *engine, uint64_t tag, struct vb_action *a, float *gain) {
    struct vb_person *p = vb_find(engine, a);
    if (tag == VB_TAG_ADD) {              // starts at 1 and 1; Phoenix sends both again after this
        if (p) p->engine = NULL;
        return 0;
    }
    float before = p ? p->boost : 1, boost = before;
    if (tag == VB_TAG_VOLUME) boost = vb_split(&a->value);
    if (!p && (boost != 1 || (tag == VB_TAG_SOURCE_GAIN && a->value != 1))) p = vb_add(engine, a);
    if (!p) return 0;
    if (tag == VB_TAG_SOURCE_GAIN) p->source = a->value;
    p->boost = boost;
    *gain = p->source * boost;
    if (p->source == 1 && boost == 1) p->engine = NULL;
    if (tag == VB_TAG_SOURCE_GAIN) {
        a->value = *gain;
        return 0;
    }
    return boost != 1 || before != 1;
}

static void vb_on_action(void *engine, void *const *vtable, struct vb_action *a) {
    uint64_t tag = a->tag ^ (1ull << 63);
    if ((tag == VB_TAG_ADD || tag == VB_TAG_VOLUME || tag == VB_TAG_SOURCE_GAIN) && a->id_len && a->id_len <= VB_ID_MAX) {
        float gain = 1;
        lock(&vb_busy);
        int set = vb_change(engine, tag, a, &gain);
        unlock(&vb_busy);
        if (set) ((vb_gain_fn)vtable[VB_SET_SOURCE_GAIN])(engine, a->id, a->id_len, gain);
    }
    vb_action_orig(engine, vtable, a);    // frees the action
}

static void vb_install(const struct native_build *b) {
    if (!native_on("VolumeBooster")) return;
    // the hook first: without it the sliders would go up and nothing would get louder
    vb_action_orig = (vb_action_fn)native_hook(b, VB_ACTION, (void *)vb_on_action);
    if (!vb_action_orig || native_patch_all(b)) fprintf(stderr, "[oncord] VolumeBooster: couldn't patch, off\n");
    else LOG("VolumeBooster: volumes go to 400 %%\n");
}

NATIVE_PLUGIN(volume_booster, "VolumeBooster", VB_BUILDS, VB_NFN, VB_NDATA, vb_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&volume_booster)
