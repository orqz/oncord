<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# QuickCSS

The easy way is oncord's Themes page: take a ready-made set, or click a square and pick a colour. The first pick switches QuickCSS on.
Picked colours are kept in settings.json and never written to the CSS file. Where both set a colour, the picked one wins;
"Reset" brings back the file's. The file in turn wins over themes, and themes over ClientTheme.

## The CSS file

"Edit CSS File" on the same page opens `quickcss.css`. Discord's native app has no CSS, so only the colour variables count. Selectors, fonts, sizes and images are ignored.

    :root {
      --background-primary: #1e1f22;      /* the names Vencord themes use */
      --text-default: rgb(240 240 240);   /* or Phoenix's own */
    }

`quick_css_tokens.txt` lists Phoenix's names. Colours can be hex, `rgb()`, `hsl()`, a CSS colour name, `transparent` or
`var(--name)`. If two lines set the same colour, the later one wins.

What Discord draws over the chat (menus, profiles, the emoji and sticker window, dialogs) goes with the chat's colour unless the
file sets it: `--background-floating`, or Phoenix's `--background-surface-high`, `--background-surface-higher` and `--modal-background`.

## Gradients

Pick one under Gradient on the Themes page, or put it in `quickcss.css` or a theme file:

    :root {
      --background-primary: #1f2c63;     /* for an oncord without gradients */
      --background-secondary: #1b2757;
      --oncord-gradient: linear-gradient(135deg, #0b3038, #1f2c63 50%, #43206a);
    }

It lies behind the whole window. Two to six colours, an angle or `to right`, and percentages if you like. The file's colours
for the chat, the lists, the chat bar and what is drawn over them don't count then. Its other colours do.
Colours that would make text hard to read are drawn darker or lighter. With one of Discord's own Nitro themes on, that theme
stays behind the chat. Only you see it.
