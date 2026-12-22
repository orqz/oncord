# Security policy

Everything Phoenix sends and receives goes through oncord: it runs a local TLS proxy with its own certificate authority and
loads a library into Phoenix. A bug there can expose a Discord token or messages, so security reports come first.

Only the latest release gets fixes. oncord updates itself; Settings → oncord → Updater shows your version.

## Reporting a problem

Please don't open a public issue. [Report it privately on GitHub](https://github.com/orqz/oncord/security/advisories/new) with what
you found, how to reproduce it, your system and your oncord version. You can expect a first answer within a few days. Once a fix
is out, the advisory is published with credit to you, unless you'd rather stay anonymous.

For example:

- other users can read the proxy's key, or something other than Phoenix trusts its certificate
- the proxy can be reached from another computer
- a plugin, the updater or the installer fetches or runs code from somewhere it shouldn't
- a message, profile or server can make oncord run code or leak your token

Not for us: problems in Discord's own client and servers (tell Discord), and that client mods break Discord's Terms of Service.
