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

static int is_hooked_host(const char *h) {
    if (!h) return 0;
    static const char *exact[] = {"discord.com", "ptb.discord.com", "canary.discord.com",
                                  "gateway.discord.gg", NULL};
    for (int i = 0; exact[i]; i++)
        if (strcasecmp(h, exact[i]) == 0) return 1;
    const char *cdn = getenv("ONCORD_CDN");
    if (!(cdn && strcmp(cdn, "0") == 0) && strcasecmp(h, "cdn.discordapp.com") == 0) return 1;
    // resume gateways look like gateway-us-east1-b.discord.gg
    size_t n = strlen(h);
    const char *suffix = ".discord.gg";
    size_t sl = strlen(suffix);
    if (strncasecmp(h, "gateway", 7) == 0 && n > sl && strcasecmp(h + n - sl, suffix) == 0)
        return 1;
    return 0;
}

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
