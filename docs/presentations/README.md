# Presentations

Slide decks about rdf-persistence, written as text and rendered by [Quarto](https://quarto.org)
to reveal.js HTML (to present). The PDF is printed from that HTML, so the two look the same.

| Deck | Audience |
|---|---|
| [`platform.qmd`](platform.qmd) | everyone: the whole story, then the developer's, the modeller's, the ontologist's and the operator's view |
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

- **Each slide is written once**, in a section file under `_shared/`, Markdown with Quarto
  extensions; a deck is a cover and a list of `{{< include _shared/<file>.qmd >}}` (see "The
  unified deck and its cuts"). `##` starts a slide, `#` a section opener. Speaker notes go in a
  `::: notes` block.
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

Mermaid still renders (`{mermaid}` blocks), but the decks use the inline diagrams below instead.

## Diagrams

**Show, then say.** A slide is a title that states its message and one diagram that proves it; the
words a presenter says go in the notes. A lede is optional and one short sentence at most. Cards and
flows are fine for a list; anything with structure (containment, branches, lanes, before and after)
is a diagram.

A diagram is inline SVG in a raw HTML block, styled by `theme.scss`, so it uses the brand face and
colours and prints the same in the PDF:

````markdown
```{=html}
<svg class="dgm" viewBox="0 0 1500 500" role="img" aria-label="What the diagram shows">
  <rect class="nav" x="40" y="40" width="300" height="110" rx="16"/>
  <text class="c b w" x="190" y="95">rp-generate</text>
  <path class="ln" d="M340,95 H384"/><polygon class="head" points="400,95 384,86 384,104"/>
</svg>
```
````

- **Canvas:** 1500 wide; one unit is about one pixel of the slide. Height to fit, at most about 620
  under a one-line title.
- **Shapes** (`rect` classes): `box` grey, `hlb` pale yellow, `yel` yellow, `nav` navy, `out` white
  with a navy edge, `graph` dashed navy (a named graph), `zone` dotted grey (outside, not stored),
  `band` a grey lane. Round corners with `rx` (12 to 18; 25 for a pill).
- **Text** (`text` classes, combine them): `c` centred, `r` right-aligned, `b` bold, `l` large
  title, `s` small, `xs` small capitals label, `w` white, `y` yellow, `m` muted, `mono` code. Text
  is vertically centred on its `y`. Default 24 px; keep labels to a few words.
- **Lines:** `path class="ln"` (navy), add `ly` yellow, `lm` muted, `dash` dashed. Arrow heads are a
  `polygon class="head"` (same colour classes) drawn at the end: no `marker` elements, because
  their ids clash when a diagram is included twice.
- **The map** (`_shared/map.qmd`) shows how the parts work together around book 42. To zoom into
  one part, wrap it: `::: {.focus .f-acc}` then `{{< include _shared/map.qmd >}}` then `:::`; the
  other parts fade. Parts: `agg`, `wf`, `cm`, `acc`, `prov`, `trace`, and the viewpoints `dev`,
  `model`, `rdf`, `ops`.
- **The protagonist:** the examples follow the toy library: book 42, its chapters, Ana (librarian),
  Ben, and Clara (reviewer); the workflow goes draft → in review → accepted. Reuse them, so the story carries from slide to slide.

## The unified deck and its cuts

`platform.qmd` is the whole story. Each section lives once in `_shared/` and is included:

| File | Section | In |
|---|---|---|
| `story.qmd` | why, one source of truth, how the parts work together | all decks |
| `developer.qmd` | the application developer's view | platform, team |
| `modeller.qmd` | the modeller's view: LinkML and EA | platform, linkml |
| `ontologist.qmd` | the ontologist's view: RDF and the W3C standards | platform, ontology |
| `operator.qmd` | running it: production, tests, tracing, limits | platform, team |
| `questions-linkml.qmd`, `questions-ontology.qmd` | questions for each community | platform and its deck |
| `next.qmd` | where to read next | all decks |

`team.qmd`, `linkml.qmd` and `ontology.qmd` are cuts for one audience: a cover and a list of
includes. A slide is changed in its section file, never copied.
