// SPDX-License-Identifier: GPL-3.0-or-later
// oncord_mac.dylib, loaded into Phoenix with DYLD_INSERT_LIBRARIES: the macOS oncord_preload.c.
// Hooks go in the __interpose section, so our own calls still reach the original.

// Certificates: Phoenix asks Apple's Security framework, not a PEM file. We add oncord's CA
// (ONCORD_CA) as an extra anchor inside Phoenix only; the system keychain isn't touched.

// Sign-in: Discord keeps it in the keychain under its team's access group, which our re-signed copy
// can't use. So we drop the group, and it lands in the login keychain.

#include <CoreFoundation/CoreFoundation.h>
#include <Security/Security.h>
#include <arpa/inet.h>
#include <netdb.h>
#include <netinet/in.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/socket.h>

#define FAKE_IP "127.77.0.1"

#define INTERPOSE(replacement, original) \
    __attribute__((used)) static struct { \
        const void *r; \
        const void *o; \
    } interpose_##original __attribute__((section("__DATA,__interpose"))) = { \
        (const void *)(unsigned long)&replacement, (const void *)(unsigned long)&original}

static int debug_on(void) { return getenv("ONCORD_DEBUG") != NULL; }

// Network

static int cdn_on(void) {   // ONCORD_CDN=0 keeps Discord's file server out
    const char *cdn = getenv("ONCORD_CDN");
    return !(cdn && strcmp(cdn, "0") == 0);
}
#define HOST_EQ(a, b) (strcasecmp(a, b) == 0)
#define HOST_PREFIX(a, b, n) (strncasecmp(a, b, n) == 0)
#define HOST_CDN_ON cdn_on()
#include "../preload/core/hosts.h"

static int my_getaddrinfo(const char *node, const char *service, const struct addrinfo *hints,
    struct addrinfo **res) {
    if (is_hooked_host(node)) {
        struct addrinfo h = {0};
        if (hints) h = *hints;
        h.ai_family = AF_INET;  // our fake address is IPv4 only
        h.ai_flags |= AI_NUMERICHOST;
        h.ai_flags &= ~(AI_CANONNAME | AI_V4MAPPED | AI_ADDRCONFIG);
        if (debug_on()) fprintf(stderr, "[oncord] resolve %s -> " FAKE_IP "\n", node);
        return getaddrinfo(FAKE_IP, service, &h, res);
    }
    return getaddrinfo(node, service, hints, res);
}
INTERPOSE(my_getaddrinfo, getaddrinfo);

static int my_connect(int fd, const struct sockaddr *addr, socklen_t len) {
    if (addr && addr->sa_family == AF_INET && len >= sizeof(struct sockaddr_in)) {
        const struct sockaddr_in *in = (const struct sockaddr_in *)addr;
        struct in_addr fake;
        inet_pton(AF_INET, FAKE_IP, &fake);
        if (in->sin_addr.s_addr == fake.s_addr) {
            const char *p = getenv("ONCORD_PORT");
            struct sockaddr_in to = *in;
            inet_pton(AF_INET, "127.0.0.1", &to.sin_addr);
            to.sin_port = htons(p ? (unsigned short)atoi(p) : 47443);
            if (debug_on()) fprintf(stderr, "[oncord] connect fd %d -> proxy :%d\n", fd, ntohs(to.sin_port));
            return connect(fd, (const struct sockaddr *)&to, sizeof(to));
        }
    }
    return connect(fd, addr, len);
}
INTERPOSE(my_connect, connect);

// Certificates

static SecCertificateRef ca_cert;
static CFDataRef ca_subject;

static int b64val(int c) {
    if (c >= 'A' && c <= 'Z') return c - 'A';
    if (c >= 'a' && c <= 'z') return c - 'a' + 26;
    if (c >= '0' && c <= '9') return c - '0' + 52;
    if (c == '+') return 62;
    if (c == '/') return 63;
    return -1;
}

// Loads the first certificate of the PEM file ONCORD_CA, once.
static void load_ca(void) {
    const char *path = getenv("ONCORD_CA");
    if (!path) return;
    FILE *f = fopen(path, "rb");
    if (!f) return;
    static char pem[65536];
    size_t n = fread(pem, 1, sizeof pem - 1, f);
    fclose(f);
    pem[n] = 0;
    char *b = strstr(pem, "-----BEGIN CERTIFICATE-----");
    char *e = b ? strstr(b, "-----END CERTIFICATE-----") : NULL;
    if (!b || !e) return;
    b += strlen("-----BEGIN CERTIFICATE-----");
    static unsigned char der[49152];
    size_t len = 0;
    unsigned acc = 0;
    int bits = 0;
    for (char *p = b; p < e && len < sizeof der; p++) {
        int v = b64val((unsigned char)*p);
        if (v < 0) continue;  // newlines, '='
        acc = (acc << 6) | (unsigned)v;
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            der[len++] = (unsigned char)(acc >> bits);
        }
    }
    CFDataRef data = CFDataCreate(NULL, der, (CFIndex)len);
    if (!data) return;
    ca_cert = SecCertificateCreateWithData(NULL, data);
    CFRelease(data);
    if (ca_cert) ca_subject = SecCertificateCopyNormalizedSubjectSequence(ca_cert);
    if (debug_on()) fprintf(stderr, "[oncord] proxy CA %s\n", ca_cert ? "loaded" : "unreadable");
}

// Did the oncord CA issue this chain's first certificate?
static int issued_by_oncord(SecTrustRef trust) {
    if (!ca_subject || SecTrustGetCertificateCount(trust) < 1) return 0;
    int yes = 0;
    CFArrayRef chain = SecTrustCopyCertificateChain(trust);
    if (!chain) return 0;
    if (CFArrayGetCount(chain) > 0) {
        SecCertificateRef leaf = (SecCertificateRef)CFArrayGetValueAtIndex(chain, 0);
        CFDataRef issuer = SecCertificateCopyNormalizedIssuerSequence(leaf);
        if (issuer) {
            yes = CFEqual(issuer, ca_subject);
            CFRelease(issuer);
        }
    }
    CFRelease(chain);
    return yes;
}

static bool my_SecTrustEvaluateWithError(SecTrustRef trust, CFErrorRef *error) {
    static pthread_once_t once = PTHREAD_ONCE_INIT;
    pthread_once(&once, load_ca);
    if (trust && issued_by_oncord(trust)) {
        CFArrayRef cur = NULL;
        SecTrustCopyCustomAnchorCertificates(trust, &cur);
        CFMutableArrayRef anchors = cur ? CFArrayCreateMutableCopy(NULL, 0, cur)
                                        : CFArrayCreateMutable(NULL, 0, &kCFTypeArrayCallBacks);
        if (cur) CFRelease(cur);
        CFArrayAppendValue(anchors, ca_cert);
        SecTrustSetAnchorCertificates(trust, anchors);
        SecTrustSetAnchorCertificatesOnly(trust, false);  // the system roots still count
        CFRelease(anchors);
        if (debug_on()) fprintf(stderr, "[oncord] trusting the proxy's certificate\n");
    }
    return SecTrustEvaluateWithError(trust, error);
}
INTERPOSE(my_SecTrustEvaluateWithError, SecTrustEvaluateWithError);

// Keychain

// A keychain query without Discord's access group and the data protection keychain, which an ad hoc
// signed app can't use. NULL when nothing needs to change.
static CFDictionaryRef without_access_group(CFDictionaryRef d) {
    if (!d || CFGetTypeID(d) != CFDictionaryGetTypeID()) return NULL;
    const void *drop[] = {kSecAttrAccessGroup, kSecUseDataProtectionKeychain, kSecAttrAccessible,
        kSecAttrAccessControl};
    int any = 0;
    for (size_t i = 0; i < sizeof drop / sizeof *drop; i++)
        if (CFDictionaryContainsKey(d, drop[i])) any = 1;
    if (!any) return NULL;
    CFMutableDictionaryRef m = CFDictionaryCreateMutableCopy(NULL, 0, d);
    for (size_t i = 0; i < sizeof drop / sizeof *drop; i++) CFDictionaryRemoveValue(m, drop[i]);
    return m;
}

static OSStatus my_SecItemAdd(CFDictionaryRef attrs, CFTypeRef *result) {
    CFDictionaryRef a = without_access_group(attrs);
    OSStatus s = SecItemAdd(a ? a : attrs, result);
    if (a) CFRelease(a);
    return s;
}
INTERPOSE(my_SecItemAdd, SecItemAdd);

static OSStatus my_SecItemCopyMatching(CFDictionaryRef query, CFTypeRef *result) {
    CFDictionaryRef q = without_access_group(query);
    OSStatus s = SecItemCopyMatching(q ? q : query, result);
    if (q) CFRelease(q);
    return s;
}
INTERPOSE(my_SecItemCopyMatching, SecItemCopyMatching);

static OSStatus my_SecItemUpdate(CFDictionaryRef query, CFDictionaryRef attrs) {
    CFDictionaryRef q = without_access_group(query), a = without_access_group(attrs);
    OSStatus s = SecItemUpdate(q ? q : query, a ? a : attrs);
    if (q) CFRelease(q);
    if (a) CFRelease(a);
    return s;
}
INTERPOSE(my_SecItemUpdate, SecItemUpdate);

static OSStatus my_SecItemDelete(CFDictionaryRef query) {
    CFDictionaryRef q = without_access_group(query);
    OSStatus s = SecItemDelete(q ? q : query);
    if (q) CFRelease(q);
    return s;
}
INTERPOSE(my_SecItemDelete, SecItemDelete);

__attribute__((constructor)) static void hello(void) {
    // DYLD_INSERT_LIBRARIES stays set for when Phoenix restarts itself. Its helper apps are
    // hardened, so macOS ignores it for them.
    if (debug_on()) fprintf(stderr, "[oncord] loaded into Phoenix\n");
}
