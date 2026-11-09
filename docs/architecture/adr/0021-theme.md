# 0021 — Theme

**Status:** Accepted
**Date:** 2026-11-05

> Text from `docs/plans/product_technical_plan.md` §2.6.

**Decision.**
- `shared/theme.css` starts with the demo's `:root` token block **verbatim** (`docs/design/career-os-demo.html` lines 13–36): light tokens, the dark block under `@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){…}}`, `:root[data-theme="dark"]{…}`, and the per-section `--sec` mapping, which in the product is set on `<body data-section="…">` instead of `data-view`.
- Below the tokens, the same file defines the UI §3 component classes (exact list in `implementation_plan_v2.md` WP A-UI0): `.panel`, `.panel.attn`, `.btn`, `.btn.primary`, `.btn.danger`, `.chip` + `.c-ok/.c-warn/.c-camp/.c-bad`, `.tag` + `.t-interview/.t-reply/.t-apply/.t-campaign`, `.stepper`, `.queue-row`, `.draft-box`, `.toast`, `.inline-confirm`, `.progress`, `.tabbar` (phone), `.hl-title` (highlighter stroke), `.mono`.
- Fonts are imported once in `web/src/main.tsx` and `extension/src/popup/main.tsx`:

```ts
import "@fontsource/young-serif/400.css";
import "@fontsource/atkinson-hyperlegible/400.css";
import "@fontsource/atkinson-hyperlegible/700.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "@shared/theme.css";
```

- Theme switch: System · Light · Dark. Sets or removes `document.documentElement.dataset.theme` and stores `localStorage["twin.theme"]` inside `try/catch`.
