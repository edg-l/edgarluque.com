ALT = (
    "The e-class of a times 5 holds three nodes: mul, which points to the classes of a and 5; addr,"
    " which computes a plus a times 4 and points only to a; and add, which points to a and to the"
    " class of a shifted left by 2. The shift points to a and 2. Blitz picks addr."
)
CAPTION = (
    "The e-graph of <code>a * 5</code>, without the nodes for <code>imul</code> and the other machine"
    " instructions. Each dashed outline is an e-class, a group of equal values. An arrow points to"
    " the class a node reads."
)
PAD = 9


def eclass(f, x, y, w, label, sub="", kind="plain"):
    """Draws a class that holds one node, and returns the node."""
    node = f.box(x, y, w, 40, label, sub, kind)
    f.frame(x - PAD, y - PAD, w + 2 * PAD, 40 + 2 * PAD)
    return node


def draw(f):
    if f.narrow:
        w, xs, small = 98, (14, 126, 238), 58
    else:
        w, xs, small = 150, (20, 225, 430), 90
    top, low = 14, 132
    f.frame(xs[0] - PAD, 5, xs[2] + w - xs[0] + 2 * PAD, 58)
    mul = f.box(xs[0], top, w, 40, "mul", "a * 5")
    addr = f.box(xs[1], top, w, 40, "addr", "a + a*4", "key")
    add = f.box(xs[2], top, w, 40, "add", "a + (a << 2)", "on")

    five = eclass(f, mul.x, low, small, "5")
    a = eclass(f, addr.cx - small / 2, low, small, "a")
    shl = eclass(f, add.r - small, low, small, "shl", "a << 2", "on")

    into, bend = low - PAD, 92
    f.path([(five.cx, mul.b), (five.cx, into)])
    f.path([(addr.cx, addr.b), (addr.cx, into)])
    f.path([(shl.cx, add.b), (shl.cx, into)])
    side = small / 2 - 6
    f.path([(mul.r - 12, mul.b), (mul.r - 12, bend), (a.cx - side, bend), (a.cx - side, into)])
    f.path([(add.x + 12, add.b), (add.x + 12, bend), (a.cx + side, bend), (a.cx + side, into)])
    f.path([(shl.x, shl.cy), (a.r + PAD, shl.cy)])
    if f.narrow:
        two = eclass(f, shl.x, low + 80, small, "2", kind="on")
        f.path([(shl.cx, shl.b), (shl.cx, two.y - PAD)])
        y = two.b + 28
    else:
        two = eclass(f, 650, low, small, "2", kind="on")
        f.path([(shl.r, shl.cy), (two.x - PAD, shl.cy)])
        y = low + 72
    f.legend(5, y, [("plain", "from the program"), ("on", "added by the rules"), ("key", "picked")])
