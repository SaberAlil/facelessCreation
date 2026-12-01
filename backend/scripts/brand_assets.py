"""5WKnow brand assets: build the 2560x1440 YouTube banner.

With content/brand/5wknow-banner-original.png (the owner's artwork) the banner is made
from it; otherwise the slogan is put on the generated SVG banner and rendered to PNG.

    python backend/scripts/brand_assets.py

The logo, profile picture and watermark are the channel's original files and are never
changed here. Only the banner's two text lines under the wordmark are replaced with the
slogan; the rest of the SVG stays byte-identical. Rendering uses FFmpeg's librsvg, which
needs Montserrat as an installed font: the bundled @fontsource Montserrat (SIL OFL 1.1, in
video/node_modules) is converted from WOFF to TTF into ~/.local/share/fonts once.
"""

from __future__ import annotations

import re
import struct
import subprocess
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BRAND = REPO / "content" / "brand"
FONTS = REPO / "video/node_modules/@fontsource/montserrat/files"
SLOGAN = ("Five Questions. Five Answers.", "Every Day.")
# keep the important content inside YouTube's centred safe area (1546x423 of 2560x1440)
LINE2 = ('<text x="1156" y="785" font-family="Montserrat ExtraBold" font-size="50" '
         'letter-spacing="1" fill="#FFFFFF">{}</text>')
LINE3 = ('<text x="1156" y="858" font-family="Montserrat ExtraBold" font-size="46" '
         'fill="#3DDCC4">{}</text>')


def woff_to_ttf(src: Path, dest: Path) -> None:
    """WOFF 1.0 is zlib-compressed sfnt tables: unpack them into a TrueType file."""
    d = src.read_bytes()
    flavor, n = struct.unpack(">4xI", d[:8])[0], struct.unpack(">H", d[12:14])[0]
    tables = []
    for i in range(n):
        tag, off, clen, olen, ck = struct.unpack(">4sIIII", d[44 + 20 * i:64 + 20 * i])
        data = d[off:off + clen]
        tables.append((tag, ck, zlib.decompress(data) if clen < olen else data))
    es = max(k for k in range(16) if 2 ** k <= n)
    out = bytearray(struct.pack(">IHHHH", flavor, n, 2 ** es * 16, es, n * 16 - 2 ** es * 16))
    off, body = 12 + 16 * n, bytearray()
    for tag, ck, data in tables:
        out += struct.pack(">4sIII", tag, ck, off + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    dest.write_bytes(bytes(out + body))


def install_fonts() -> None:
    dest = Path.home() / ".local/share/fonts"
    dest.mkdir(parents=True, exist_ok=True)
    changed = False
    for w in (800, 900):
        ttf = dest / f"Montserrat-{w}.ttf"
        if not ttf.is_file():
            woff_to_ttf(FONTS / f"montserrat-latin-{w}-normal.woff", ttf)
            changed = True
    if changed:
        subprocess.run(["fc-cache", "-f", str(dest)], check=True, capture_output=True)


def banner_with_slogan(svg: str) -> str:
    """Replace the text lines at y=785 and y=858 (whatever they say) with the slogan."""
    svg, n2 = re.subn(r'<text x="1156" y="785"[^>]*>.*?</text>',
                      LINE2.format(SLOGAN[0]), svg, count=1)
    svg, n3 = re.subn(r'<text x="1156" y="858"[^>]*>.*?</text>',
                      LINE3.format(SLOGAN[1]), svg, count=1)
    if (n2, n3) != (1, 1):
        raise SystemExit("banner layout not recognised: lines at y=785 / y=858 not found")
    return svg


def render(svg: Path, png: Path, w: int, h: int) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-width", str(w), "-height", str(h),
                    "-i", str(svg), "-frames:v", "1", str(png)], check=True, timeout=120)


def banner_from_artwork(src: Path, out: Path) -> None:
    """The owner's banner artwork (any wide size) as a 2560x1440 YouTube banner: scaled
    to the 1546 px phone-safe width and centred, on a gradient taken from the artwork's
    left edge, with feathered edges (no hard seams)."""
    graph = ("[0]crop=40:ih:0:0,scale=2560:1440,gblur=sigma=30[bg];"
             "[0]scale=1546:-1:flags=lanczos,format=rgba,geq=r='r(X,Y)':g='g(X,Y)':"
             "b='b(X,Y)':a='255*min(1,min(min(X,W-X)/110,min(Y/60,(H-Y)/140)))'[fg];"
             "[bg][fg]overlay=(W-w)/2:(H-h)/2,format=rgb24")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-filter_complex", graph,
                    "-frames:v", "1", str(out)], check=True, timeout=120)


def main() -> None:
    art = BRAND / "5wknow-banner-original.png"  # the owner's banner design wins
    if art.is_file():
        banner_from_artwork(art, BRAND / "5wknow-youtube-banner-2560x1440.png")
        print("banner rebuilt from", art)
        return
    install_fonts()
    svg = BRAND / "5wknow-banner.svg"
    svg.write_text(banner_with_slogan(svg.read_text(encoding="utf-8")), encoding="utf-8")
    render(svg, BRAND / "5wknow-youtube-banner-2560x1440.png", 2560, 1440)
    print("banner updated:", BRAND / "5wknow-youtube-banner-2560x1440.png")


if __name__ == "__main__":
    main()
