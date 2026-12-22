ALT = (
    "Bit 63 is no-execute, bits 62 to 59 are the protection key, bits 58 to 52 are free for the OS,"
    " bits 51 to 12 hold the physical address, bits 11 to 9 are free for the OS, and bits 8 to 0 are"
    " the global, page size, dirty, accessed, cache-disable, write-through, user, writable and"
    " present flags."
)
CAPTION = (
    "The address field starts at bit 12 because frames are 4 KiB aligned, an address always ends"
    " in twelve zeros. Those twelve bits are the flags."
)

HIGH = [("NX", "63", 1, "on"), ("PK", "62:59", 1.5, "plain"), ("free", "58:52", 1.5, "off")]
ADDRESS = ("physical address", "51:12", 4.4, "key")
LOW = [
    ("free", "11:9", 1.5, "off"),
    ("G", "8", 1, "on"),
    ("PS", "7", 1, "plain"),
    ("D", "6", 1, "plain"),
    ("A", "5", 1, "plain"),
    ("PCD", "4", 1, "plain"),
    ("PWT", "3", 1, "plain"),
    ("U/S", "2", 1, "plain"),
    ("RW", "1", 1, "on"),
    ("P", "0", 1, "on"),
]


def row(f, y, fields):
    from fig import MUTED, SMALL

    x, unit = 5, (f.w - 10) / sum(w for _, _, w, _ in fields)
    for name, bits, w, kind in fields:
        b = f.box(x, y, w * unit, 32, name, kind=kind)
        f.text(b.cx, y + 45, bits, MUTED, SMALL, "middle")
        x += w * unit


def draw(f):
    if f.narrow:
        row(f, 5, [*HIGH, ADDRESS])
        row(f, 76, LOW)
        y = 152
    else:
        row(f, 5, [*HIGH, ADDRESS, *LOW])
        y = 80
    f.legend(5, y, [("on", "flags this part sets"), ("off", "yours to use")])
