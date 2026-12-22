# Figures

Diagrams for the posts. Each file here draws one, and `fig.py` turns it into a shortcode.

```sh
figures/fig.py              # build all
figures/fig.py page_walk    # build one
```

`page_walk.py` becomes `templates/shortcodes/page_walk.html`, used in a post as `{{ page_walk() }}`.
Edit the Python file, never the generated HTML, and commit both.

## A figure

```python
ALT = "What the diagram says, for someone who can't see it."
CAPTION = "One or two sentences under it. HTML is allowed."


def draw(f):
    y = 90 if f.narrow else 5
    a = f.box(5, 5, 120, 40, "request", "from the client")
    b = f.box(5 if f.narrow else 220, y, 120, 40, "cache", kind="key")
    f.arrow(a, b, "reads")
```

`draw` runs twice: 760px wide, and 350px wide for phones with `f.narrow` set. Shapes that sit
side by side in the wide layout usually stack in the narrow one.

Box kinds: `plain`, `on` (the ones the text is about), `key` (the single thing to look at first) and
`off` (unused or outside). Add `f.legend` when a kind needs explaining.

The build fails when a label doesn't fit its box, texts overlap, a line crosses a label or another
box, an arrow is too short to see, or something leaves the canvas.

## Rules

- A figure shows one mechanism. If a sentence says it faster, write the sentence.
- Labels are a few words. Sentences go in the caption or the post.
- An arrow means something moves along it. Label it when that isn't obvious.
- The caption has to work for both layouts, so no "on the right".
