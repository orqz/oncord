// SPDX-License-Identifier: GPL-3.0-or-later
// Which of someone's names stands above their messages, and a second one in grey after it.

// Decided when the header is built, from the name Phoenix would show: only Phoenix knows someone's
// nickname in a server for sure, as messages it loads come without.

// plugin.py writes native-show-me-your-name.txt, each name in the order of enum smyn_part, 0x1f
// between them:
// message id<TAB>the author's names<0x1f>the names of the author it replies to

#include "../../preload/native/chat_rows.h"
#include "native.addr.h"

#define SMYN "ShowMeYourName"

// SMYN_DM: "1" in a direct message. An author without a username stays as they are: you.
enum smyn_part {
    SMYN_USERNAME,
    SMYN_DISPLAY,
    SMYN_FRIEND,
    SMYN_DM,
    SMYN_PARTS
};

struct smyn_names {
    const char *first, *second;
};

static struct cr_table *smyn_table;
THREAD_VAR(struct smyn_names, smyn_header)

static char smyn_low(char c) { return c >= 'A' && c <= 'Z' ? (char)(c + 32) : c; }
static int smyn_same(const char *a, const char *b) {
    while (*a && smyn_low(*a) == smyn_low(*b)) {
        a++;
        b++;
    }
    return smyn_low(*a) == smyn_low(*b);
}

static int smyn_is(const char *key, const char *value) {
    const char *v = native_setting(SMYN, key, NULL);
    return v && !strcmp(v, value);
}

static void smyn_split(char *text, char *part[2 * SMYN_PARTS]) {
    for (size_t i = 0; i < 2 * SMYN_PARTS; i++) {
        part[i] = text;
        text += strcspn(text, "\x1f");
        if (*text) *text++ = 0;
    }
}

static int smyn_pick(char *const *part, const char *shown, struct smyn_names *out) {
    const char *username = part[SMYN_USERNAME], *display = part[SMYN_DISPLAY], *friend = part[SMYN_FRIEND];
    if (!*username) return 0;
    const char *account = *display && native_setting_on(SMYN, "displayNames", 0) ? display : username;
    const char *nick = shown;
    if (*friend) {
        int own = strcmp(shown, display) && strcmp(shown, username);
        if (smyn_is("friendNicknames", "always")) nick = friend;
        else if (smyn_is("friendNicknames", "fallback")) nick = own ? shown : friend;
        else if (*part[SMYN_DM]) nick = friend;
    }
    int nick_first = smyn_is("mode", "nick-user");
    *out = (struct smyn_names){0};
    if (smyn_is("mode", "user")) out->first = account;
    else if (smyn_is("mode", "nick") || smyn_same(account, nick)) out->first = nick;
    else {
        out->first = nick_first ? nick : account;
        out->second = nick_first ? account : nick;
    }
    out->first = keep(out->first);
    if (out->second) out->second = keep(out->second);
    return 1;
}

static int smyn_names(uint64_t message, const char *name, size_t n, int reply, struct smyn_names *out) {
    if (!native_on(SMYN)) return 0;
    const char *line = cr_get(smyn_table, message);
    char text[1024], shown[CR_NAME_MAX + 1], *part[2 * SMYN_PARTS];
    if (!line || strlen(line) >= sizeof text || n >= sizeof shown) return 0;
    memcpy(text, line, strlen(line) + 1);
    memcpy(shown, name, n);
    shown[n] = 0;
    smyn_split(text, part);
    return smyn_pick(part + (reply ? SMYN_PARTS : 0), shown, out);
}

static const char *smyn_first(uint64_t message, const char *name, size_t n) {
    struct smyn_names names = {0};
    int ours = smyn_names(message, name, n, 0, &names);
    *smyn_header() = names;
    return ours ? names.first : NULL;
}

// The first name couldn't be put in: Phoenix's stays there, so the other one goes after it.
static void smyn_shown(int shown) {
    struct smyn_names *names = smyn_header();
    if (!shown && names->second) names->second = names->first;
}

static const char *smyn_reply(uint64_t message, const char *name, size_t n) {
    struct smyn_names names;
    if (!native_setting_on(SMYN, "inReplies", 0) || !smyn_names(message, name, n, 1, &names)) return NULL;
    if (!names.second) return names.first;
    char both[2 * CR_NAME_MAX];
    snprintf(both, sizeof both, "%s (%s)", names.first, names.second);
    return keep(both);
}

static void *smyn_label(void *line, uint64_t message) {
    (void)message;
    const char *second = smyn_header()->second;
    smyn_header()->second = NULL;
    return second ? cr_after_name(line, cr_text_node(second, 0x949ba4ff)) : line;
}

static void smyn_install(const struct native_build *b) {
    smyn_table = cr_table("native-show-me-your-name.txt");
    cr_nodes(b, SMYN_NODE_NEW, SMYN_NODE_ADD, SMYN_TEXT_SET, SMYN_TEXT_HSLA);
    cr_styles(b, SMYN_NODE_STYLE);
    int in = smyn_table && !cr_hook_icons(b, SMYN_NAME, SMYN_LINE, SMYN_LINE2, smyn_label);
    if (in) {
        cr_first_shown = smyn_shown;
        cr_first_name = smyn_first;
    }
    if (in && !cr_hook_previews(b, SMYN_REPLY)) cr_reply_name = smyn_reply;
    if (!in) fprintf(stderr, "[oncord] " SMYN ": can't draw the names here, plugin.py writes them into messages\n");
    else LOG(SMYN ": names above messages%s\n", cr_reply_name ? " and in replies" : "");
    cr_say_active("native-show-me-your-name-active", in);
}

NATIVE_PLUGIN(show_me_your_name, "ShowMeYourName", SMYN_BUILDS, SMYN_NFN, SMYN_NDATA, smyn_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&show_me_your_name)
