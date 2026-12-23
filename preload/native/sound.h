// SPDX-License-Identifier: GPL-3.0-or-later
// Recording and playing sound with what each system comes with. For VoiceMessages.

// Everything here is one frame of 20 ms at a time: SN_FRAME samples, 48 kHz, one channel, 16 bits. It waits, so
// call it from a thread of your own (sn_thread).
//   Linux    libpulse-simple, which PulseAudio and PipeWire's stand-in for it both serve
//   Windows  winmm's waveIn and waveOut
//   macOS    AudioToolbox's audio queues. Recording makes macOS ask for the microphone, in Discord's name
// Always the device that is chosen in the system's own settings. The libraries are opened on first use.
#ifndef ONCORD_SOUND_H
#define ONCORD_SOUND_H

#define SN_RATE 48000
#define SN_FRAME 960
#define SN_BYTES (SN_FRAME * 2)
#define SN_BUFFERS 16       // Windows and macOS: frames on their way. 320 ms

#if NATIVE_LINUX

#include <dlfcn.h>
#include <pthread.h>

struct sn_format {          // pa_sample_spec
    int format;
    uint32_t rate;
    uint8_t channels;
};
struct sn_sizes {           // pa_buffer_attr: bytes, ~0 for the server's choice
    uint32_t most, target, before, least, piece;
};
struct sn_device {
    void *stream;
};
static struct {
    void *(*open)(const char *server, const char *app, int direction, const char *device, const char *what,
        const struct sn_format *format, const void *map, const struct sn_sizes *sizes, int *error);
    void (*close)(void *stream);
    int (*read)(void *stream, void *data, size_t n, int *error);
    int (*write)(void *stream, const void *data, size_t n, int *error);
    int (*drain)(void *stream, int *error);
    int (*flush)(void *stream, int *error);
} sn_pulse;

static int sn_load(void) {
    static const char *const names[] = {"pa_simple_new", "pa_simple_free", "pa_simple_read", "pa_simple_write",
        "pa_simple_drain", "pa_simple_flush"};
    void *lib = dlopen("libpulse-simple.so.0", RTLD_NOW | RTLD_LOCAL);
    void *found[6];
    for (int i = 0; i < 6; i++)
        if (!lib || !(found[i] = dlsym(lib, names[i]))) return -1;
    memcpy(&sn_pulse, found, sizeof sn_pulse);
    return 0;
}

// Opens the microphone, or with `play` the speakers. NULL, or why not.
static const char *sn_open(struct sn_device *d, int play) {
    struct sn_format format = {3 /* s16le */, SN_RATE, 1};
    struct sn_sizes sizes = {~0u, SN_BYTES * 6, ~0u, ~0u, SN_BYTES};
    int error = 0;
    if (sn_load()) return "The library libpulse-simple is missing. Your system's package with PulseAudio's libraries has it";
    d->stream = sn_pulse.open(NULL, "Discord", play ? 1 : 2, NULL, "Voice message", &format, NULL, &sizes, &error);
    if (d->stream) return NULL;
    LOG("sound: PulseAudio said %d\n", error);
    return play ? "No speakers were found" : "No microphone was found";
}

static int sn_read(struct sn_device *d, int16_t *pcm) {
    int error;
    return sn_pulse.read(d->stream, pcm, SN_BYTES, &error) < 0 ? -1 : 0;
}

static int sn_write(struct sn_device *d, const int16_t *pcm) {
    int error;
    return sn_pulse.write(d->stream, pcm, SN_BYTES, &error) < 0 ? -1 : 0;
}

// `finish`: play what is on its way first.
static void sn_close(struct sn_device *d, int finish) {
    int error;
    if (finish) sn_pulse.drain(d->stream, &error);
    else sn_pulse.flush(d->stream, &error);
    sn_pulse.close(d->stream);
}

#elif NATIVE_WINDOWS

#define SN_API __attribute__((ms_abi))
extern void *SN_API LoadLibraryA(const char *);
extern void *SN_API GetProcAddress(void *, const char *);
extern void *SN_API CreateThread(void *, size_t, uint32_t(SN_API *)(void *), void *, uint32_t, uint32_t *);
extern int SN_API CloseHandle(void *);
extern void SN_API Sleep(uint32_t);

struct sn_format {              // WAVEFORMATEX
    uint16_t tag, channels;
    uint32_t rate, bytes_a_second;
    uint16_t block, bits, extra;
} __attribute__((packed));
struct sn_header {              // WAVEHDR
    char *data;
    uint32_t size, recorded;
    uintptr_t user;
    uint32_t flags, loops;
    void *next;
    uintptr_t reserved;
};
#define SN_DONE 1               // WHDR_DONE
struct sn_device {
    void *wave;
    int play, at;
    struct sn_header head[SN_BUFFERS];
    int16_t pcm[SN_BUFFERS][SN_FRAME];
};
typedef uint32_t(SN_API *sn_open_fn)(void **, uint32_t, const struct sn_format *, uintptr_t, uintptr_t, uint32_t);
typedef uint32_t(SN_API *sn_one_fn)(void *);
typedef uint32_t(SN_API *sn_head_fn)(void *, struct sn_header *, uint32_t);
// For recording [0] and playing [1]
static struct {
    sn_open_fn open;
    sn_head_fn prepare, add, forget;
    sn_one_fn reset, close;
} sn_wave[2];
static sn_one_fn sn_wave_start;

static int sn_load(void) {
    static const char *const names[2][6] = {
        {"waveInOpen", "waveInPrepareHeader", "waveInAddBuffer", "waveInUnprepareHeader", "waveInReset", "waveInClose"},
        {"waveOutOpen", "waveOutPrepareHeader", "waveOutWrite", "waveOutUnprepareHeader", "waveOutReset", "waveOutClose"}};
    void *lib = LoadLibraryA("winmm.dll"), *found[2][6];
    for (int i = 0; i < 12; i++)
        if (!lib || !(found[i / 6][i % 6] = GetProcAddress(lib, names[i / 6][i % 6]))) return -1;
    void *start = GetProcAddress(lib, "waveInStart");
    if (!start) return -1;
    memcpy(sn_wave, found, sizeof sn_wave);
    memcpy(&sn_wave_start, &start, sizeof start);
    return 0;
}

static void sn_close(struct sn_device *d, int finish) {
    for (int i = 0; finish && i < SN_BUFFERS; i++)
        for (int k = 0; k < 100 && !(__atomic_load_n(&d->head[i].flags, __ATOMIC_ACQUIRE) & SN_DONE); k++) Sleep(5);
    sn_wave[d->play].reset(d->wave);
    for (int i = 0; i < SN_BUFFERS; i++) sn_wave[d->play].forget(d->wave, &d->head[i], sizeof d->head[i]);
    sn_wave[d->play].close(d->wave);
}

static const char *sn_open(struct sn_device *d, int play) {
    struct sn_format format = {1 /* PCM */, 1, SN_RATE, SN_RATE * 2, 2, 16, 0};
    const char *none = play ? "No speakers were found" : "No microphone was found, or Windows' privacy settings keep apps from it";
    memset(d, 0, sizeof *d);
    d->play = play;
    if (sn_load()) return "Windows' sound library didn't load";
    uint32_t error = sn_wave[play].open(&d->wave, ~0u /* the default one */, &format, 0, 0, 0);
    if (error) {
        LOG("sound: winmm said %u\n", error);
        return none;
    }
    for (int i = 0; i < SN_BUFFERS; i++) {
        d->head[i] = (struct sn_header){.data = (char *)d->pcm[i], .size = SN_BYTES};
        error |= sn_wave[play].prepare(d->wave, &d->head[i], sizeof d->head[i]);
        if (play) d->head[i].flags |= SN_DONE;
        else error |= sn_wave[play].add(d->wave, &d->head[i], sizeof d->head[i]);
    }
    if (!play) error |= sn_wave_start(d->wave);
    if (!error) return NULL;
    sn_close(d, 0);
    return none;
}

// Waits for the next buffer, 2 seconds at most.
static struct sn_header *sn_next(struct sn_device *d) {
    struct sn_header *h = &d->head[d->at];
    for (int k = 0; !(__atomic_load_n(&h->flags, __ATOMIC_ACQUIRE) & SN_DONE); k++) {
        if (k == 400) return NULL;
        Sleep(5);
    }
    d->at = (d->at + 1) % SN_BUFFERS;
    return h;
}

static int sn_read(struct sn_device *d, int16_t *pcm) {
    struct sn_header *h = sn_next(d);
    if (!h) return -1;
    memcpy(pcm, h->data, SN_BYTES);
    return sn_wave[0].add(d->wave, h, sizeof *h) ? -1 : 0;
}

static int sn_write(struct sn_device *d, const int16_t *pcm) {
    struct sn_header *h = sn_next(d);
    if (!h) return -1;
    memcpy(h->data, pcm, SN_BYTES);
    h->flags &= ~(uint32_t)SN_DONE;
    return sn_wave[1].add(d->wave, h, sizeof *h) ? -1 : 0;
}

#elif NATIVE_MAC

#include <dlfcn.h>
#include <pthread.h>
#include <unistd.h>

struct sn_format {              // AudioStreamBasicDescription
    double rate;
    uint32_t id, flags, packet_bytes, packet_frames, frame_bytes, channels, bits, reserved;
};
struct sn_buffer {              // AudioQueueBuffer
    const uint32_t capacity;
    void *const data;
    uint32_t size;
    void *user;
    const uint32_t packets_capacity;
    void *const packets;
    uint32_t npackets;
};
struct sn_device {
    void *queue;
    int play;
    struct sn_buffer *buffer[SN_BUFFERS];
    int16_t pcm[SN_BUFFERS][SN_FRAME];   // recorded frames, until sn_read takes them
    unsigned in, out;                    // recording: frames put there and taken. Playing: `in` buffers handed over, `out` played
    size_t part;                         // bytes in the frame that isn't full yet
};
typedef int32_t (*sn_queue_fn)(void *queue);
static struct {
    int32_t (*record)(const struct sn_format *, void (*)(void *, void *, struct sn_buffer *, const void *, uint32_t, const void *),
        void *, void *, void *, uint32_t, void **);
    int32_t (*play)(const struct sn_format *, void (*)(void *, void *, struct sn_buffer *), void *, void *, void *, uint32_t, void **);
    int32_t (*buffer)(void *queue, uint32_t size, struct sn_buffer **);
    int32_t (*add)(void *queue, struct sn_buffer *, uint32_t, const void *);
    int32_t (*start)(void *queue, const void *when);
    int32_t (*close)(void *queue, uint8_t now);
} sn_queue;

static int sn_load(void) {
    static const char *const names[] = {"AudioQueueNewInput", "AudioQueueNewOutput", "AudioQueueAllocateBuffer",
        "AudioQueueEnqueueBuffer", "AudioQueueStart", "AudioQueueDispose"};
    void *lib = dlopen("/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox", RTLD_NOW | RTLD_LOCAL);
    void *found[6];
    for (int i = 0; i < 6; i++)
        if (!lib || !(found[i] = dlsym(lib, names[i]))) return -1;
    memcpy(&sn_queue, found, sizeof sn_queue);
    return 0;
}

// These two run on a thread of the queue's, never two at a time.
static void sn_recorded(void *user, void *queue, struct sn_buffer *b, const void *when, uint32_t n, const void *packets) {
    (void)when;
    (void)n;
    (void)packets;
    struct sn_device *d = user;
    for (size_t at = 0; at < b->size;) {
        unsigned in = d->in;
        if (in - __atomic_load_n(&d->out, __ATOMIC_ACQUIRE) >= SN_BUFFERS) break;   // nobody reads: lost
        size_t n_now = b->size - at < SN_BYTES - d->part ? b->size - at : SN_BYTES - d->part;
        memcpy((uint8_t *)d->pcm[in % SN_BUFFERS] + d->part, (uint8_t *)b->data + at, n_now);
        at += n_now, d->part += n_now;
        if (d->part == SN_BYTES) d->part = 0, __atomic_store_n(&d->in, in + 1, __ATOMIC_RELEASE);
    }
    sn_queue.add(queue, b, 0, NULL);
}

static void sn_played(void *user, void *queue, struct sn_buffer *b) {
    (void)queue;
    (void)b;
    __atomic_add_fetch(&((struct sn_device *)user)->out, 1, __ATOMIC_RELEASE);
}

// Waits until fewer than `most` frames lie between in and out (playing), or until there is one (recording,
// `most` 0). 0, or -1 after 2 seconds.
static int sn_wait(struct sn_device *d, unsigned most) {
    for (int k = 0; k < 400; k++) {
        unsigned n = __atomic_load_n(&d->in, __ATOMIC_ACQUIRE) - __atomic_load_n(&d->out, __ATOMIC_ACQUIRE);
        if (most ? n < most : n > 0) return 0;
        usleep(5000);
    }
    return -1;
}

static void sn_close(struct sn_device *d, int finish) {
    if (finish) sn_wait(d, 1);
    sn_queue.close(d->queue, 1);   // returns when its thread is done with us
}

static const char *sn_open(struct sn_device *d, int play) {
    // lpcm, signed and packed
    struct sn_format format = {SN_RATE, 0x6c70636d, 4 | 8, 2, 1, 2, 1, 16, 0};
    const char *none = play ? "No speakers were found" : "No microphone was found, or macOS' privacy settings keep Discord from it";
    memset(d, 0, sizeof *d);
    d->play = play;
    if (sn_load()) return "macOS' sound library didn't load";
    int32_t error = play ? sn_queue.play(&format, sn_played, d, NULL, NULL, 0, &d->queue)
                         : sn_queue.record(&format, sn_recorded, d, NULL, NULL, 0, &d->queue);
    if (error) {
        LOG("sound: AudioToolbox said %d\n", (int)error);
        return none;
    }
    for (int i = 0; i < SN_BUFFERS && !error; i++) {
        error = sn_queue.buffer(d->queue, SN_BYTES, &d->buffer[i]);
        if (!error && !play) error = sn_queue.add(d->queue, d->buffer[i], 0, NULL);
    }
    if (!error) error = sn_queue.start(d->queue, NULL);
    if (!error) return NULL;
    LOG("sound: AudioToolbox said %d\n", (int)error);
    sn_close(d, 0);
    return none;
}

static int sn_read(struct sn_device *d, int16_t *pcm) {
    if (sn_wait(d, 0)) return -1;
    memcpy(pcm, d->pcm[d->out % SN_BUFFERS], SN_BYTES);
    __atomic_store_n(&d->out, d->out + 1, __ATOMIC_RELEASE);
    return 0;
}

static int sn_write(struct sn_device *d, const int16_t *pcm) {
    if (sn_wait(d, SN_BUFFERS)) return -1;
    struct sn_buffer *b = d->buffer[d->in % SN_BUFFERS];
    memcpy(b->data, pcm, SN_BYTES);
    b->size = SN_BYTES;
    __atomic_store_n(&d->in, d->in + 1, __ATOMIC_RELEASE);
    return sn_queue.add(d->queue, b, 0, NULL) ? -1 : 0;
}

#else   // Intel Macs: nothing native runs
struct sn_device {
    int none;
};
static const char *sn_open(struct sn_device *d, int play) { return d->none = play, "There is no sound here"; }
static int sn_read(struct sn_device *d, int16_t *pcm) { return pcm[0] = 0, d->none = -1; }
static int sn_write(struct sn_device *d, const int16_t *pcm) { return d->none = pcm[0], -1; }
static void sn_close(struct sn_device *d, int finish) { d->none = finish; }
#endif

// Runs fn(arg) on a thread of its own. 0 when it started.
#if NATIVE_WINDOWS
struct sn_start {
    void (*fn)(void *);
    void *arg;
};
static uint32_t SN_API sn_run(void *p) {
    struct sn_start s = *(struct sn_start *)p;
    free(p);
    s.fn(s.arg);
    return 0;
}
static int sn_thread(void (*fn)(void *), void *arg) {
    struct sn_start *s = malloc(sizeof *s);
    if (!s) return -1;
    *s = (struct sn_start){fn, arg};
    void *h = CreateThread(NULL, 1 << 20, sn_run, s, 0, NULL);
    if (!h) free(s);
    else CloseHandle(h);
    return h ? 0 : -1;
}
#elif NATIVE_LINUX || NATIVE_MAC
struct sn_start {
    void (*fn)(void *);
    void *arg;
};
static void *sn_run(void *p) {
    struct sn_start s = *(struct sn_start *)p;
    free(p);
    s.fn(s.arg);
    return NULL;
}
static int sn_thread(void (*fn)(void *), void *arg) {
    struct sn_start *s = malloc(sizeof *s);
    pthread_attr_t how;
    pthread_t t;
    if (!s || pthread_attr_init(&how)) {
        free(s);
        return -1;
    }
    *s = (struct sn_start){fn, arg};
    pthread_attr_setstacksize(&how, 1 << 20);   // macOS gives 512 KB, and an encoder wants a lot
    pthread_attr_setdetachstate(&how, PTHREAD_CREATE_DETACHED);
    int bad = pthread_create(&t, &how, sn_run, s);
    pthread_attr_destroy(&how);
    if (bad) free(s);
    return bad ? -1 : 0;
}
#else
static int sn_thread(void (*fn)(void *), void *arg) { return (void)fn, (void)arg, -1; }
#endif

#endif
