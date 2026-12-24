// SPDX-License-Identifier: GPL-3.0-or-later
// Is there no graphics card, so that Phoenix draws with the processor (llvmpipe on Linux, WARP on Windows)? Asked
// the way Phoenix finds its card, once, in a thread: starting a card's driver can take a tenth of a second.

static int software_answer;   // 0: not known yet, 1: there is a card, 2: there is none

#ifdef _WIN32
#define DX_API __attribute__((ms_abi))
extern void *DX_API LoadLibraryA(const char *);
extern void *DX_API GetProcAddress(void *, const char *);
struct dx_adapter {   // DXGI_ADAPTER_DESC1
    uint16_t name[128];
    uint32_t vendor, device, subsystem, revision;
    uint64_t memory[3], luid;
    uint32_t flags, pad;
};
_Static_assert(sizeof(struct dx_adapter) == 312 && offsetof(struct dx_adapter, flags) == 304, "DXGI_ADAPTER_DESC1");
#define DX_CALL(object, slot, type) ((type)(*(void ***)(object))[slot])
typedef uint32_t(DX_API *dx_release)(void *);
typedef int32_t(DX_API *dx_next)(void *, uint32_t, void **);
typedef int32_t(DX_API *dx_what)(void *, struct dx_adapter *);

static int software_only(void) {
    static const uint8_t factory1[16] = {0x78, 0xae, 0x0a, 0x77, 0x6f, 0xf2, 0xba, 0x4d, 0xa8, 0x29, 0x25, 0x3c, 0x83, 0xd1, 0xb3, 0x87};
    void *lib = LoadLibraryA("dxgi.dll"), *factory = NULL, *adapter;
    int32_t(DX_API * make)(const void *, void **) = lib ? (int32_t(DX_API *)(const void *, void **))GetProcAddress(lib, "CreateDXGIFactory1") : NULL;
    if (!make || make(factory1, &factory) < 0 || !factory) return 0;
    int seen = 0, cards = 0;
    for (uint32_t i = 0; i < 16 && DX_CALL(factory, 12, dx_next)(factory, i, &adapter) >= 0; i++) {   // EnumAdapters1
        struct dx_adapter d = {0};
        if (DX_CALL(adapter, 10, dx_what)(adapter, &d) >= 0) {   // GetDesc1
            seen++;
            if (!(d.flags & 2) && !(d.vendor == 0x1414 && d.device == 0x8c)) cards++;   // Microsoft's own is WARP
        }
        DX_CALL(adapter, 2, dx_release)(adapter);
    }
    DX_CALL(factory, 2, dx_release)(factory);
    return seen && !cards;
}
#elif defined(__linux__)
#include <dlfcn.h>
static int software_only(void) {
    void *lib = dlopen("libvulkan.so.1", RTLD_NOW | RTLD_LOCAL);
    if (!lib) return 0;
    int (*make)(const void *, const void *, void **) = (int (*)(const void *, const void *, void **))dlsym(lib, "vkCreateInstance");
    void (*end)(void *, const void *) = (void (*)(void *, const void *))dlsym(lib, "vkDestroyInstance");
    int (*list)(void *, uint32_t *, void **) = (int (*)(void *, uint32_t *, void **))dlsym(lib, "vkEnumeratePhysicalDevices");
    void (*what)(void *, void *) = (void (*)(void *, void *))dlsym(lib, "vkGetPhysicalDeviceProperties");
    static const struct {
        uint32_t type;
        const void *next;
        uint32_t flags;
        const void *app;
        uint32_t nlayers;
        const void *layers;
        uint32_t nmore;
        const void *more;
    } plain = {.type = 1};   // VkInstanceCreateInfo
    void *vk = NULL, *devices[16];
    uint32_t n = 16, cards = 0;
    if (!make || !end || !list || !what || make(&plain, NULL, &vk)) return 0;
    if (list(vk, &n, devices) < 0) n = 0;
    for (uint32_t i = 0; i < n; i++) {
        uint32_t facts[512] = {0};   // VkPhysicalDeviceProperties: 824 bytes, the fifth number is the kind
        what(devices[i], facts);
        if (facts[4] != 4) cards++;   // 4: VK_PHYSICAL_DEVICE_TYPE_CPU
    }
    end(vk, NULL);
    return n && !cards;
}
#else
static int software_only(void) { return 0; }   // every Mac has one
#endif

static void software_find(void) {
    int none = software_only();
    if (none) fprintf(stderr, "[oncord] QuickCSS: no graphics card, gradients are drawn in pieces\n");
    __atomic_store_n(&software_answer, none ? 2 : 1, __ATOMIC_RELEASE);
}

#ifdef _WIN32
extern void *DX_API CreateThread(void *, size_t, uint32_t(DX_API *)(void *), void *, uint32_t, uint32_t *);
extern int DX_API CloseHandle(void *);
static uint32_t DX_API software_thread(void *unused) {
    (void)unused;
    software_find();
    return 0;
}
static void software_start(void) {
    void *t = CreateThread(NULL, 0, software_thread, NULL, 0, NULL);
    if (t) CloseHandle(t);
}
#else
static void *software_thread(void *unused) {
    (void)unused;
    software_find();
    return NULL;
}
static void software_start(void) {
    pthread_t t;
    if (!pthread_create(&t, NULL, software_thread, NULL)) pthread_detach(t);
}
#endif

static int software(void) { return __atomic_load_n(&software_answer, __ATOMIC_ACQUIRE) == 2; }

// UI thread, now and then. Asks once there is a gradient. 1, once: there is no card, so draw everything again.
static int software_news(int gradients) {
    static int asked, told;
    if (gradients && !asked++) software_start();
    return software() && !told++;
}
