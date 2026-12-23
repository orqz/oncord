// SPDX-License-Identifier: GPL-3.0-or-later
// oncord_preload.so, loaded into Phoenix with LD_PRELOAD. Phoenix has its own TLS (rustls), so
// there is no libssl to hook: getaddrinfo() answers 127.77.0.1 for Discord's hosts, and connect()
// sends that to the proxy. The launcher's SSL_CERT_FILE makes Phoenix trust its certificate.

#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dlfcn.h>
#include <netdb.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>

#define FAKE_IP "127.77.0.1"

static int debug_on(void) { return getenv("ONCORD_DEBUG") != NULL; }

static int cdn_on(void) {   // ONCORD_CDN=0 keeps Discord's file server out
    const char *cdn = getenv("ONCORD_CDN");
    return !(cdn && strcmp(cdn, "0") == 0);
}
#define HOST_EQ(a, b) (strcasecmp(a, b) == 0)
#define HOST_PREFIX(a, b, n) (strncasecmp(a, b, n) == 0)
#define HOST_CDN_ON cdn_on()
#include "core/hosts.h"

int getaddrinfo(const char *node, const char *service, const struct addrinfo *hints,
    struct addrinfo **res) {
    static int (*real)(const char *, const char *, const struct addrinfo *, struct addrinfo **);
    if (!real) real = dlsym(RTLD_NEXT, "getaddrinfo");

    if (is_hooked_host(node)) {
        struct addrinfo h = {0};
        if (hints) h = *hints;
        h.ai_family = AF_INET;  // our fake address is IPv4 only
        h.ai_flags |= AI_NUMERICHOST;
        h.ai_flags &= ~(AI_CANONNAME | AI_V4MAPPED | AI_ADDRCONFIG);
        if (debug_on()) fprintf(stderr, "[oncord] resolve %s -> " FAKE_IP "\n", node);
        return real(FAKE_IP, service, &h, res);
    }
    return real(node, service, hints, res);
}

int connect(int fd, const struct sockaddr *addr, socklen_t len) {
    static int (*real)(int, const struct sockaddr *, socklen_t);
    if (!real) real = dlsym(RTLD_NEXT, "connect");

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
            return real(fd, (const struct sockaddr *)&to, sizeof(to));
        }
    }
    return real(fd, addr, len);
}
