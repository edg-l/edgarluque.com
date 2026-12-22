ALT = (
    "The BAL feeds three threads that run inside one std::thread::scope. The warmer loads the listed"
    " state into a cache that the EVM reads. The EVM runs the transactions, and what they touched"
    " must match the BAL. The merkleizer computes the state root, which must match the header."
)
CAPTION = "The block is rejected if either check fails."

LANES = [
    ("warmer", "loads the listed state"),
    ("EVM", "runs the transactions"),
    ("merkleizer", "computes the state root"),
]


def draw(f):
    from fig import MUTED, SMALL

    if f.narrow:
        bal = f.box(115, 5, 120, 32, "BAL", kind="key")
        f.frame(5, 62, 340, 236)
        f.text(15, 76, "std::thread::scope", MUTED, SMALL)
        y, x, w = 100, 40, 270
    else:
        bal = f.box(10, 129, 80, 48, "BAL", kind="key")
        f.frame(140, 5, 270, 296)
        f.text(150, 19, "std::thread::scope", MUTED, SMALL)
        y, x, w = 40, 170, 210
    step = 68 if f.narrow else 89
    lanes = [f.box(x, y + i * step, w, 48, *lane) for i, lane in enumerate(LANES)]
    f.arrow(lanes[0], lanes[1], "cached state")
    if f.narrow:
        f.path([(175, 37), (175, 62)])
        f.box(5, 318, 165, 48, "access check", "touched = BAL", "on")
        f.box(180, 318, 165, 48, "root check", "root = header", "on")
        f.path([(88, 298), (88, 318)])
        f.path([(262, 298), (262, 318)])
        return
    for lane in lanes:
        f.arrow(bal, lane)
    access = f.box(590, lanes[1].y, 160, 48, "access check", "must match the BAL", "on")
    root = f.box(590, lanes[2].y, 160, 48, "root check", "must match header", "on")
    f.arrow(lanes[1], access, "touched state")
    f.arrow(lanes[2], root, "state root")
