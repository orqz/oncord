// SPDX-License-Identifier: GPL-3.0-or-later
// The hosts whose traffic goes through oncord. The including file defines HOST_EQ(a, b) and
// HOST_PREFIX(a, b, n), both ignoring case (Windows has no C runtime there), and HOST_CDN_ON:
// Discord's file server too, so oncord can serve its own avatar.

static const char *const ONCORD_HOSTS[] = {"discord.com", "ptb.discord.com", "canary.discord.com",
    "gateway.discord.gg", NULL};
#define ONCORD_CDN_HOST "cdn.discordapp.com"

static int is_hooked_host(const char *h) {
    if (!h) return 0;
    for (int i = 0; ONCORD_HOSTS[i]; i++)
        if (HOST_EQ(h, ONCORD_HOSTS[i])) return 1;
    if (HOST_CDN_ON && HOST_EQ(h, ONCORD_CDN_HOST)) return 1;
    // resume gateways look like gateway-us-east1-b.discord.gg
    size_t n = 0, sl = sizeof ".discord.gg" - 1;
    while (h[n]) n++;
    return n > sl && HOST_PREFIX(h, "gateway", 7) && HOST_EQ(h + n - sl, ".discord.gg");
}
