// SPDX-License-Identifier: GPL-3.0-or-later
// ReviewDB: a button in the small profile (profile.h) and the window with the reviews (dialog.h).

#include "../../preload/native/dialog.h"
#include "../../preload/native/profile.h"
#include "native.addr.h"

static void rdb_install(const struct native_build *b) {
    if (dl_add(b, "ReviewDB")) fprintf(stderr, "[oncord] ReviewDB: no window, it answers in a notice\n");
}

static void rdb_install_profile(const struct native_build *b) {
    if (pf_add(b, "ReviewDB", "native-profile-reviews.txt", PF_SMALL, 4))
        fprintf(stderr, "[oncord] ReviewDB: couldn't get into the profile\n");
}

// Registered twice, as the two parts have a table each: one still works where the other doesn't fit.
NATIVE_PLUGIN(review_db, "ReviewDB", DL_BUILDS, DL_NFN, CP_NDATA, rdb_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&review_db)
NATIVE_PLUGIN(review_db_profile, "ReviewDB", PF_BUILDS, PF_NFN, PF_NDATA, rdb_install_profile);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&review_db_profile)
