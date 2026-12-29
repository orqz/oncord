# Catppuccin themes

Catppuccin colour themes for oncord, as QuickCSS-compatible CSS files.

## Included

- `catppuccin-latte.css` (light)
- `catppuccin-frappe.css` (muted dark)
- `catppuccin-macchiato.css` (medium-contrast dark)
- `catppuccin-mocha.css` (dark)

## Install

Copy a file into your oncord themes folder — `~/.config/oncord/themes/` on Linux and macOS, `%USERPROFILE%\.config\oncord\themes\` on Windows — then enable it in Discord's User Settings → oncord → Themes. The QuickCSS plugin must be enabled.

## Notes

- Colour values follow the [Catppuccin palette](https://github.com/catppuccin/palette) (MIT License); see [catppuccin.com](https://catppuccin.com).
- All themes use a Blue accent by default. To swap it, change both `--brand-experiment` and `--brand-500` to the same hex value.
- For Latte, also set Discord's appearance to Light in User Settings → Appearance, otherwise some elements (like message embeds) stay dark.
- Oncord only uses colours: images and `@import` in theme files are ignored.
