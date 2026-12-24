// SPDX-License-Identifier: GPL-3.0-or-later
// VoiceMessages: a sound file as frames for a voice message: SN_FRAME samples, 48 kHz, one channel, 16 bits.

// plugin.py leaves voice-file-<number>.tmp. It starts with struct vf_head, and then has, by its kind,
//   VF_S16, VF_F32   samples, the channels beside each other
//   VF_OPUS          the packets of an Ogg Opus file, each after a u16 with its length
//   VF_PATH          only the file's path, in UTF-8. Windows: Media Foundation reads it here
// Wait on it from a thread of your own.
#define VF_S16 1
#define VF_F32 2
#define VF_OPUS 3
#define VF_PATH 4
#define VF_BLOCK 4096           // samples at a time
#define VF_CHANNELS 32
#define VF_LOWEST 1000          // Hz
#define VF_HIGHEST 768000
#define VF_OPUS_MOST 5760       // samples in an Opus packet, 120 ms
#define VF_PACKET 61440         // bytes

struct vf_head {
    char magic[4];              // "OVF1"
    uint32_t kind, rate, channels;
    uint32_t skip;              // Opus: samples before the sound
    uint32_t kept;              // plugin.py has the .ogg to send, nothing is encoded
    float gain;
    uint32_t total;             // Opus: samples of sound
};

// Any rate to 48 kHz: a sinc under a Kaiser window, 24 zero crossings to each side
#define VR_ZEROS 24
#define VR_FINE 512             // steps between two zero crossings, linear in between
#define VR_BETA 9.0f
#define VR_REACH (VR_ZEROS * 18)   // samples to each side at VF_HIGHEST, and a bit
#define VR_ROOM (VF_BLOCK + 2 * VR_REACH)

struct vf_rate {
    uint32_t rate;
    int reach;                  // samples it takes to each side
    float cut;                  // the highest frequency that stays, in halves of `rate`
    uint64_t base, out;         // the number of in[0], and of the next sample to make
    int n;
    float in[VR_ROOM];
    float curve[VR_ZEROS * VR_FINE + 2];
};

// The Bessel function I0 of 2 * sqrt(q)
static double vr_bessel(double q) {
    double sum = 1, term = 1;
    for (int k = 1; k < 40; k++) term *= q / (k * (double)k), sum += term;
    return sum;
}

// sin(pi * x) / (pi * x)
static double vr_sinc(double x) {
    if (x < 1e-9) return 1;
    double whole = (double)(int)(x + 0.5), y = (x - whole) * 3.14159265358979323846, sum = y, term = y;
    for (int k = 1; k < 10; k++) term *= -y * y / (2 * k * (2 * k + 1)), sum += term;
    return ((int)whole & 1 ? -sum : sum) / (3.14159265358979323846 * x);
}

static void vr_start(struct vf_rate *r, uint32_t rate) {
    r->rate = rate, r->base = r->out = 0;
    r->cut = 0.94f * (rate > SN_RATE ? (float)SN_RATE / (float)rate : 1);
    r->reach = (int)(VR_ZEROS / r->cut) + 1;
    r->n = r->reach;            // silence before the first sample, so in[0] is number -reach
    memset(r->in, 0, sizeof r->in);
    const double all = vr_bessel(VR_BETA * VR_BETA / 4);
    for (int i = 0; i <= VR_ZEROS * VR_FINE; i++) {
        double x = (double)i / VR_FINE, w = x / VR_ZEROS;
        r->curve[i] = (float)(vr_sinc(x) * vr_bessel(VR_BETA * VR_BETA / 4 * (1 - w * w)) / all);
    }
    r->curve[VR_ZEROS * VR_FINE + 1] = 0;
}

// The next sample, if what it's made from is there. 1 if it was.
static int vr_next(struct vf_rate *r, float *out) {
    uint64_t at_ = r->out * r->rate;
    int64_t first = (int64_t)(at_ / SN_RATE - r->base);   // the sample at or before it, less reach: in[] starts there
    float part = (float)(at_ % SN_RATE) / SN_RATE;
    if (first + 2 * r->reach >= r->n) return 0;
    float sum = 0;
    for (int i = 0; i <= 2 * r->reach; i++) {
        float d = ((float)(i - r->reach) - part) * r->cut * VR_FINE;
        if (d < 0) d = -d;
        int step = (int)d;
        if (step >= VR_ZEROS * VR_FINE) continue;
        sum += r->in[first + i] * (r->curve[step] + (r->curve[step + 1] - r->curve[step]) * (d - (float)step));
    }
    *out = sum * r->cut;
    r->out++;
    return 1;
}

// Room for n more samples (n <= VF_BLOCK), when vr_next() has nothing left
static float *vr_room(struct vf_rate *r, int n) {
    int64_t old = (int64_t)(r->out * r->rate / SN_RATE - r->base);
    if (old > r->n) old = r->n;
    if (old > 0) {
        memmove(r->in, r->in + old, (size_t)(r->n - old) * sizeof *r->in);
        r->base += (uint64_t)old, r->n -= (int)old;
    }
    if (n < 0 || n > VR_ROOM - r->n) return NULL;
    return r->in + r->n;
}

// Reading

struct vf_file {
    struct vf_head head;
    FILE *f;
    const char *why;            // why it stopped, if that's not the end
    void *opus;
    uint32_t skipped, made;
    uint8_t raw[VF_BLOCK * 8 * 4];
    float pcm[VF_OPUS_MOST * 2];
    int at, n;                  // what of pcm is read, and is there
    float first[VF_BLOCK];
    int ready, nready;          // what of rate.in is used, and is there, when the file has 48 kHz
    int ended;                  // 1 the file, 2 and its last sound
    uint64_t taken;             // samples at the file's rate
    struct vf_rate rate;
#if NATIVE_WINDOWS
    struct vf_windows {
        void *reader, *buffer;
        const uint8_t *data;
        uint32_t left;          // bytes of data
        int is_float, width;    // bytes a sample
        int started;            // MFStartup and COM
    } win;
#endif
};

static size_t vf_bytes(struct vf_file *v, void *out, size_t n) {
#if NATIVE_WINDOWS              // its small C library has the whole file in memory
    size_t i = 0;
    for (int c; i < n && (c = fgetc(v->f)) != EOF; i++) ((uint8_t *)out)[i] = (uint8_t)c;
    return i;
#else
    return fread(out, 1, n, v->f);
#endif
}

// One sample of `width` bytes, as -1 to 1. Whatever isn't a number is silence.
static float vf_sample(const uint8_t *p, int width, int is_float) {
    if (is_float) {
        float v;
        memcpy(&v, p, sizeof v);
        return v > 8 ? 8 : v < -8 ? -8
            : v == v              ? v
                                  : 0;
    }
    if (width == 1) return (float)(p[0] - 128) / 128;
    uint32_t v = 0;
    for (int i = 0; i < width; i++) v |= (uint32_t)p[i] << (32 - 8 * width + 8 * i);
    return (float)(int32_t)v / 2147483648.0f;
}

static void vf_mix(float *out, const uint8_t *raw, int n, int channels, int width, int is_float) {
    for (int i = 0; i < n; i++) {
        float sum = 0;
        for (int c = 0; c < channels; c++, raw += width) sum += vf_sample(raw, width, is_float);
        out[i] = sum / (float)channels;
    }
}

#define VF_DAMAGED "That file is damaged, or has no sound"

typedef void *(*vf_create_fn)(int32_t rate, int channels, int *error);
typedef int (*vf_decode_fn)(void *decoder, const uint8_t *data, int32_t n, float *pcm, int samples, int fec);
typedef void (*vf_destroy_fn)(void *decoder);

// Up to n samples of an Opus file, one channel
static int vf_opus(struct vf_file *v, float *out, int n) {
    while (v->at == v->n) {
        uint8_t size[2];
        if (v->made >= v->head.total || vf_bytes(v, size, 2) != 2) return 0;
        size_t bytes = size[0] | (size_t)size[1] << 8;
        if (!bytes || bytes > VF_PACKET || vf_bytes(v, v->raw, bytes) != bytes) return v->why = VF_DAMAGED, 0;
        int got = ((vf_decode_fn)NATIVE_AT(vm_b, VM_DECODE))(v->opus, v->raw, (int32_t)bytes, v->pcm, VF_OPUS_MOST, 0);
        if (got < 0 || got > VF_OPUS_MOST) return v->why = VF_DAMAGED, 0;
        uint32_t skip = v->head.skip - v->skipped;
        if (skip > (uint32_t)got) skip = (uint32_t)got;
        v->skipped += skip, v->at = (int)skip, v->n = got;
    }
    if (n > v->n - v->at) n = v->n - v->at;
    if ((uint32_t)n > v->head.total - v->made) n = (int)(v->head.total - v->made);
    int channels = (int)v->head.channels;
    vf_mix(out, (const uint8_t *)(v->pcm + v->at * channels), n, channels, 4, 1);
    for (int i = 0; i < n; i++) out[i] *= v->head.gain;
    v->at += n, v->made += (uint32_t)n;
    return n;
}

// Can we read what head says? The rate can't change once there was sound.
static int vf_fits(const struct vf_file *v) {
    const struct vf_head *h = &v->head;
    return h->channels && h->channels <= VF_CHANNELS && h->rate >= VF_LOWEST && h->rate <= VF_HIGHEST &&
        (!v->rate.rate || v->rate.rate == h->rate);
}

#if NATIVE_WINDOWS

// Media Foundation, whose decoders come with Windows. The numbers are places in each interface's table.
#define MF_API __attribute__((ms_abi))
#define MF_CALL(object, place, type) ((type)(*(void ***)(object))[place])
#define MF_FIRST_AUDIO 0xfffffffdu
#define MF_ALL 0xfffffffeu
#define MF_UNKNOWN_FILE 0xc00d36c4u   // MF_E_UNSUPPORTED_BYTESTREAM_TYPE
#define MF_NO_CODEC 0xc00d5212u       // MF_E_TOPO_CODEC_NOT_FOUND
struct mf_guid {
    uint32_t a;
    uint16_t b, c;
    uint8_t d[8];
};
static const struct mf_guid MF_MAJOR = {0x48eba18e, 0xf8c9, 0x4687, {0xbf, 0x11, 0x0a, 0x74, 0xc9, 0xf9, 0x6a, 0x8f}};
static const struct mf_guid MF_SUBTYPE = {0xf7e34c9a, 0x42e8, 0x4714, {0xb7, 0x4b, 0xcb, 0x29, 0xd7, 0x2c, 0x35, 0xe5}};
static const struct mf_guid MF_NCHANNELS = {0x37e48bf5, 0x645e, 0x4c5b, {0x89, 0xde, 0xad, 0xa9, 0xe2, 0x9b, 0x69, 0x6a}};
static const struct mf_guid MF_RATE = {0x5faeeae7, 0x0290, 0x4c31, {0x9e, 0x8a, 0xc5, 0x34, 0xf6, 0x8d, 0x9d, 0xba}};
static const struct mf_guid MF_BITS = {0xf2deb57f, 0x40fa, 0x4764, {0xaa, 0x33, 0xed, 0x4f, 0x2d, 0x1f, 0xf6, 0x69}};
// The first number is the kind: "auds", PCM 1, float 3
static const struct mf_guid MF_AUDIO = {0x73647561, 0, 0x10, {0x80, 0, 0, 0xaa, 0, 0x38, 0x9b, 0x71}};

typedef uint32_t(MF_API *mf_one_fn)(void *);
typedef uint32_t(MF_API *mf_set_guid_fn)(void *, const struct mf_guid *, const struct mf_guid *);
typedef uint32_t(MF_API *mf_get_guid_fn)(void *, const struct mf_guid *, struct mf_guid *);
typedef uint32_t(MF_API *mf_get_u32_fn)(void *, const struct mf_guid *, uint32_t *);
typedef uint32_t(MF_API *mf_select_fn)(void *, uint32_t, int);
typedef uint32_t(MF_API *mf_type_fn)(void *, uint32_t, void **);
typedef uint32_t(MF_API *mf_set_type_fn)(void *, uint32_t, uint32_t *, void *);
typedef uint32_t(MF_API *mf_sample_fn)(void *, uint32_t, uint32_t, uint32_t *, uint32_t *, int64_t *, void **);
typedef uint32_t(MF_API *mf_buffer_fn)(void *, void **);
typedef uint32_t(MF_API *mf_lock_fn)(void *, uint8_t **, uint32_t *, uint32_t *);
extern int SN_API MultiByteToWideChar(uint32_t, uint32_t, const char *, int, uint16_t *, int);

static struct {
    uint32_t(MF_API *com)(void *, uint32_t);
    void(MF_API *com_end)(void);
    uint32_t(MF_API *start)(uint32_t, uint32_t);
    uint32_t(MF_API *end)(void);
    uint32_t(MF_API *type)(void **);
    uint32_t(MF_API *open)(const uint16_t *, void *, void **);
} mf;

static int mf_load(void) {
    static const char *const names[6][2] = {{"ole32.dll", "CoInitializeEx"}, {"ole32.dll", "CoUninitialize"}, {"mfplat.dll", "MFStartup"}, {"mfplat.dll", "MFShutdown"}, {"mfplat.dll", "MFCreateMediaType"}, {"mfreadwrite.dll", "MFCreateSourceReaderFromURL"}};
    void *found[6];
    for (int i = 0; i < 6; i++) {
        void *lib = LoadLibraryA(names[i][0]);
        if (!lib || !(found[i] = GetProcAddress(lib, names[i][1]))) return -1;
    }
    memcpy(&mf, found, sizeof mf);
    return 0;
}

static void mf_release(void *object) {
    if (object) MF_CALL(object, 2, mf_one_fn)(object);
}

// What comes out: PCM (1) or float (3). 0 when it's set.
static int mf_ask(void *reader, uint32_t kind) {
    void *type = NULL;
    struct mf_guid sub = MF_AUDIO;
    sub.a = kind;
    if (mf.type(&type)) return -1;
    uint32_t bad = MF_CALL(type, 24, mf_set_guid_fn)(type, &MF_MAJOR, &MF_AUDIO) | MF_CALL(type, 24, mf_set_guid_fn)(type, &MF_SUBTYPE, &sub) | MF_CALL(reader, 7, mf_set_type_fn)(reader, MF_FIRST_AUDIO, NULL, type);
    mf_release(type);
    return bad ? -1 : 0;
}

// What comes out now, into head and win. 0 when we can read that.
static int mf_look(struct vf_file *v) {
    void *type = NULL;
    struct mf_guid sub = {0};
    uint32_t bits = 0;
    if (MF_CALL(v->win.reader, 6, mf_type_fn)(v->win.reader, MF_FIRST_AUDIO, &type) || !type) return -1;
    uint32_t bad = MF_CALL(type, 10, mf_get_guid_fn)(type, &MF_SUBTYPE, &sub) | MF_CALL(type, 7, mf_get_u32_fn)(type, &MF_NCHANNELS, &v->head.channels) | MF_CALL(type, 7, mf_get_u32_fn)(type, &MF_RATE, &v->head.rate) | MF_CALL(type, 7, mf_get_u32_fn)(type, &MF_BITS, &bits);
    mf_release(type);
    v->win.is_float = sub.a == 3, v->win.width = (int)bits / 8;
    return bad || (sub.a != 1 && sub.a != 3) || bits % 8 || bits < 8 || bits > 32 || (sub.a == 3 && bits != 32) ? -1 : 0;
}

static const char *mf_open(struct vf_file *v, const char *path) {
    if (mf_load()) return "This Windows can't open sound files. It needs Microsoft's Media Feature Pack";
    if (!MultiByteToWideChar(65001 /* UTF-8 */, 0, path, -1, (uint16_t *)v->raw, sizeof v->raw / 2)) return "That file's path is too long";
    uint32_t com = mf.com(NULL, 0);
    if (mf.start(0x10070, 1 /* no network */)) {
        if (!(com >> 31)) mf.com_end();
        return "Windows' sound library didn't start";
    }
    v->win.started = com >> 31 ? 1 : 2;
    uint32_t error = mf.open((uint16_t *)v->raw, NULL, &v->win.reader);
    if (error || !v->win.reader) {
        LOG("sound: Media Foundation said %x\n", error);
        return error == MF_UNKNOWN_FILE || error == MF_NO_CODEC ? "Windows can't open this kind of file. Try an mp3" : VF_DAMAGED;
    }
    MF_CALL(v->win.reader, 4, mf_select_fn)(v->win.reader, MF_ALL, 0);
    if (MF_CALL(v->win.reader, 4, mf_select_fn)(v->win.reader, MF_FIRST_AUDIO, 1)) return VF_DAMAGED;
    if (mf_ask(v->win.reader, 1) && mf_ask(v->win.reader, 3)) return "Windows can't open this kind of file. Try an mp3";
    return mf_look(v) ? VF_DAMAGED : NULL;
}

static void mf_drop_buffer(struct vf_file *v) {
    if (v->win.buffer) MF_CALL(v->win.buffer, 4, mf_one_fn)(v->win.buffer), mf_release(v->win.buffer);
    v->win.buffer = NULL, v->win.left = 0;
}

static void mf_close(struct vf_file *v) {
    mf_drop_buffer(v);
    mf_release(v->win.reader);
    if (v->win.started) mf.end();
    if (v->win.started == 2) mf.com_end();
}

static int mf_read(struct vf_file *v, float *out, int n) {
    uint32_t frame = v->head.channels * (uint32_t)v->win.width;
    int empty = 0;
    while (v->win.left < frame) {
        uint32_t index = 0, flags = 0, size = 0;
        int64_t when = 0;
        void *sample = NULL;
        uint8_t *data = NULL;
        mf_drop_buffer(v);
        uint32_t error = MF_CALL(v->win.reader, 9, mf_sample_fn)(v->win.reader, MF_FIRST_AUDIO, 0, &index, &flags, &when, &sample);
        if (error || flags & 1) {
            LOG("sound: Media Foundation said %x while it read\n", error);
            mf_release(sample);
            return v->why = VF_DAMAGED, 0;
        }
        if (flags & 0x20) {      // some AAC files say their real rate only with their first sound
            if (mf_look(v) || !vf_fits(v)) {
                mf_release(sample);
                return v->why = VF_DAMAGED, 0;
            }
            frame = v->head.channels * (uint32_t)v->win.width;
        }
        if (sample) {
            uint32_t bad = MF_CALL(sample, 41, mf_buffer_fn)(sample, &v->win.buffer);
            mf_release(sample);
            if (!bad && MF_CALL(v->win.buffer, 3, mf_lock_fn)(v->win.buffer, &data, NULL, &size)) {
                mf_release(v->win.buffer);
                v->win.buffer = NULL, bad = 1;
            }
            if (bad) return v->why = VF_DAMAGED, 0;
            v->win.data = data, v->win.left = size;
        }
        if (v->win.left < frame && flags & 2) return 0;
        if (v->win.left < frame && ++empty == 1000) return v->why = VF_DAMAGED, 0;
    }
    if ((uint32_t)n > v->win.left / frame) n = (int)(v->win.left / frame);
    vf_mix(out, v->win.data, n, (int)v->head.channels, v->win.width, v->win.is_float);
    v->win.data += (uint32_t)n * frame, v->win.left -= (uint32_t)n * frame;
    return n;
}
#endif

// Opens the file that `path` leads to and deletes it: the sound never stays on the disk. NULL, or why not.
static const char *vf_open(struct vf_file *v, const char *path) {
    memset(v, 0, sizeof *v);
    v->f = fopen(path, "rb");
#if !NATIVE_WINDOWS
    remove(path);
#endif
    struct vf_head *h = &v->head;
    if (!v->f || vf_bytes(v, h, sizeof *h) != sizeof *h || memcmp(h->magic, "OVF1", 4)) return "That file is gone. Choose it again";
    if (h->kind == VF_PATH) {
#if NATIVE_WINDOWS
        char *file = calloc(1, 32768);
        const char *why = file && vf_bytes(v, file, 32767) ? mf_open(v, file) : "There isn't enough memory";
        free(file);
        if (why) return why;
#else
        return VF_DAMAGED;
#endif
    } else if (h->kind == VF_OPUS) {
        int error = 0;
        if (h->channels > 2) return VF_DAMAGED;
        v->opus = ((vf_create_fn)NATIVE_AT(vm_b, VM_DECODER))(SN_RATE, (int)h->channels, &error);
        if (!v->opus) return "There isn't enough memory";
    } else if (h->kind != VF_S16 && h->kind != VF_F32) return VF_DAMAGED;
    return vf_fits(v) ? NULL : VF_DAMAGED;
}

static void vf_close(struct vf_file *v) {
#if NATIVE_WINDOWS
    mf_close(v);
#endif
    if (v->opus) ((vf_destroy_fn)NATIVE_AT(vm_b, VM_DESTROY))(v->opus);
    if (v->f) fclose(v->f);
}

// Up to n samples at the file's own rate, one channel. 0 at the end, or when `why` says what's wrong.
static int vf_read(struct vf_file *v, float *out, int n) {
    if (v->head.kind == VF_OPUS) return vf_opus(v, out, n);
#if NATIVE_WINDOWS
    if (v->head.kind == VF_PATH) return mf_read(v, out, n);
#endif
    int width = v->head.kind == VF_F32 ? 4 : 2, channels = (int)v->head.channels;
    if (n > (int)sizeof v->raw / width / channels) n = (int)sizeof v->raw / width / channels;
    n = (int)(vf_bytes(v, v->raw, (size_t)(n * width * channels)) / (size_t)(width * channels));
    vf_mix(out, v->raw, n, channels, width, width == 4);
    return n;
}

static int16_t vf_s16(float s) {
    if (s != s) return 0;
    s *= 32768;
    return s >= 32767 ? 32767 : s <= -32768 ? -32768
                                            : (int16_t)(s < 0 ? s - 0.5f : s + 0.5f);
}

// The next frame, the last one filled up with silence. 1, or 0 at the end or when `why` says what's wrong.
static int vf_next(struct vf_file *v, int16_t *pcm) {
    struct vf_rate *r = &v->rate;
    int made = 0;
    while (made < SN_FRAME) {
        if (v->ended == 2) break;
        if (r->rate == SN_RATE && v->ready == v->nready) {   // nothing to work out
            v->ready = 0, v->nready = vf_read(v, r->in, VF_BLOCK);
            if (!v->nready) v->ended = 2;
        }
        if (r->rate == SN_RATE) {
            while (made < SN_FRAME && v->ready < v->nready) pcm[made++] = vf_s16(r->in[v->ready++]);
            continue;
        }
        float s;
        if (r->rate && vr_next(r, &s)) {
            // silence after the end is only there to finish the sound
            if (v->ended && (r->out - 1) * r->rate >= v->taken * SN_RATE) v->ended = 2;
            else pcm[made++] = vf_s16(s);
            continue;
        }
        if (v->ended) {
            float *room = vr_room(r, r->reach);
            if (!room) break;
            memset(room, 0, (size_t)r->reach * sizeof *room);
            r->n += r->reach;
            continue;
        }
        // The rate is sure once there is sound, which then goes where the filter wants it
        float *room = r->rate ? vr_room(r, VF_BLOCK) : v->first;
        int n = room ? vf_read(v, room, VF_BLOCK) : 0;
        if (v->why) return 0;
        if (n && !r->rate) {
            if (v->head.rate == SN_RATE) {
                r->rate = SN_RATE, v->ready = 0, v->nready = n;
                memcpy(r->in, v->first, (size_t)n * sizeof *r->in);
                continue;
            }
            vr_start(r, v->head.rate);
            memcpy(r->in + r->n, v->first, (size_t)n * sizeof *r->in);
        }
        if (!n) v->ended = r->rate ? 1 : 2;
        r->n += n, v->taken += (uint64_t)n;
    }
    if (v->why || !made) return 0;
    memset(pcm + made, 0, (size_t)(SN_FRAME - made) * sizeof *pcm);
    return 1;
}
