// SPDX-License-Identifier: GPL-3.0-or-later
// native-found.bin: where find.c found everything, so only this Phoenix's first start reads some
// 300 MB. Every function is still compared with its print. In it: which program, the sets (a bit
// each), each set's addresses, a hash of all that

#define KEPT_WORDS (3 + COUNT(FIND_PRINTS) + COUNT(FIND_THINGS) + COUNT(OTHER_PRINTS) + COUNT(OTHER_THINGS))
static uint64_t places[KEPT_WORDS];
static char kept_path[512];

static uint64_t kept_id(void) { return FIND_ID ^ (OTHER_ID * 3) ^ program_id() ^ (uint64_t)(code_end - code_start) << 20; }
static uint64_t kept_hash(void) { return fnv1a((const uint8_t *)places, sizeof places - 8); }
static uint64_t kept_bit(void) { return set == SETS ? 1 : 2; }
static uint64_t *kept_places(void) { return places + 2 + (set == SETS ? 0 : COUNT(FIND_PRINTS) + COUNT(FIND_THINGS)); }

static void kept_read(void) {
    path_of(kept_path, sizeof kept_path, "native-found.bin");
    FILE *f = fopen(kept_path, "rb");
    size_t n = 0;
    for (int c; f && n < sizeof places && (c = fgetc(f)) != EOF; n++) ((uint8_t *)places)[n] = (uint8_t)c;
    if (f) fclose(f);
    if (n == sizeof places && places[0] == kept_id() && places[KEPT_WORDS - 1] == kept_hash()) return;
    memset(places, 0, sizeof places);
}

static void kept_write(void) {
    char tmp[520];
    snprintf(tmp, sizeof tmp, "%s.new", kept_path);
    places[0] = kept_id();
    places[KEPT_WORDS - 1] = kept_hash();
    FILE *f = fopen(tmp, "wb");
    if (!f) return;
    int ok = fwrite(places, 1, sizeof places, f) == sizeof places;
    if (!fclose(f) && ok) rename(tmp, kept_path);
}

static int kept_set(void) {
    if (!(places[1] & kept_bit())) return 0;
    const uint64_t *at_ = kept_places();
    find_prepare();
    for (uint32_t i = 1; i < set->nprints; i++)
        if (in_code(at_[i]) && set->prints[i].size <= code_end - at_[i]) read_ahead(IMG(at_[i]), set->prints[i].size);
    for (uint32_t i = 1; i < set->nprints; i++) {
        if (at_[i] && !same_code(i, at_[i])) return 0;
        set->print_at[i] = at_[i];
    }
    for (uint32_t i = 1; i < set->nthings; i++) {
        const struct thing *t = &set->things[i];
        uint64_t a = at_[set->nprints + i];
        uint8_t now[sizeof t->bytes];
        if (!t->n) a = thing_used(t);
        else if (a && (in_code(a) != t->code || !mem_read(now, IMG(a), t->n) || memcmp(now, t->bytes, t->n))) return 0;
        set->thing_at[i] = a;
    }
    return 1;
}

static int places_known(int ms) {
    if (kept_set()) return 1;
    if (!find_all(ms)) return 0;
    uint64_t *at_ = kept_places();
    memcpy(at_, set->print_at, set->nprints * sizeof *at_);
    memcpy(at_ + set->nprints, set->thing_at, set->nthings * sizeof *at_);
    places[1] |= kept_bit();
    return 1;
}
