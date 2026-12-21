"""Generate Windows resources at build time from CircuForge's PCB motif."""
from pathlib import Path

from PIL import Image, ImageDraw


ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
NAVY = "#0b2030"
COPPER = "#ffc47c"
MINT = "#59efd0"


def mark():
    image = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, 255, 255), radius=56, fill=NAVY)
    draw.line([(190, 60), (97, 60), (60, 97), (60, 159), (97, 196), (190, 196)],
              fill=MINT, width=25, joint="curve")
    draw.line([(100, 132), (125, 132), (147, 97), (171, 155), (190, 127), (225, 127)],
              fill="white", width=15, joint="curve")
    for y in (60, 196):
        draw.ellipse((168, y-22, 212, y+22), fill=COPPER)
        draw.ellipse((181, y-9, 199, y+9), fill=NAVY)
    return image


def render(work: Path, version: str):
    numbers = tuple(map(int, version.split("."))) + (0,)
    if len(numbers) != 4 or not all(0 <= n <= 65535 for n in numbers):
        raise ValueError("Expected a Windows-compatible three-part version")
    icon = mark()
    icon.save(work / "CircuForge.ico", sizes=[(n, n) for n in ICON_SIZES])
    panel = Image.new("RGB", (164, 314), NAVY)
    draw = ImageDraw.Draw(panel)
    for y in range(8, 314, 14):
        for x in range(8, 164, 14):
            draw.point((x, y), "#33606c")
    for i in range(5):
        x = 21 + i * 24
        y = 173 + i * 18
        draw.line([(x, 314), (x, y+28), (x+28, y)], fill="#238e86", width=3)
        draw.ellipse((x+23, y-5, x+33, y+5), fill=COPPER)
        draw.ellipse((x+26, y-2, x+30, y+2), fill=NAVY)
    badge = icon.resize((134, 134), Image.Resampling.LANCZOS)
    panel.paste(badge, (15, 15), badge)
    panel.save(work / "welcome.bmp")
    (work / "version.txt").write_text(
        f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, fileType=1),
  kids=[StringFileInfo([StringTable('040904b0', [
    StringStruct('FileDescription', 'CircuForge RC Studio'),
    StringStruct('ProductName', 'CircuForge'),
    StringStruct('FileVersion', '{version}'),
    StringStruct('ProductVersion', '{version}'),
    StringStruct('OriginalFilename', 'CircuForge.exe')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])""", "utf-8")
