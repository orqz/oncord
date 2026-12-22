// SPDX-License-Identifier: GPL-3.0-or-later
// macOS smoke test for oncord_mac.dylib (CI runs it on macos-latest).
//
//   smoke net        resolve discord.com, connect, TLS through the oncord
//                    proxy, check the certificate with SecTrustEvaluateWithError
//                    (the call Phoenix makes), GET /api/v9/gateway
//   smoke keychain   store, read and delete a keychain item under Discord's
//                    access group in the data protection keychain, the way
//                    Phoenix keeps its sign-in
//
// Run it with DYLD_INSERT_LIBRARIES=macos/oncord_mac.dylib, ONCORD_PORT and
// ONCORD_CA, like the launcher runs Phoenix. Exit code 0 = it worked.
#include <CoreFoundation/CoreFoundation.h>
#include <Security/SecureTransport.h>
#include <Security/Security.h>
#include <arpa/inet.h>
#include <netdb.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#pragma clang diagnostic ignored "-Wdeprecated-declarations"  // SecureTransport

static OSStatus rd(SSLConnectionRef c, void *buf, size_t *len) {
    ssize_t n = read((int)(intptr_t)c, buf, *len);
    if (n <= 0) {
        *len = 0;
        return n == 0 ? errSSLClosedGraceful : errSSLClosedAbort;
    }
    OSStatus s = (size_t)n < *len ? errSSLWouldBlock : noErr;
    *len = (size_t)n;
    return s;
}

static OSStatus wr(SSLConnectionRef c, const void *buf, size_t *len) {
    ssize_t n = write((int)(intptr_t)c, buf, *len);
    if (n < 0) {
        *len = 0;
        return errSSLClosedAbort;
    }
    *len = (size_t)n;
    return noErr;
}

static int net(void) {
    struct addrinfo hints = {0}, *res;
    hints.ai_socktype = SOCK_STREAM;
    if (getaddrinfo("discord.com", "443", &hints, &res) != 0) {
        puts("FAIL resolve");
        return 1;
    }
    char ip[64];
    inet_ntop(AF_INET, &((struct sockaddr_in *)res->ai_addr)->sin_addr, ip, sizeof ip);
    printf("discord.com -> %s\n", ip);
    if (strcmp(ip, "127.77.0.1") != 0) {
        puts("FAIL getaddrinfo isn't hooked");
        return 1;
    }

    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (connect(fd, res->ai_addr, res->ai_addrlen) != 0) {
        perror("FAIL connect");
        return 1;
    }

    SSLContextRef ctx = SSLCreateContext(NULL, kSSLClientSide, kSSLStreamType);
    SSLSetIOFuncs(ctx, rd, wr);
    SSLSetConnection(ctx, (SSLConnectionRef)(intptr_t)fd);
    SSLSetPeerDomainName(ctx, "discord.com", 11);
    SSLSetSessionOption(ctx, kSSLSessionOptionBreakOnServerAuth, true);
    OSStatus s;
    do s = SSLHandshake(ctx);
    while (s == errSSLWouldBlock);
    if (s != errSSLServerAuthCompleted) {
        printf("FAIL handshake %d\n", (int)s);
        return 1;
    }

    SecTrustRef trust = NULL;
    SSLCopyPeerTrust(ctx, &trust);
    SecPolicyRef pol = SecPolicyCreateSSL(true, CFSTR("discord.com"));
    SecTrustSetPolicies(trust, pol);
    CFArrayRef chain = SecTrustCopyCertificateChain(trust);
    CFStringRef issuer = chain ? SecCertificateCopySubjectSummary(
                                     (SecCertificateRef)CFArrayGetValueAtIndex(chain, CFArrayGetCount(chain) - 1))
                               : NULL;
    char name[256] = "?";
    if (issuer) CFStringGetCString(issuer, name, sizeof name, kCFStringEncodingUTF8);
    printf("certificate chain ends at: %s\n", name);
    CFErrorRef err = NULL;
    bool ok = SecTrustEvaluateWithError(trust, &err);
    printf("SecTrustEvaluateWithError: %s\n", ok ? "trusted" : "NOT trusted");
    if (!ok) {
        CFShow(err);
        return 2;
    }   // 2: the "no ONCORD_CA" run expects this
    do s = SSLHandshake(ctx);
    while (s == errSSLWouldBlock);
    if (s != noErr) {
        printf("FAIL handshake after trust %d\n", (int)s);
        return 1;
    }

    const char *req = "GET /api/v9/gateway HTTP/1.1\r\nHost: discord.com\r\nConnection: close\r\n\r\n";
    size_t done;
    SSLWrite(ctx, req, strlen(req), &done);
    char buf[4096];
    size_t got = 0, n;
    while (got < sizeof buf - 1) {
        s = SSLRead(ctx, buf + got, sizeof buf - 1 - got, &n);
        got += n;
        if (s != noErr && s != errSSLWouldBlock) break;
    }
    buf[got] = 0;
    printf("%.*s\n", (int)(strchr(buf, '\r') ? strchr(buf, '\r') - buf : 0), buf);
    if (strncmp(buf, "HTTP/1.1 200", 12) != 0 || !strstr(buf, "gateway")) {
        puts("FAIL response");
        return 1;
    }
    puts("net OK");
    return 0;
}

static int keychain(void) {
    CFStringRef group = CFSTR("53Q6R32WPB.com.hnc.Discord");
    CFStringRef svc = CFSTR("oncord-smoke-test");
    CFDataRef secret = CFDataCreate(NULL, (const UInt8 *)"token", 5);
    const void *k[] = {kSecClass, kSecAttrService, kSecAttrAccount, kSecAttrAccessGroup,
        kSecUseDataProtectionKeychain, kSecValueData};
    const void *v[] = {kSecClassGenericPassword, svc, CFSTR("ci"), group, kCFBooleanTrue, secret};
    CFDictionaryRef add = CFDictionaryCreate(NULL, k, v, 6, &kCFTypeDictionaryKeyCallBacks,
        &kCFTypeDictionaryValueCallBacks);
    CFDictionaryRef q = CFDictionaryCreate(NULL, k, v, 5, &kCFTypeDictionaryKeyCallBacks,
        &kCFTypeDictionaryValueCallBacks);
    SecItemDelete(q);
    OSStatus s = SecItemAdd(add, NULL);
    printf("SecItemAdd: %d\n", (int)s);
    if (s != errSecSuccess) return 1;

    const void *k2[] = {kSecClass, kSecAttrService, kSecAttrAccount, kSecAttrAccessGroup,
        kSecUseDataProtectionKeychain, kSecReturnData};
    const void *v2[] = {kSecClassGenericPassword, svc, CFSTR("ci"), group, kCFBooleanTrue, kCFBooleanTrue};
    CFDictionaryRef get = CFDictionaryCreate(NULL, k2, v2, 6, &kCFTypeDictionaryKeyCallBacks,
        &kCFTypeDictionaryValueCallBacks);
    CFTypeRef out = NULL;
    s = SecItemCopyMatching(get, &out);
    printf("SecItemCopyMatching: %d\n", (int)s);
    if (s != errSecSuccess || !out || !CFEqual(out, secret)) return 1;
    s = SecItemDelete(q);
    printf("SecItemDelete: %d\n", (int)s);
    if (s != errSecSuccess) return 1;
    puts("keychain OK");
    return 0;
}

int main(int argc, char **argv) {
    if (argc > 1 && strcmp(argv[1], "keychain") == 0) return keychain();
    return net();
}
