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
