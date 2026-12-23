// SPDX-License-Identifier: GPL-3.0-or-later
// PreviewMessage: the eye in the chat bar while something is typed. A click hands the text to plugin.py,
// which shows it. The message box is only read (draft.h).

#include "native.addr.h"
#include "../../preload/native/draft.h"

#define PMSG_LONGEST 65536     // bytes. Discord takes 4000 characters
#define PMSG_CHANNEL 0x8       // in ChatPaneView: its channel's id, if the word before is 1

static struct draft_rows pmsg_rows = {NULL, PMSG_READ, PMSG_TYPE, PMSG_EDITOR};

static int pmsg_has_text(const char *text, size_t len) {
    for (size_t i = 0; i < len; i++)
        if (!strchr(" \t\r\n", text[i]) || !text[i]) return 1;
    return 0;
}

static int pmsg_fill(struct chat_button *b) {
    size_t len = 0;
    const char *text = cb_bar.app && cb_bar.pane ? draft_text(&pmsg_rows, cb_bar.app, cb_bar.pane, &len) : NULL;
    b->icon = "Eye";
    b->tip = "Preview Message";
    return text && pmsg_has_text(text, len);
}

// "!PreviewMessage<TAB>show <channel> <the text, with %xx for most bytes>", in one write: the proxy may read
// the file at any moment.
static int pmsg_ask(uint64_t channel, const char *text, size_t len) {
    static const char hex[] = "0123456789abcdef";
    char *line = malloc(len * 3 + 80);
    if (!line) return 0;
    size_t n = (size_t)snprintf(line, 80, "!PreviewMessage\tshow %llu ", (unsigned long long)channel);
    for (size_t i = 0; i < len; i++) {
        uint8_t c = (uint8_t)text[i];
        if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9')) line[n++] = (char)c;
        else line[n++] = '%', line[n++] = hex[c >> 4], line[n++] = hex[c & 15];
    }
    line[n++] = '\n', line[n] = 0;
    FILE *f = fopen(requests_path, "ab");
    int ok = f != NULL;
    if (f) {
#if !NATIVE_WINDOWS   // there fputs is always one write
        setvbuf(f, NULL, _IONBF, 0);
#endif
        ok = fputs(line, f) >= 0;
        fclose(f);
    }
    free(line);
    return ok;
}

static void pmsg_click(void *app, const uint8_t *handle) {
    const uint8_t *pane = draft_entity(&pmsg_rows, app, handle, NATIVE_DATA(pmsg_rows.b, PMSG_PANE_TYPE));
    size_t len = 0;
    const char *text = pane ? draft_text(&pmsg_rows, app, pane, &len) : NULL;
    uint64_t channel[2] = {0};
    if (pane) memcpy(channel, pane, sizeof channel);
    int asked = text && channel[0] == 1 && channel[PMSG_CHANNEL / 8] && len <= PMSG_LONGEST && pmsg_has_text(text, len) &&
        pmsg_ask(channel[PMSG_CHANNEL / 8], text, len);
    LOG("PreviewMessage: %s\n", asked ? "asked for a preview" : "nothing to preview");
}

static void pmsg_install(const struct native_build *b) {
    pmsg_rows.b = b;
    if (cb_add(b, "PreviewMessage", pmsg_fill, pmsg_click, PMSG_WAIT)) {
        LOG("PreviewMessage: no button in the chat bar\n");
        return;
    }
    LOG("PreviewMessage: a button in the chat bar\n");
}

NATIVE_PLUGIN(preview_message, "PreviewMessage", PMSG_BUILDS, PMSG_NFN, PMSG_NDATA, pmsg_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&preview_message)
