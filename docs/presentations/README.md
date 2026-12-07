# Presentations

Slide decks about rdf-persistence, written as text and rendered by [Quarto](https://quarto.org)
into three formats: reveal.js HTML (to present), PPTX (editable) and PDF (Beamer).

| Deck | Audience |
|---|---|
| [`team.qmd`](team.qmd) | our team: why the toolkit exists, what it is, how it works, how to use it |
| [`linkml.qmd`](linkml.qmd) | the LinkML community: LinkML as the single source of a running RDF service |
| [`ontology.qmd`](ontology.qmd) | the ontology community: RDF, named graphs and the W3C standards it builds on |

## Render

```bash
make slides     # every deck, every format, into docs/build/slides/ (git ignores it)
```

`make slides` keeps Quarto’s temporary files in `temp/quarto-tmp/`, not `/tmp`, because the
headless browser that draws the diagrams needs room.

Quarto is a separate install, not a Python dependency: download a release from
[quarto.org](https://quarto.org/docs/download/) (or `gh release download` from
`quarto-dev/quarto-cli` into `~/.local`), then run `quarto install chrome-headless-shell` once:
Quarto draws the Mermaid diagrams with it. The PDF also needs LaTeX with Beamer
(`texlive-latex-extra`) and the Outfit font installed on the machine (the static TTFs from
`github.com/Outfitio/Outfit-Fonts`, in `~/.local/share/fonts`, then `fc-cache -f`). The HTML loads
Outfit from Google Fonts; the PPTX names it, so a machine without Outfit shows a fallback face. To preview one deck while editing: `quarto preview team.qmd`.

## How the decks are written

- **One file per deck**, Markdown with Quarto extensions. `##` starts a slide, `#` a section. Speaker
  notes go in a `::: notes` block.
- **Diagrams are Mermaid**, in ```` ```{mermaid} ```` blocks, using the same `classDef` palette in
  every deck (below).
- **Shared slides** live in `_shared/` and are pulled in with `{{< include _shared/<file>.qmd >}}`,
  so a diagram changed once changes in every deck.
- **One slide, one shape**: the heading, then the `::: notes` block, then one short paragraph, then
  at most one visual (a diagram, a table, a code block or a columns block). The PPTX writer moves
  anything that follows a picture, a table or columns (text, notes, a source line) onto a slide of
  its own, and a bullet list above a diagram splits the slide too. Two visuals overflow the slide in
  HTML. Check with the PPTX slide count: it equals the deck’s headings plus the title slide.
- **No Mermaid mindmaps**: their labels are cut off in the PDF and the PPTX, where diagrams become
  pictures. For a list of features, draw a star instead: a flowchart with a round centre node and
  the items around it (see “The fundamentals” in `team.qmd`). Avoid `~~~` invisible links: they
  push boxes out of line.
- **The look is Meaningfy’s 2026 slide style**, taken from the company’s talk decks and brochures:
  Outfit, navy `#212C4A`, yellow `#EFE509`, white content slides with a navy band and a skewed
  yellow stripe, navy section slides numbered in yellow, the logo bottom right. It lives in three
  places, one per format: `theme.scss` (reveal.js), the Beamer preamble in `_quarto.yml` (PDF), and
  `assets/meaningfy-reference.pptx` (PPTX: theme colours, Outfit, the brand bars on the master).
  Logos are in `assets/` (SVG, and PDF for Beamer). A section opener is `# Title
  {background-color="#212C4A"}`; a statement slide is `## Title {.statement background-color="#EFE509"}`.
- **Diagram colours** follow the brand: `classDef m` light panel, `g` yellow (the thing to notice),
  `r` darker panel, `s` navy with white text.
- **Every claim comes from a page** under `docs/modules/ROOT/pages/`, and a slide names its source.
  When a page changes a claim a slide repeats, change the slide too. Antora does not build this
  folder.
