static void friends_since_install(const struct native_build *b) {
    pf_add(b, "FriendsSince", "native-profile-friends-since.txt",
           PF_SMALL | PF_FULL, 2);
}
