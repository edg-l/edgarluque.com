ALT = (
    "A 64-bit virtual address splits into a sign extension, four 9-bit table indices and a 12-bit"
    " page offset. CR3 points at the level 4 table. Each index picks an entry in its table, and that"
    " entry points at the next table down. The level 1 entry points at the 4 KiB frame, and the page"
    " offset picks the byte inside it."
)
CAPTION = (
    "CR3 and the entries hold physical addresses, unreachable without the HHDM offset. That's four"
    " loads to translate one address, which is what the TLB exists to avoid repeating."
    " <code>map_to</code> allocates a frame for any"
    " L3, L2 or L1 table that doesn't exist yet, which is why it needs a frame allocator."
)

LEVELS = [("L4", "47:39", 2), ("L3", "38:30", 4), ("L2", "29:21", 1), ("L1", "20:12", 3)]
ROWS, ROW = 6, 16


def draw(f):
    narrow(f) if f.narrow else wide(f)


def table(f, x, y, w, picked, label):
    """Draws a table as a stack of rows and returns its first and picked rows."""
    rows = [f.box(x, y + i * ROW, w, ROW, kind="key" if i == picked else "plain") for i in range(ROWS)]
    f.text(x + w / 2, y + ROWS * ROW + 13, label, anchor="middle")
    return rows[0], rows[picked]


def wide(f):
    from fig import MUTED, SMALL

    f.text(10, 12, "a virtual address", MUTED, SMALL)
    f.box(10, 26, 104, 30, "sign extend", kind="off")
    f.text(62, 68, "63:48", MUTED, SMALL, "middle")
    top = 116
    prev = f.box(24, top, 60, ROW, "CR3", kind="key")
    for i, (level, bits, picked) in enumerate(LEVELS):
        x = 114 + i * 124
        field = f.box(x, 26, 124, 30, f"{level} index", kind="on")
        f.text(x + 62, 68, bits, MUTED, SMALL, "middle")
        first, entry = table(f, x + 18, top, 88, picked, f"{level} table")
        f.path([(field.cx, 80), (field.cx, top)])
        f.arrow(prev, first)
        prev = entry
    f.box(610, 26, 140, 30, "page offset", kind="on")
    f.text(680, 68, "11:0", MUTED, SMALL, "middle")
    first, _ = table(f, 628, top, 104, 4, "4 KiB frame")
    f.path([(680, 80), (680, top)])
    f.arrow(prev, first)


def narrow(f):
    from fig import MUTED, SMALL

    f.text(70, 10, "address bits", MUTED, SMALL, "middle")
    prev = f.box(200, 0, 140, 26, "CR3", kind="key")
    y = 50
    for level, bits, _ in LEVELS:
        field = f.box(10, y, 120, 42, f"{level} index", bits, "on")
        entry = f.box(200, y, 140, 42, f"{level} table", "one entry")
        f.arrow(field, entry, "picks")
        f.arrow(prev, entry)
        prev, y = entry, y + 66
    field = f.box(10, y, 120, 42, "page offset", "11:0", "on")
    frame = f.box(200, y, 140, 42, "4 KiB frame", "one byte", "key")
    f.arrow(field, frame, "picks")
    f.arrow(prev, frame)
