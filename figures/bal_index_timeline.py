ALT = (
    "Index 0 is for the system contracts called before any transaction, indices 1 to n are the"
    " transactions, and index n+1 is for withdrawals and the other system calls after them."
)
CAPTION = "The block access index over a block with n transactions."

STEPS = [
    ("0", "system calls", "before the block's txs", "key"),
    ("1", "tx 1", "", "plain"),
    ("2", "tx 2", "", "plain"),
    ("...", "", "", "off"),
    ("n", "tx n", "", "plain"),
    ("n+1", "withdrawals", "and system calls", "key"),
]


def draw(f):
    from fig import MUTED, SMALL

    if f.narrow:
        for i, (index, what, more, kind) in enumerate(STEPS):
            b = f.box(5, 5 + i * 32, 56, 32, index, kind=kind)
            f.text(74, b.cy, " ".join(filter(None, (what, more))))
        return
    x = 5
    for index, what, more, kind in STEPS:
        w = 175 if kind == "key" else 100
        b = f.box(x, 5, w, 36, index, kind=kind)
        f.text(b.cx, 58, what, anchor="middle")
        f.text(b.cx, 76, more, MUTED, SMALL, "middle")
        x += w
