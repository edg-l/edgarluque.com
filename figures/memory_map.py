ALT = (
    "A physical memory map from low to high addresses with the limine type and size of each region,"
    " next to the bitmap after init. Bits are 0 for the USABLE regions and 1 for the reserved ones"
    " between them. The 64 KiB that hold the bitmap itself are inside a USABLE region but stay at 1."
    " The bitmap only spans the first USABLE region to the last, so the first page, the ACPI regions"
    " and the framebuffer have no bit."
)
CAPTION = (
    "The bitmap spans the first USABLE frame to the last. Anything outside that span has no bit:"
    " <code>frame_to_index</code> returns <code>None</code>, and <code>is_frame_allocated</code>"
    " treats it as taken."
)

# Address, type, size, bit.
REGIONS = [
    ("0x0000_0000", "RESERVED", "4 KiB", None),
    ("0x0000_1000", "USABLE", "636 KiB", 0),
    ("0x0009_F000", "RESERVED (VGA, BIOS)", "388 KiB", 1),
    ("0x0010_0000", "the bitmap itself", "64 KiB", "self"),
    ("0x0011_0000", "USABLE", "1.9 GiB", 0),
    ("0x7EE0_0000", "BOOTLOADER_RECLAIMABLE", "2 MiB", 1),
    ("0x7F00_0000", "EXECUTABLE_AND_MODULES", "16 MiB", 1),
    ("0x8000_0000", "USABLE", "112 MiB", 0),
    ("0x86F0_0000", "ACPI_RECLAIMABLE", "128 KiB", None),
    ("0x86F2_0000", "ACPI_NVS", "64 KiB", None),
    ("0x86F3_0000", "MAPPED_RESERVED", "1 MiB", None),
    ("0xFD00_0000", "FRAMEBUFFER", "8 MiB", None),
]
KIND = {None: "off", 0: "on", 1: "plain", "self": "key"}


def draw(f):
    from fig import CYAN, MUTED, SMALL

    if f.narrow:
        band, w, h, bits, bw, n = 86, 188, 38, 284, 60, 3
        f.text(band, 8, "memory map", bold=True)
        f.text(bits, 8, "bitmap", bold=True)
    else:
        band, w, h, bits, bw, n = 100, 290, 28, 456, 120, 6
        f.text(band, 8, "limine memory map", bold=True)
        f.text(bits, 8, "bitmap after init", bold=True)
    y, spans = 24, {}
    for addr, name, size, bit in REGIONS:
        if name == "FRAMEBUFFER":
            f.text(band + w / 2, y + 12, "no RAM here", MUTED, SMALL, "middle")
            y += 24
        f.text(band - 6, y + h / 2, addr, MUTED, SMALL, "end")
        if f.narrow:
            f.box(band, y, w, h, name, size, KIND[bit], align="start")
        else:
            f.box(band, y, w, h, name, kind=KIND[bit], right=size, align="start")
        if bit is not None:
            f.box(bits, y, bw, h, " ".join(["0" if bit == 0 else "1"] * n), kind=KIND[bit])
        spans[name if bit else (name, addr)] = (y, y + h)
        y += h
    if not f.narrow:
        top, bottom = spans["the bitmap itself"]
        f.text(590, (top + bottom) / 2 - 8, "its own frames are", CYAN, SMALL)
        f.text(590, (top + bottom) / 2 + 8, "marked allocated", CYAN, SMALL)
        first = spans["USABLE", "0x0000_1000"][0]
        last = spans["USABLE", "0x8000_0000"][1]
        f.bracket(402, first, last)
        f.path([(402, (first + last) / 2), (448, (first + last) / 2)])
        f.text(590, last - h / 2 - 8, "one bit per", MUTED, SMALL)
        f.text(590, last - h / 2 + 8, "4 KiB frame", MUTED, SMALL)
    legend = [("on", "free, bit is 0"), ("plain", "allocated, bit is 1"), ("off", "no bit at all")]
    if f.narrow:
        legend.insert(2, ("key", "its own frames, also 1"))
    f.legend(5 if f.narrow else band, y + 24, legend)
