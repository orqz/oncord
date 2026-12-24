// SPDX-License-Identifier: GPL-3.0-or-later
// VoiceMessages: "Send Voice Message" in the menu of the chat bar's "+" ("Send Sound File" below Discord's own
// recorder), and the window it opens: record or choose a sound file, listen, send. The microphone is open from a
// click on Record to a click on Stop, or until the window closes.

// The sound stays in memory (sound.h). It's encoded while it comes in, with the Opus encoder that Phoenix has in
// it for its calls. A click on Send writes voice-message-<number>.tmp and hands its name to plugin.py, which
// reads it, deletes it and sends it. Its answer comes in native-voice-message.txt:
//     @sent<TAB>the number     or     @failed<TAB>the number and why
// For a file, a click on Choose File asks plugin.py for `pick <number>`, which opens the system's window. It says
//     @picked<TAB>the number and the file's name     @cancelled<TAB>the number
//     @file<TAB>the number and the name again: voice-file-<number>.tmp is there (native.file.h describes it)
// or @failed as above. `drop <number>` tells it that the window is closed. An Ogg Opus file goes out as it is:
// plugin.py keeps it, and Send asks for `send-file <channel> <number> <the file's number>`.
// The .tmp file for sending: "OVM1", then as u32 the frames recorded and the packets, a u16 loudness per frame, and each
// packet after a u16 with its length. One packet more than frames, for what the encoder still holds. No packets if
// plugin.py has the file.

#include "../../preload/native/dialog.h"
#include "../../preload/native/menu_entries.h"
#include "../../preload/native/sound.h"
#include "native.addr.h"

#define VM "VoiceMessages"
#define VM_LONGEST (10 * 60 * 50)   // frames: 10 minutes
#define VM_FILE_LONGEST (2 * VM_LONGEST)   // of a file. Still below 10 MB, which everyone may upload
#define VM_SHORTEST 10              // frames
#define VM_PACKET 1500              // bytes an encoded frame may take
#define VM_AUDIO 2049               // OPUS_APPLICATION_AUDIO
#define VM_BEAT_MS 60               // how often the window is drawn while something runs
#define VM_WAIT_MS 200000            // for plugin.py's answer
#define VM_UNSEEN_MS 3000           // recording stops when the window hasn't been drawn for this long
#define VM_BARS 72
#define VM_BAR 4.0f
#define VM_BAR_GAP 2.0f
#define VM_WAVE_H 48.0f
#define VM_PANE_CHANNEL 0x8         // ChatPaneView: its channel's id, if the u32 at 0 is 1
#define VM_STORE 0x20               // where the App's own data has what VM_MAY takes
#define VM_RED 0xf23f43ff
#define VM_BLUE 0x5865f2ff

// A recording. The window and each thread that uses it hold it; the last one frees it.
struct vm_clip {
    int holders;
    int stop;                       // the window wants no more
    unsigned long long file;        // the number of the file it's made from, or 0
    int recording, playing;         // a thread is at it. For a file, `recording` is reading it
    int frames;                     // how many are done
    int played;                     // the frame that is heard now
    int loudest;
    int looked;                     // the window has seen that the recording ended
    const char *why;                // why it didn't work
    int16_t *pcm;
    size_t pcm_room;                // frames
    uint8_t *packets;
    size_t bytes, room;
    int npackets;
    int kept;                       // plugin.py has the file to send, there are no packets
    char name[200];                 // the file's
    uint16_t level[VM_FILE_LONGEST];   // each frame's loudness (RMS)
};

typedef void *(*vm_create_fn)(int32_t rate, int channels, int application, int *error);
typedef int32_t (*vm_encode_fn)(void *encoder, const float *pcm, int samples, uint8_t *out, int32_t room);
typedef void (*vm_destroy_fn)(void *encoder);

static const struct native_build *vm_b;

#define VM_GET(x) __atomic_load_n(&(x), __ATOMIC_ACQUIRE)
#define VM_SET(x, v) __atomic_store_n(&(x), (v), __ATOMIC_RELEASE)

static void vm_let_go(struct vm_clip *c) {
    if (!c || __atomic_sub_fetch(&c->holders, 1, __ATOMIC_ACQ_REL)) return;
    free(c->pcm);
    free(c->packets);
    free(c);
}

// The square root, rounded down
static uint32_t vm_root(uint64_t v) {
    uint64_t r = 0;
    for (uint64_t bit = 1ull << 31; bit; bit >>= 1)
        if ((r | bit) * (r | bit) <= v) r |= bit;
    return (uint32_t)r;
}

static uint16_t vm_loudness(const int16_t *pcm) {
    uint64_t sum = 0;
    for (int i = 0; i < SN_FRAME; i++) sum += (uint64_t)((int64_t)pcm[i] * pcm[i]);
    return (uint16_t)vm_root(sum / SN_FRAME);
}

// Encodes a frame and adds its packet. 0 when it's in.
static int vm_encode(struct vm_clip *c, void *encoder, const int16_t *pcm) {
    float samples[SN_FRAME];
    if (c->room - c->bytes < VM_PACKET + 2) {
        size_t room = c->room * 2 + 64 * 1024;
        uint8_t *more = realloc(c->packets, room);
        if (!more) return -1;
        c->packets = more, c->room = room;
    }
    for (int i = 0; i < SN_FRAME; i++) samples[i] = (float)pcm[i] / 32768;
    int32_t n = ((vm_encode_fn)NATIVE_AT(vm_b, VM_ENCODE))(encoder, samples, SN_FRAME, c->packets + c->bytes + 2, VM_PACKET);
    if (n < 1) return -1;
    c->packets[c->bytes] = (uint8_t)n, c->packets[c->bytes + 1] = (uint8_t)(n >> 8);
    c->bytes += (size_t)n + 2;
    c->npackets++;
    return 0;
}

// Adds a frame from the microphone or a file. No encoder: plugin.py has its packets. 0 when it's in.
static int vm_take(struct vm_clip *c, void *encoder, const int16_t *pcm) {
    size_t at_ = (size_t)c->frames;
    if (at_ == c->pcm_room) {
        size_t room = c->pcm_room * 2 + 500;
        int16_t *more = realloc(c->pcm, room * SN_BYTES);
        if (!more) return -1;
        c->pcm = more, c->pcm_room = room;
    }
    if (encoder && vm_encode(c, encoder, pcm)) return -1;
    memcpy(c->pcm + at_ * SN_FRAME, pcm, SN_BYTES);
    c->level[at_] = vm_loudness(pcm);
    if (c->level[at_] > c->loudest) c->loudest = c->level[at_];
    VM_SET(c->frames, c->frames + 1);
    return 0;
}

static void vm_record(void *arg) {
    struct vm_clip *c = arg;
    struct sn_device *d = calloc(1, sizeof *d);
    int error = 0;
    void *encoder = ((vm_create_fn)NATIVE_AT(vm_b, VM_CREATE))(SN_RATE, 1, VM_AUDIO, &error);
    const char *why = d && encoder ? NULL : "There isn't enough memory";
    if (!why && !VM_GET(c->stop)) {
        why = sn_open(d, 0);
        if (!why) {
            int16_t pcm[SN_FRAME];
            while (!VM_GET(c->stop) && c->frames < VM_LONGEST && !why)
                if (sn_read(d, pcm)) why = "The microphone stopped";
                else if (vm_take(c, encoder, pcm)) why = "There isn't enough memory";
            sn_close(d, 0);
            memset(pcm, 0, sizeof pcm);
            if (c->frames && vm_encode(c, encoder, pcm) && !why) why = "There isn't enough memory";
        }
    }
    if (encoder) ((vm_destroy_fn)NATIVE_AT(vm_b, VM_DESTROY))(encoder);
    free(d);
    c->why = why;
    VM_SET(c->recording, 0);
    vm_let_go(c);
}

#include "native.file.h"

#define VM_TOO_LONG "That file is longer than 20 minutes, the most that fits in a voice message"

// Reads a sound file into the clip, to its end or not at all.
static void vm_read_file(void *arg) {
    struct vm_clip *c = arg;
    char name[80], path[600];
    snprintf(name, sizeof name, "voice-file-%llu.tmp", c->file);
    cr_path(path, sizeof path, name);
    struct vf_file *v = malloc(sizeof *v);
    void *encoder = NULL;
    const char *why = v ? vf_open(v, path) : "There isn't enough memory";
    if (!why && !v->head.kept) {
        int error = 0;
        encoder = ((vm_create_fn)NATIVE_AT(vm_b, VM_CREATE))(SN_RATE, 1, VM_AUDIO, &error);
        if (!encoder) why = "There isn't enough memory";
    }
    if (!why) {
        int16_t pcm[SN_FRAME];
        c->kept = v->head.kept != 0;
        while (!why && !VM_GET(c->stop) && vf_next(v, pcm))
            if (c->frames == VM_FILE_LONGEST) why = VM_TOO_LONG;
            else if (vm_take(c, encoder, pcm)) why = "There isn't enough memory";
        if (!why) why = v->why;
        memset(pcm, 0, sizeof pcm);
        if (!why && encoder && vm_encode(c, encoder, pcm)) why = "There isn't enough memory";
    }
    if (encoder) ((vm_destroy_fn)NATIVE_AT(vm_b, VM_DESTROY))(encoder);
    if (v) vf_close(v);
    free(v);
#if NATIVE_WINDOWS
    remove(path);
#endif
    c->why = why;
    VM_SET(c->recording, 0);
    vm_let_go(c);
}

static void vm_play(void *arg) {
    struct vm_clip *c = arg;
    struct sn_device *d = calloc(1, sizeof *d);
    const char *why = d ? sn_open(d, 1) : "There isn't enough memory";
    if (!why) {
        int i = 0;
        while (i < c->frames && !VM_GET(c->stop) && !sn_write(d, c->pcm + (size_t)i * SN_FRAME)) VM_SET(c->played, ++i);
        sn_close(d, !VM_GET(c->stop));
    }
    free(d);
    c->why = why;
    VM_SET(c->playing, 0);
    vm_let_go(c);
}

// The window

static struct cr_table *vm_table;
static int vm_open;
static uint64_t vm_channel;
static struct vm_clip *vm_clip;
static const char *vm_why;                  // shown in red
static unsigned long long vm_sending;       // the number of the file plugin.py has, or 0
static unsigned long long vm_picking;       // the number of the file that is being chosen, or 0
static char vm_picked[200];                 // its name, once plugin.py opens it
static long long vm_drawn;                  // when the window was last drawn
static long long vm_asked;                  // when it got it

static int vm_busy(void) { return vm_clip && (VM_GET(vm_clip->recording) || VM_GET(vm_clip->playing)); }

static void vm_beat(void);
static void vm_start_beat(void) {
    rd_after(VM_BEAT_MS, vm_beat);
    rd_redraw(DL_VIEW);
}

static void vm_beat(void) {
    if (!vm_open) return;
    // Discord is minimized or in the tray: nobody sees that it records
    if (vm_clip && !vm_clip->file && VM_GET(vm_clip->recording) && !VM_GET(vm_clip->stop) && oncord_now_ms() - vm_drawn > VM_UNSEEN_MS) {
        VM_SET(vm_clip->stop, 1);
        vm_why = "Stopped, because this window was out of sight";
    }
    if (vm_clip && !vm_clip->looked && !VM_GET(vm_clip->recording)) {
        vm_clip->looked = 1;
        int file = vm_clip->file != 0;
        LOG(VM ": %s %d frames\n", file ? "read" : "recorded", vm_clip->frames);
        if (vm_clip->why) vm_why = vm_clip->why;
        else if (vm_clip->frames < VM_SHORTEST) vm_why = file ? "That file is too short for a voice message" : "That was too short";
        else if (!vm_clip->loudest) vm_why = file ? "There is only silence in that file" : "Only silence came in. Is the right microphone chosen?";
        // half a file is never sent
        if (vm_clip->frames < VM_SHORTEST || (file && vm_clip->why)) vm_let_go(vm_clip), vm_clip = NULL;
    }
    if (vm_clip && !vm_busy() && vm_clip->why) vm_why = vm_clip->why, vm_clip->why = NULL;
    if (vm_busy() || vm_sending || vm_picking) rd_after(VM_BEAT_MS, vm_beat);
    rd_redraw(DL_VIEW);
}

static void vm_drop_clip(void) {
    if (!vm_clip) return;
    VM_SET(vm_clip->stop, 1);
    vm_let_go(vm_clip);
    vm_clip = NULL;
}

// plugin.py forgets the file that is being chosen or kept. Not while it sends it.
static void vm_drop_file(void) {
    char line[60];
    unsigned long long number = vm_picking ? vm_picking : vm_clip ? vm_clip->file
                                                                  : 0;
    if (number && !vm_sending) {
        snprintf(line, sizeof line, "drop %llu", number);
        panel_request(VM, line);
    }
    vm_picking = 0, vm_picked[0] = 0;
}

static void vm_close(void) {
    vm_drop_file();
    vm_drop_clip();
    vm_open = 0, vm_sending = 0, vm_why = NULL;
    dl_own_window(0);
}

// Gives the clip to a new thread. 0 when it runs.
static int vm_run(struct vm_clip *c, int *flag, void (*fn)(void *)) {
    VM_SET(c->stop, 0);
    VM_SET(*flag, 1);
    __atomic_add_fetch(&c->holders, 1, __ATOMIC_ACQ_REL);
    if (!sn_thread(fn, c)) return 0;
    VM_SET(*flag, 0);
    vm_let_go(c);
    vm_why = "There isn't enough memory";
    return -1;
}

static void vm_start(void) {
    vm_drop_file();
    vm_drop_clip();
    struct vm_clip *c = calloc(1, sizeof *c);
    if (!c) return;
    c->holders = 1;
    vm_clip = c;
    vm_drawn = oncord_now_ms();
    if (vm_run(c, &c->recording, vm_record)) vm_drop_clip();
    LOG(VM ": recording\n");
}

static void vm_pick(void) {
    char line[60];
    vm_picking = (unsigned long long)rd_wall_ms(), vm_picked[0] = 0;
    snprintf(line, sizeof line, "pick %llu", vm_picking);
    panel_request(VM, line);
}

// plugin.py has the file ready: it takes the place of the last recording or file.
static void vm_start_file(void) {
    vm_drop_clip();
    struct vm_clip *c = calloc(1, sizeof *c);
    if (c) {
        c->holders = 1, c->file = vm_picking;
        memcpy(c->name, vm_picked, sizeof c->name);
        vm_clip = c;
        if (vm_run(c, &c->recording, vm_read_file)) vm_drop_file(), vm_drop_clip();
    } else vm_drop_file(), vm_why = "There isn't enough memory";
    vm_picking = 0, vm_picked[0] = 0;
}

static void vm_u32(uint8_t *p, uint32_t v) {
    for (int i = 0; i < 4; i++) p[i] = (uint8_t)(v >> 8 * i);
}

static int vm_save(const struct vm_clip *c, const char *path) {
    uint8_t head[12] = "OVM1";
    vm_u32(head + 4, (uint32_t)c->frames);
    vm_u32(head + 8, (uint32_t)c->npackets);
    size_t n = (size_t)c->frames;
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    int ok = fwrite(head, 1, sizeof head, f) == sizeof head && fwrite(c->level, 2, n, f) == n &&
        fwrite(c->packets, 1, c->bytes, f) == c->bytes;
    if (fclose(f)) ok = 0;
    if (!ok) remove(path);
    return ok ? 0 : -1;
}

static void vm_send(void) {
    char name[80], path[600], line[160];
    unsigned long long number = (unsigned long long)rd_wall_ms();
    snprintf(name, sizeof name, "voice-message-%llu.tmp", number);
    cr_path(path, sizeof path, name);
    if (vm_save(vm_clip, path)) {
        vm_why = "The recording couldn't be saved for sending";
        return;
    }
    if (vm_clip->kept) snprintf(line, sizeof line, "send-file %llu %llu %llu", (unsigned long long)vm_channel, number, vm_clip->file);
    else snprintf(line, sizeof line, "send %llu %llu", (unsigned long long)vm_channel, number);
    panel_request(VM, line);
    vm_sending = number, vm_asked = oncord_now_ms();
    LOG(VM ": handed over for sending\n");
}

// "<number> why" about the file that is on its way -> why, else NULL
static const char *vm_answer(const char *said, unsigned long long number) {
    char *end;
    if (!said || !number || strtoull(said, &end, 10) != number) return NULL;
    return *end == ' ' ? end + 1 : "";
}

// What plugin.py says about the file that is being chosen
static void vm_look_for_file(void) {
    const char *why = vm_answer(cr_opt(vm_table, "failed"), vm_picking), *name = vm_answer(cr_opt(vm_table, "picked"), vm_picking);
    const char *ready = vm_answer(cr_opt(vm_table, "file"), vm_picking);
    if (ready) name = ready;   // a small file is there before "picked" was seen
    if (name && !vm_picked[0]) snprintf(vm_picked, sizeof vm_picked, "%s", *name ? name : "the file");
    if (ready) vm_start_file();
    else if (why || vm_answer(cr_opt(vm_table, "cancelled"), vm_picking)) vm_picking = 0, vm_why = why;
    else return;
    vm_start_beat();
}

static void vm_tick(void) {
    if (vm_open && !native_on(VM)) vm_close();
    if (!vm_open || (!vm_sending && !vm_picking)) return;
    cr_reload(vm_table);
    if (vm_picking) {
        vm_look_for_file();
        return;
    }
    const char *why = vm_answer(cr_opt(vm_table, "failed"), vm_sending);
    if (vm_answer(cr_opt(vm_table, "sent"), vm_sending)) vm_close();
    else if (why || oncord_now_ms() - vm_asked > VM_WAIT_MS) {
        vm_sending = 0;
        vm_why = why && *why ? why : "No answer. Look in the channel before you send it again";
        rd_redraw(DL_VIEW);
    }
}

enum {
    VM_B_RECORD,
    VM_B_STOP,
    VM_B_PLAY,
    VM_B_SEND,
    VM_B_FILE
};

static void vm_clicked(uint32_t button) {
    uint32_t i = button - DL_MSG;
    if (!vm_open || cp_not_real) return;
    if (i == DL_CLOSE || (i == DL_BESIDE && !vm_clip && !vm_picking)) {   // a recording isn't lost by a click beside it
        vm_close();
        return;
    }
    if (vm_sending || vm_picking || i > VM_B_FILE) return;
    vm_why = NULL;
    if (i == VM_B_STOP) {
        if (vm_clip) VM_SET(vm_clip->stop, 1);
    } else if (!vm_busy()) {   // a click on a button that is gone by now does nothing
        if (i == VM_B_RECORD) vm_start();
        else if (i == VM_B_FILE) vm_pick();
        else if (vm_clip && i == VM_B_PLAY) VM_SET(vm_clip->played, 0), vm_run(vm_clip, &vm_clip->playing, vm_play);
        else if (vm_clip && i == VM_B_SEND) vm_send();
    }
    vm_start_beat();
}

// Escape closes it. Other keys don't reach what's behind.
static int vm_event(void *window, uint8_t *event, void *app) {
    (void)window;
    (void)app;
    if (!vm_open || *(uint32_t *)event != CP_TAG_KEY_DOWN) return 0;
    const char *key = *(const char **)(event + CP_KEY_PTR);
    if (*(size_t *)(event + CP_KEY_LEN) == 6 && !memcmp(key, "escape", 6)) vm_close();
    return CP_SWALLOW;
}

// Drawing

static void vm_time(char out[16], int frames) {
    snprintf(out, 16, "%d:%02d", frames / 3000, frames / 50 % 60);
}

// How tall bar i is, 0 to 1. While it records the newest four frames are the last bar; later the whole clip is
// spread over them, next to its loudest part.
static float vm_bar(const struct vm_clip *c, int frames, int recording, int i) {
    int from, to, most = 0;
    if (recording) {
        from = (frames / 4 - VM_BARS + i) * 4, to = from + 4;
        if (from < 0) return 0;
    } else {
        from = (int)((long long)frames * i / VM_BARS), to = (int)((long long)frames * (i + 1) / VM_BARS);
        if (to == from) to++;
    }
    for (int k = from; k < to && k < frames; k++)
        if (c->level[k] > most) most = c->level[k];
    float v = (float)most / (float)(recording ? 8000 : c->loudest ? c->loudest
                                                                  : 1);
    return v > 1 ? 1 : v;
}

static void *vm_wave(uint32_t faint) {
    const struct vm_clip *c = vm_clip;
    int frames = c ? VM_GET(c->frames) : 0, recording = c && !c->file && VM_GET(c->recording), playing = c && VM_GET(c->playing);
    int heard = playing ? (int)((long long)VM_GET(c->played) * VM_BARS / (frames ? frames : 1)) : VM_BARS;
    void *row = DO(ITEMS_CENTER, GAP(ROW(NEW()), ZOOMED(VM_BAR_GAP)));
    for (int i = 0; i < VM_BARS; i++) {
        float tall = c ? vm_bar(c, frames, recording, i) : 0;
        uint32_t colour = !c || (recording && tall <= 0) || i >= heard ? (faint & ~0xffu) | 0x50 : recording ? VM_RED
                                                                                                             : VM_BLUE;
        void *bar = F(ROUNDED, U(BG, F(SIZE, NEW(), ZOOMED(VM_BAR)), colour), ZOOMED(VM_BAR / 2));
        cr_put(cr_node_style(&bar), DL_S_SIZE + 8, 0, ZOOMED(VM_BAR + (VM_WAVE_H - VM_BAR) * tall));
        row = ADD_FIXED(row, DO(FLEX_NONE, bar));
    }
    cr_put(cr_node_style(&row), DL_S_SIZE + 8, 0, ZOOMED(VM_WAVE_H));
    return row;
}

static void *vm_box(void *style) {
    uint32_t strong = *(uint32_t *)((uint8_t *)style + STYLE_TITLE), faint = (strong & ~0xffu) | 0xb0;
    const struct vm_clip *c = vm_clip;
    int busy = c && VM_GET(c->recording), reading = busy && c->file, recording = busy && !reading;
    int playing = c && VM_GET(c->playing), frames = c ? VM_GET(c->frames) : 0;
    char opening[220];
    snprintf(opening, sizeof opening, "Opening %s", reading ? c->name : vm_picked);
    const char *says = vm_sending ? "Sending..."
        : reading || vm_picked[0] ? opening
        : vm_picking              ? "Choose a sound file in the window that opens"
        : recording               ? (frames ? "Recording" : "Opening the microphone...")
        : c && c->file            ? c->name
        : playing                 ? "Playing"
        : c                       ? "Not sent yet"
                                  : "Records with your system's microphone, or sends a sound file";
    void *head = DO(ITEMS_CENTER, GAP(ROW(NEW()), ZOOMED(12)));
    head = ADD(head, F(MIN_W, DO(OVERFLOW_HIDDEN, DO(FLEX_1, dl_text("Voice Message", 60, 5, strong))), 0));
    head = ADD_FIXED(head, DO(FLEX_NONE, dl_button(DL_CLOSE, "oncord-voice-x", "", BARE, icon_named("XSmall", 0xffff), style)));

    char now[16], all[16], time[40];
    vm_time(now, playing ? VM_GET(c->played) : frames);
    vm_time(all, recording ? VM_LONGEST : frames);
    snprintf(time, sizeof time, recording || playing ? "%s / %s" : "%s", now, all);
    void *line = DO(ITEMS_CENTER, GAP(ROW(NEW()), ZOOMED(8)));
    if (recording && frames)
        line = ADD_FIXED(line, DO(FLEX_NONE, F(ROUNDED, U(BG, F(SIZE, NEW(), ZOOMED(10)), VM_RED), ZOOMED(5))));
    line = ADD(line, F(MIN_W, DO(OVERFLOW_HIDDEN, DO(FLEX_1, dl_text(vm_why ? vm_why : says, 160, 15, vm_why ? VM_RED : faint))), 0));
    if (c) line = ADD_FIXED(line, DO(FLEX_NONE, dl_text(time, 40, 15, strong)));

    void *row = GAP(DO(FLEX_WRAP, ROW(NEW())), ZOOMED(8));
#define VM_PUT(item, id, label, look) row = ADD_FIXED(row, DO(FLEX_NONE, dl_button(item, id, label, look, 0xffff, style)))
    if (vm_sending) VM_PUT(DL_CLOSE, "oncord-voice-close", "Close", GREY);
    else if (vm_picking || reading) VM_PUT(DL_CLOSE, "oncord-voice-cancel", "Cancel", GREY);
    else {
        if (recording || playing) VM_PUT(VM_B_STOP, "oncord-voice-stop", "Stop", recording ? RED : BLUE);
        else {
            if (c) VM_PUT(VM_B_PLAY, "oncord-voice-play", "Listen", GREY);
            VM_PUT(VM_B_RECORD, "oncord-voice-record", c && !c->file ? "Record Again" : "Record", c ? GREY : BLUE);
            VM_PUT(VM_B_FILE, "oncord-voice-file", "Choose File", GREY);
        }
        VM_PUT(DL_CLOSE, "oncord-voice-cancel", "Cancel", GREY);
        // not where Stop was, so that a double click there sends nothing
        if (c && !recording && !playing) VM_PUT(VM_B_SEND, "oncord-voice-send", "Send", BLUE);
    }
#undef VM_PUT

    void *box = ADD(ADD(ADD(ADD(GAP(COL(NEW()), ZOOMED(20)), head), vm_wave(strong)), line), row);
    box = F(PAD, F(ROUNDED, U(BG, box, dl_surface(style)), ZOOMED(12)), ZOOMED(24));
    cr_put(cr_node_style(&box), DL_S_SIZE, 0, ZOOMED(DL_WIDTH));
    return box;
}

static void vm_list(struct ov_vec *v, void *window, void **cx) {
    (void)window;
    if (!cx || !vm_open || !dl_can_draw()) return;
    vm_drawn = oncord_now_ms();
    void *style = theme_style(cx[0]);
    if (dl_show(v, vm_box(style), style, vm_clicked)) vm_close();   // never recording without a window
}

// The entry in the menu of the "+"

static struct me_item_fns vm_fns;
static struct {
    const uint8_t *pane;      // the chat pane whose menu is being made, else NULL
    void **cx;
} vm_plus;

typedef void *(*vm_plus_fn)(void *out, const uint8_t *pane, void **cx);
typedef void *(*vm_rows_fn)(struct me_vec *rows);
static vm_plus_fn vm_orig_plus;
static vm_rows_fn vm_orig_rows;

static void vm_entry_clicked(struct me_click *d, void *menu, void *window, void **cx) {
    (void)menu;
    (void)window;
    (void)cx;
    if (!native_on(VM) || vm_open) return;
    vm_channel = d->a;
    vm_why = NULL, vm_sending = 0, vm_picking = 0, vm_picked[0] = 0;
    vm_open = 1;
    LOG(VM ": its window opened\n");
    if (d->b) vm_pick(), vm_start_beat();   // "Send Sound File"
    dl_own_window(1);
}

static const struct {
    void *drop;
    size_t size, align;
    void *call_once, *call_mut, *call;
} VM_VTABLE = {NULL, sizeof(struct me_click), _Alignof(struct me_click), (void *)vm_entry_clicked, (void *)vm_entry_clicked,
    (void *)vm_entry_clicked};

// May you send voice messages there? Phoenix asks itself the same for its own recorder: a DM, or the permission.
static int vm_may(uint64_t channel, void **cx) {
    uint8_t *data = ((uint8_t *(*)(void **))NATIVE_AT(vm_b, VM_APP))(cx);
    return data && (((uintptr_t (*)(void *, uint64_t))NATIVE_AT(vm_b, VM_MAY))(data + VM_STORE, channel) & 0xff);
}

static void *vm_rows(struct me_vec *rows) {
    const uint8_t *pane = vm_plus.pane;
    vm_plus.pane = NULL;
    uint64_t channel = 0;
    if (pane && *(const uint32_t *)pane == 1) memcpy(&channel, pane + VM_PANE_CHANNEL, sizeof channel);
    if (channel && rows->len && native_on(VM) && dl_can_draw() && vm_may(channel, vm_plus.cx)) {
        // where Discord has switched its own recorder on, ours is below it and only for files
        static struct me_entry both[2] = {
            {.plugin = VM, .action = "open", .label = "Send Voice Message", .id = "oncord-voice-message", .icon_name = "Microphone", .icon = 0xffff},
            {.plugin = VM, .action = "open", .label = "Send Sound File", .id = "oncord-sound-file", .icon_name = "Music", .icon = 0xffff},
        };
        size_t below = me_has(rows, "record-voice-message"), before = rows->len;
        struct me_entry *e = &both[below != 0];
        buf item;
        if (e->icon == 0xffff && icon_list() && icon_list()[0]) e->icon = icon_named(e->icon_name, 0xffff);
        if (me_menu_item(item, &vm_fns, e, VM, channel, below != 0)) {
            ((const void **)(item + ME_CLICK_AT))[1] = &VM_VTABLE;
            me_push(rows, item, ME_ITEM, vm_fns.grow);
            if (below) me_move(rows, before, below, ME_ITEM);
        }
    }
    return vm_orig_rows(rows);
}

static void *vm_plus_hook(void *out, const uint8_t *pane, void **cx) {
    vm_plus.pane = pane, vm_plus.cx = cx;
    void *r = CALL_OUT(vm_orig_plus, out, pane, cx);
    vm_plus.pane = NULL;
    return r;
}

#if NATIVE_MAC
// arm64: the menu gets `out` in x8; the thunk makes it the first argument
__asm__(
    ".text\n"
    ".p2align 2\n"
    ".private_extern _oncord_vm_plus_thunk\n"
    "_oncord_vm_plus_thunk:\n"
    "    mov x2, x1\n"
    "    mov x1, x0\n"
    "    mov x0, x8\n"
    "    b _oncord_vm_plus\n");
void oncord_vm_plus_thunk(void);
__attribute__((used, visibility("hidden"))) void *oncord_vm_plus(void *out, const uint8_t *pane, void **cx) {
    return vm_plus_hook(out, pane, cx);
}
#define VM_PLUS_DETOUR ((void *)oncord_vm_plus_thunk)
#else
#define VM_PLUS_DETOUR ((void *)vm_plus_hook)
#endif

static void vm_install(const struct native_build *b) {
    vm_b = b;
    vm_table = cr_table("native-voice-message.txt");
    vm_fns.props = (void *)NATIVE_AT(b, VM_PROPS);
    vm_fns.with_id = (void *)NATIVE_AT(b, VM_WITH_ID);
    vm_fns.with_icon = (void *)NATIVE_AT(b, VM_WITH_ICON);
    vm_fns.grow = (void *)NATIVE_AT(b, VM_GROW);
    if (dl_add(b, VM) || ov_on_list(b, DL_OVERLAYS, vm_list) || cp_install(b, vm_event)) {
        fprintf(stderr, "[oncord] " VM ": no window, off\n");
        return;
    }
    rd_on_tick(vm_tick);
    vm_orig_plus = (vm_plus_fn)native_hook(b, VM_PLUS, VM_PLUS_DETOUR);
    vm_orig_rows = vm_orig_plus ? (vm_rows_fn)native_hook(b, VM_ROWS, (void *)vm_rows) : NULL;
    if (!vm_orig_rows) fprintf(stderr, "[oncord] " VM ": couldn't hook the menu of the chat bar's +, off\n");
    else LOG(VM ": an entry in the menu of the chat bar's +\n");
}

NATIVE_PLUGIN(voice_messages, "VoiceMessages", VM_BUILDS, VM_NFN, CP_NDATA, vm_install);
#undef NATIVE_PLUGINS
#define NATIVE_PLUGINS (&voice_messages)
