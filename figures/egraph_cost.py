ALT = (
    "Five ways to go from a to a times 5, with their total cost. The generic mul has an infinite"
    " cost. imul costs 4. A shift of 1.62 and an add of 1.55 cost 3.17. lea costs 2. The address"
    " a plus a times 4 costs 0, and Blitz picks it."
)
CAPTION = "The cost of each way to compute <code>a * 5</code>. The numbers on the right are the totals."

ROWS = [
    ([("mul", "generic")], "∞", "off"),
    ([("imul", "4")], "4", "plain"),
    ([("shl", "1.62"), ("add", "1.55")], "3.17", "plain"),
    ([("lea", "2")], "2", "plain"),
    ([("addr", "0")], "0", "key"),
]


def draw(f):
    from fig import MUTED, SMALL

    if f.narrow:
        source, cols, w, total_x, total_w = 34, (66, 172), 78, 281, 56
    else:
        source, cols, w, total_x, total_w = 70, (150, 350), 130, 580, 110
    top, step, h = 32, 52, 38
    bottom = top + step * (len(ROWS) - 1) + h
    f.text(total_x + total_w / 2, 11, "total", MUTED, SMALL, "middle")
    a = f.box(5, top, source, bottom - top, "a")
    for i, (ops, total, kind) in enumerate(ROWS):
        y = top + i * step
        last = a
        for x, (name, cost) in zip(cols[-len(ops) :], ops):
            node = f.box(x, y, w, h, name, cost, kind)
            f.arrow(last, node, at=node.cy)
            last = node
        f.arrow(last, f.box(total_x, y, total_w, h, total, kind=kind), at=last.cy)
