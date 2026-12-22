ALT = (
    "Two ways to compile p[i]. Choosing the shift for i times 8 first takes two instructions: shl"
    " computes x, then mov loads from p plus x. Keeping every form open takes one: mov loads from p"
    " plus i times 8."
)
CAPTION = "The two ways to load <code>p[i]</code>. In orange, what Blitz generates."


def draw(f):
    if f.narrow:
        (ix, iw), (sx, sw), (mx, mw) = (5, 40), (75, 95), (200, 145)
    else:
        (ix, iw), (sx, sw), (mx, mw) = (60, 90), (230, 170), (480, 220)
    f.text(ix, 12, "choosing the shift first")
    i = f.box(ix, 28, iw, 40, "i")
    shl = f.box(sx, 28, sw, 40, "shl", "x = i * 8", "on")
    f.arrow(i, shl)
    f.arrow(shl, f.box(mx, 28, mw, 40, "mov", "load [p + x]", "on"))

    f.text(ix, 100, "keeping every form until the end")
    i = f.box(ix, 116, iw, 40, "i")
    f.arrow(i, f.box(mx, 116, mw, 40, "mov", "load [p + i*8]", "key"))
