import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage


ROOT = Path(__file__).resolve().parents[1]
ATLAS_SIZE = 2048
GRID_SIZE = 4
TILE_SIZE = ATLAS_SIZE // GRID_SIZE
GUTTER = 16
TEXTURE_DIRECTORY = Path("Textures/DonJVenusSuit")
MATERIALS = (
    ("CeramicIvory", (224, 222, 213), 0, 135),
    ("Graphite", (43, 53, 64), 110, 115),
    ("Vermilion", (243, 76, 24), 12, 146),
    ("Copper", (217, 134, 73), 240, 182),
    ("Bellows", (27, 33, 41), 0, 52),
    ("Titanium", (158, 171, 184), 228, 172),
    ("AmberLamp", (27, 35, 44), 150, 128),
    ("Slate", (103, 120, 137), 54, 105),
    ("Nameplate", (23, 31, 42), 16, 82),
    ("Controls", (21, 29, 38), 105, 117),
    ("HeatWarning", (28, 35, 44), 10, 78),
    ("Radiator", (38, 47, 58), 196, 132),
    ("CyanLamp", (27, 35, 44), 150, 128),
    ("BronzeGradient", (89, 46, 22), 230, 225),
    ("Sole", (24, 29, 35), 0, 45),
    ("HazardStripe", (243, 76, 24), 12, 126),
)
CHANNEL_SOURCE = "https://www.spaceengineersgame.com/modding-guides/modding/"

_SPEC = importlib.util.spec_from_file_location("venus_surface_builder", ROOT / "tools/build_venus_assets.py")
_ASSETS = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_ASSETS)


def encoded_linear_channel(values):
    linear = np.clip(np.asarray(values, dtype=np.float32), 0.0, 1.0)
    encoded = np.where(linear <= 0.0031308, linear * 12.92,
                       1.055 * linear ** (1.0 / 2.4) - 0.055)
    return np.rint(encoded * 255.0).astype(np.uint8)


class TileSurface:
    def __init__(self, index):
        self.index = index
        self.name, self.base, self.base_metal, self.base_gloss = MATERIALS[index]
        random = np.random.default_rng(2026120900 + index)
        grain = ndimage.gaussian_filter(random.standard_normal((TILE_SIZE, TILE_SIZE)), 0.7)
        broad = random.standard_normal((12, 12)).astype(np.float32)
        broad = np.asarray(Image.fromarray(broad).resize((TILE_SIZE, TILE_SIZE), Image.Resampling.BICUBIC))
        variation = grain * 1.8 + broad * 0.82
        gloss = self.base_gloss + grain * 2.5 + broad * 1.2
        height = grain * 0.018
        if index in (3, 5):
            # Brossage fin du métal, surtout visible dans les reflets rasants.
            strokes = ndimage.gaussian_filter(random.standard_normal(grain.shape), (0.4, 9.0))
            variation += 12.0 * strokes
            gloss += 30.0 * strokes
            height += 0.14 * strokes
        elif index == 4:
            # Je croise les deux brins du tissu en alternant celui qui passe au-dessus.
            y, x = np.indices(grain.shape, dtype=np.float32)
            warp = np.cos((x + y) * np.pi / 6)
            weft = np.cos((x - y) * np.pi / 6)
            weave = np.where(warp * weft >= 0, np.abs(warp), np.abs(weft))
            variation += 10.0 * (weave - 0.65)
            gloss += 22.0 * (weave - 0.65)
            height += 0.14 * (weave - 0.65)
        elif index == 13:
            # La géométrie donne la courbure de la visière. Je garde son poli uniforme.
            height.fill(0)
            gloss.fill(self.base_gloss)
        colors = np.clip(np.asarray(self.base)[None, None, :] + variation[:, :, None], 0.0, 255.0)
        self.color = Image.fromarray(np.rint(colors).astype(np.uint8))
        self.metal = Image.new("L", (TILE_SIZE, TILE_SIZE), self.base_metal)
        self.gloss = Image.fromarray(np.rint(np.clip(gloss, 0.0, 255.0)).astype(np.uint8))
        self.height = Image.fromarray(height.astype(np.float32))
        self.ao = Image.new("F", (TILE_SIZE, TILE_SIZE), 1.0)
        self.emission = Image.new("F", (TILE_SIZE, TILE_SIZE), 0.0)
        if index in (0, 1, 2, 5, 7):
            for unused in range(19):
                x, y = random.integers(48, TILE_SIZE - 64, size=2)
                length = int(random.integers(4, 17))
                shade = tuple(max(0, value - 4) for value in self.base)
                self.paint("line", (int(x), int(y), int(x + length), int(y + 1)),
                           color=shade, height=-0.026, width=1)

    def paint(self, method, coordinates, color=None, metal=None, gloss=None,
              height=None, ao=None, emission=None, **options):
        for field, value in (("color", color), ("metal", metal), ("gloss", gloss),
                             ("height", height), ("ao", ao), ("emission", emission)):
            if value is not None:
                getattr(ImageDraw.Draw(getattr(self, field)), method)(coordinates, fill=value, **options)

    def text(self, label, y, size, color, metal=0, emission=None, x=TILE_SIZE // 2):
        font = ImageFont.load_default(size=size)
        options = {"font": font, "anchor": "mt", "spacing": 0}
        for field, value in (("color", color), ("metal", metal), ("emission", emission)):
            if value is not None:
                ImageDraw.Draw(getattr(self, field)).text((x, y), label, fill=value, **options)

    def bolts(self):
        for x, y in ((55, 55), (457, 55), (55, 457), (457, 457)):
            self.paint("ellipse", (x - 9, y - 9, x + 9, y + 9),
                       color=(67, 74, 74), metal=220, gloss=155, height=0.16)
            self.paint("line", (x - 4, y, x + 4, y), color=(29, 33, 33), height=0.01, width=2)

    def maps(self):
        positions = np.arange(TILE_SIZE, dtype=np.float32)
        edge = np.minimum(positions, TILE_SIZE - 1 - positions)
        edge = np.minimum(edge[:, None], edge[None, :])
        fade = np.clip((edge - GUTTER + 1.0) / 16.0, 0.0, 1.0)
        fade = fade * fade * (3.0 - 2.0 * fade)
        color = np.asarray(self.color, dtype=np.float32)
        color = np.asarray(self.base) + (color - np.asarray(self.base)) * fade[:, :, None]
        metal = self.base_metal + (np.asarray(self.metal, dtype=np.float32) - self.base_metal) * fade
        gloss = self.base_gloss + (np.asarray(self.gloss, dtype=np.float32) - self.base_gloss) * fade
        height = np.asarray(self.height, dtype=np.float32) * fade
        dy, dx = np.gradient(height)
        normals = np.stack((-dx * 2.0, dy * 2.0, np.ones_like(height)), axis=2)
        normals /= np.linalg.norm(normals, axis=2, keepdims=True)
        normals[edge < GUTTER] = (0.0, 0.0, 1.0)
        cm = np.empty((TILE_SIZE, TILE_SIZE, 4), dtype=np.uint8)
        cm[:, :, :3] = np.rint(np.clip(color, 0.0, 255.0)).astype(np.uint8)
        cm[:, :, 3] = np.rint(metal).astype(np.uint8)
        ng = np.empty_like(cm)
        ng[:, :, :3] = np.rint((normals * 0.5 + 0.5) * 255.0).astype(np.uint8)
        ng[:, :, 3] = np.rint(gloss).astype(np.uint8)
        extension = np.zeros_like(cm)
        extension[:, :, 0] = encoded_linear_channel(1.0 + (np.asarray(self.ao) - 1.0) * fade)
        extension[:, :, 1] = encoded_linear_channel(np.asarray(self.emission) * fade)
        return cm, ng, extension


def lamp(surface, cyan):
    # Sur les tuiles lumineuses, je garde l'occlusion uniforme. La compression BC7
    # conserve ainsi à zéro les canaux réservés aux salissures et à la peinture.
    lens = (39, 203, 234) if cyan else (255, 115, 24)
    core = (121, 240, 255) if cyan else (255, 192, 64)
    surface.paint("rounded_rectangle", (36, 36, 476, 476), color=(78, 93, 109),
                  metal=210, gloss=160, height=0.13, radius=50)
    surface.paint("rounded_rectangle", (45, 50, 467, 462), color=(14, 21, 30),
                  metal=20, gloss=70, height=-0.12, radius=42)
    surface.paint("rounded_rectangle", (53, 65, 459, 447), color=lens,
                  metal=12, gloss=195, height=0.21, emission=0.65, radius=36)
    surface.paint("rounded_rectangle", (66, 122, 446, 390), color=core,
                  emission=0.9, height=0.28, radius=26)
    for x in range(80, 442, 24):
        surface.paint("line", (x, 97, x, 415), gloss=150, height=0.21, emission=0.7, width=3)


def mission_patch(surface):
    ivory = (241, 238, 226)
    orange = MATERIALS[2][1]
    surface.paint("rounded_rectangle", (35, 35, 477, 477), color=(113, 132, 150),
                  metal=115, gloss=122, height=0.14, radius=34)
    surface.paint("rounded_rectangle", (41, 41, 471, 471), color=surface.base,
                  metal=12, gloss=75, height=0.05, radius=28)
    # L'orbite et le V restent reconnaissables quand la petite signature disparaît au loin.
    surface.paint("ellipse", (193, 69, 319, 195), color=orange, metal=0, gloss=120, height=0.1)
    surface.paint("line", (177, 163, 335, 101), color=surface.base, width=18)
    surface.paint("line", (177, 163, 335, 101), color=(255, 178, 79), width=7)
    surface.paint("polygon", ((76, 110), (140, 110), (256, 247), (372, 110),
                              (436, 110), (276, 302), (236, 302)),
                  color=ivory, metal=0, gloss=105, height=0.12)
    # Lettrage géométrique sur la même grille que le motif de mission.
    letters = (
        ((0, 0), (24, 53), (28, 53), (52, 0)),
        ((50, 0), (4, 0), (4, 53), (50, 53)),
        ((4, 53), (4, 0), (49, 53), (49, 0)),
        ((4, 0), (4, 43), (14, 53), (39, 53), (49, 43), (49, 0)),
        ((50, 0), (10, 0), (3, 7), (3, 20), (10, 27), (42, 27), (49, 34),
         (49, 46), (42, 53), (2, 53)),
    )
    for index, path in enumerate(letters):
        surface.paint("line", [(86 + 72 * index + x, 332 + y) for x, y in path],
                      color=ivory, metal=0, width=12, joint="curve")
    surface.paint("line", (162, 358, 200, 358), color=ivory, metal=0, width=10)
    surface.text("D O N J", 412, 30, (173, 192, 211))
    for x in (93, 333):
        surface.paint("line", (x, 423, x + 86, 423), color=orange, metal=0, width=6)


def telemetry(surface):
    cyan, white = (70, 220, 247), (201, 246, 255)
    orange, muted = (255, 128, 60), (45, 83, 104)
    surface.paint("rounded_rectangle", (38, 38, 474, 474), color=(8, 21, 32),
                  metal=24, gloss=175, height=-0.08, radius=35)
    surface.text("T H E R M A L", 77, 34, white, emission=0.34, x=179)
    for x in range(337, 432, 19):
        surface.paint("rectangle", (x, 79, x + 11, 104), color=cyan, emission=0.45)
    surface.paint("line", (68, 131, 444, 131), color=muted, width=4)
    # J'allonge les cercles verticalement pour compenser le format 1,4:1 de l'écran.
    for i in range(24):
        angle = 130 + i * 11.6
        lit = i < 17
        surface.paint("arc", (67, 169, 240, 411), start=angle, end=angle + 9,
                      color=cyan if lit else muted, emission=0.47 if lit else 0.0, width=14)
    surface.paint("arc", (90, 201, 217, 379), start=129, end=326, color=white, emission=0.32, width=4)
    surface.text("O2", 267, 54, white, emission=0.3, x=153)
    surface.text("FLOW", 394, 23, cyan, emission=0.35, x=153)
    for row, (label, value, tint) in enumerate((("COOL", 7, cyan), ("PWR", 5, orange))):
        y = 172 + 138 * row
        surface.text(label, y, 34, white, emission=0.25, x=355)
        for i in range(9):
            x = 274 + i * 19
            surface.paint("rectangle", (x, y + 49, x + 12, y + 89),
                          color=tint if i < value else muted, emission=0.47 if i < value else 0.0)
    surface.bolts()


def visor(surface):
    # La teinte du traitement réfléchissant suit la hauteur du verre, sans décor figé.
    v, u = np.indices((TILE_SIZE, TILE_SIZE), dtype=np.float32) / (TILE_SIZE - 1)
    side = (2 * u - 1) ** 2
    axis = v + 0.055 * side
    stops = (0.05, 0.18, 0.38, 0.49, 0.56, 0.72, 0.95)
    colors = ((54, 36, 38), (119, 62, 33), (219, 136, 49), (255, 200, 100),
              (235, 152, 49), (169, 76, 20), (72, 31, 23))
    tint = np.stack([np.interp(axis, stops, channel) for channel in zip(*colors)], axis=2)
    tint *= (1.0 - 0.21 * side)[:, :, None]
    surface.color = Image.fromarray(np.rint(tint).astype(np.uint8))


def decorate(surface):
    index = surface.index
    if index in (6, 12):
        lamp(surface, index == 12)
    elif index == 8:
        mission_patch(surface)
    elif index == 9:
        telemetry(surface)
    elif index == 10:
        surface.paint("rounded_rectangle", (34, 34, 478, 478),
                      color=surface.base, metal=0, gloss=75, height=0.05, radius=18)
        surface.paint("polygon", ((256, 56), (444, 354), (68, 354)),
                      color=(255, 126, 40), metal=0, height=0.14)
        surface.paint("polygon", ((256, 109), (390, 324), (122, 324)),
                      color=surface.base, metal=0, height=0.06)
        surface.paint("line", (178, 292, 334, 292), color=(255, 190, 96), width=15)
        for x in (214, 256, 298):
            surface.paint("line", ((x, 269), (x - 8, 243), (x + 8, 220), (x, 195)),
                          color=(255, 190, 96), width=13, joint="curve")
        surface.text("H O T", 377, 70, (242, 235, 215))
    elif index == 11:
        for x in range(38, 478, 30):
            surface.paint("rectangle", (x, 35, x + 19, 477),
                          color=(90, 104, 119), metal=220, gloss=165, height=0.75)
            surface.paint("line", (x + 2, 35, x + 2, 477),
                          color=(147, 161, 174), height=0.82, width=2)
            surface.paint("rectangle", (x + 20, 35, x + 29, 477),
                          color=(19, 24, 31), metal=160, gloss=110, height=-0.25, ao=0.62)
    elif index == 13:
        visor(surface)
    elif index == 14:
        for row, y in enumerate(range(42, 464, 78)):
            for x in range(40, 475, 88):
                skew = 7 if row % 2 else -7
                surface.paint("polygon", ((x + 9, y), (min(478, x + 72), y),
                                           (min(478, x + 72 + skew), y + 52), (x + 9 + skew, y + 52)),
                              color=(34, 40, 47), metal=0, gloss=48, height=0.55)
                surface.paint("line", (x + 20, y + 24, min(474, x + 62), y + 24),
                              color=(18, 22, 27), height=0.24, ao=0.76, width=5)
    elif index == 15:
        y, x = np.indices((TILE_SIZE, TILE_SIZE))
        dark = (x + y) // 92 % 2 == 0
        colors = np.asarray(surface.color).copy()
        colors[dark] = MATERIALS[1][1]
        surface.color = Image.fromarray(colors)
        metals = np.asarray(surface.metal).copy()
        metals[dark] = 45
        surface.metal = Image.fromarray(metals)


def build_atlas():
    arrays = {suffix: np.empty((ATLAS_SIZE, ATLAS_SIZE, 4), dtype=np.uint8)
              for suffix in ("cm", "ng", "add")}
    for index in range(len(MATERIALS)):
        surface = TileSurface(index)
        decorate(surface)
        first_row, first_column = (index // GRID_SIZE) * TILE_SIZE, (index % GRID_SIZE) * TILE_SIZE
        for suffix, pixels in zip(("cm", "ng", "add"), surface.maps()):
            arrays[suffix][first_row:first_row + TILE_SIZE, first_column:first_column + TILE_SIZE] = pixels
    return {suffix: Image.fromarray(pixels) for suffix, pixels in arrays.items()}


def build_textures(output_mod, preview_dir):
    output_mod, preview_dir = Path(output_mod).resolve(), Path(preview_dir).resolve()
    if preview_dir == output_mod or output_mod in preview_dir.parents:
        raise ValueError("Les aperçus PNG doivent être générés hors du dossier Mod.")
    destination = output_mod / TEXTURE_DIRECTORY
    destination.mkdir(parents=True, exist_ok=True)
    preview_dir.mkdir(parents=True, exist_ok=True)
    maps = build_atlas()
    metadata = {
        "resolution": ATLAS_SIZE,
        "grid": GRID_SIZE,
        "tile_size": TILE_SIZE,
        "gutter_pixels": GUTTER,
        "tile_order": "row * 4 + column; row 0 is the top of the image",
        "tile_uv_range": [0.04, 0.96],
        "channel_source": CHANNEL_SOURCE,
        "paint_mask": 0,
        "materials": [{"index": i, "name": name, "rgb": rgb, "metalness": metal, "gloss": gloss}
                      for i, (name, rgb, metal, gloss) in enumerate(MATERIALS)],
        "assets": [],
    }
    with tempfile.TemporaryDirectory(prefix="venus-suit-textures-", dir=destination.parent) as staging:
        for suffix, kind in (("cm", "color"), ("ng", "normal"), ("add", "extension")):
            name = "Suit_" + suffix
            path = Path(staging) / (name + ".dds")
            _ASSETS.save_bc7_mipmaps(maps[suffix], path, kind)
            maps[suffix].save(preview_dir / (name + ".png"), compress_level=9)
            data = path.read_bytes()
            metadata["assets"].append({
                "path": str(TEXTURE_DIRECTORY / path.name),
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "format": "BC7_UNORM" if suffix == "ng" else "BC7_UNORM_SRGB",
                "mip_count": 12,
            })
        for entry in metadata["assets"]:
            name = Path(entry["path"]).name
            os.replace(Path(staging) / name, destination / name)
    maps["cm"].convert("RGB").save(preview_dir / "Suit_albedo.png", compress_level=9)
    maps["cm"].getchannel("A").save(preview_dir / "Suit_metallic.png", compress_level=9)
    Image.fromarray(255 - np.asarray(maps["ng"].getchannel("A"))).save(
        preview_dir / "Suit_roughness.png", compress_level=9)
    maps["ng"].convert("RGB").save(preview_dir / "Suit_normal.png", compress_level=9)
    maps["add"].getchannel("G").save(preview_dir / "Suit_emission.png", compress_level=9)
    maps["add"].getchannel("R").save(preview_dir / "Suit_ao.png", compress_level=9)
    (preview_dir / "Suit_atlas.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-mod", type=Path, default=ROOT / "Mod")
    parser.add_argument("--preview-dir", type=Path, required=True)
    arguments = parser.parse_args()
    print(json.dumps(build_textures(arguments.output_mod, arguments.preview_dir), indent=2))


if __name__ == "__main__":
    main()
