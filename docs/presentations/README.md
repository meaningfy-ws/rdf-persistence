# Presentations

Slide decks about rdf-persistence, written as text and rendered by [Quarto](https://quarto.org)
to reveal.js HTML (to present). The PDF is printed from that HTML, so the two look the same.

| Deck | Audience |
|---|---|
| [`team.qmd`](team.qmd) | our team: why the toolkit exists, what it is, how it works, how to use it |
| [`linkml.qmd`](linkml.qmd) | the LinkML community: LinkML as the single source of a running RDF service |
| [`ontology.qmd`](ontology.qmd) | the ontology community: RDF, named graphs and the W3C standards it builds on |

## Render

```bash
make slides     # every deck, HTML and PDF, into docs/build/slides/ (git ignores it)
```

Quarto is a separate install, not a Python dependency: download a release from
[quarto.org](https://quarto.org/docs/download/) (or `gh release download` from
`quarto-dev/quarto-cli` into `~/.local`), then run `quarto install chrome-headless-shell` once:
`make slides` prints the PDF with it. Temporary files go to `temp/`. The HTML loads Outfit and the
Lucide icons from public CDNs at render time and embeds them, so the rendered file works offline.
To preview one deck while editing: `quarto preview team.qmd`.

There is no PPTX: the slide parts below are HTML and CSS, which PowerPoint cannot take.

## How the decks are written

- **One file per deck**, Markdown with Quarto extensions. `##` starts a slide, `#` a section
  opener. Speaker notes go in a `::: notes` block. **Shared slides** live in `_shared/` and are
  pulled in with `{{< include _shared/<file>.qmd >}}`.
- **The look is Meaningfy’s 2026 SME brochures** (meaningfy.lu, Resources, SMEs): Outfit, navy
  `#212C4A`, yellow `#EFE509`, a blueprint navy cover, white content slides built from rounded cards,
  line icons, pills and banners. It all lives in `theme.scss`.
- **Every slide**: an eyebrow and a title in the heading, notes, one lede, then one visual made of
  the parts below, and at most one banner. Keep text short: a card holds a title and one line.
- **Every claim comes from a page** under `docs/modules/ROOT/pages/`. When a page changes a claim a
  slide repeats, change the slide too. Antora does not build this folder.
- **Check before a PR:** `make slides`, then the PDF page count must equal the slide count (an
  overflowing slide prints on two pages), and look at the PDF pages.

## Slide parts

| Part | Markdown |
|---|---|
| Cover (first slide) | `## {.cover data-state="cover" background-image="assets/blueprint.svg" background-color="#212C4A"}`, then `![](assets/meaningfy-logo-navy.svg){.logo-pill}`, a `::: {.cover-grid}` with the text left and a `.panel` right; see `team.qmd` |
| Section opener | `# Title {background-image="assets/blueprint.svg" background-color="#212C4A"}`; numbered 01, 02… by CSS |
| Eyebrow and title | `## [Section · topic]{.eyebrow} The slide’s message as a sentence` |
| Lede | `[One or two sentences.]{.lede}` |
| Highlight | `[words]{.hl}`: yellow underline, or yellow text on navy |
| Icon | `[]{.icon-database}`: any [Lucide](https://lucide.dev/icons) name, version 0.460 |
| Card | `::: card` (grey), or with `.hl-card` (pale yellow), `.yellow`, `.navy`, `.outline` (white, navy edge); content: an icon line, `**Title**`, then one line |
| Card grid | `::: {.cards .c3}` around cards; `.c1` to `.c4` columns; add `.numbered` for numbered circles |
| Flow | `::: flow` around cards, drawn with arrows between; a `::: stack` or a `.cards` grid can be a step; `.w2`, `.w3` widen a step; `.tight` for five or six steps; `.numbered` numbers them |
| Pills | `::: pills` around `[Label]{.pill}` spans, or pills inside a card |
| Banner | `::: banner` (navy, **bold** in yellow) or `::: {.banner .light}` (pale yellow) |
| Example panel | `::: panel` with `[Title *Example*]{.panel-head}`, `[Band]{.band}` (yellow) or `{.band .grey}`, `[Row]{.row}` or `{.row .soft}` |

Mermaid still renders (`{mermaid}` blocks) for a diagram cards cannot show, but cards are the default.
