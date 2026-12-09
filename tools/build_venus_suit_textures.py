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
    ("CeramicIvory", (183, 167, 133), 0, 80),
    ("Graphite", (38, 42, 45), 110, 90),
    ("Ochre", (188, 119, 38), 120, 120),
    ("BronzeVisor", (37, 34, 25), 230, 210),
    ("Bellows", (30, 30, 27), 0, 65),
    ("Steel", (117, 126, 126), 220, 170),
    ("AmberLamp", (224, 149, 48), 16, 195),
    ("CeramicLight", (211, 199, 170), 0, 86),
    ("Nameplate", (38, 42, 45), 110, 90),
    ("Controls", (25, 32, 34), 100, 105),
    ("HeatWarning", (188, 119, 38), 0, 80),
    ("Radiator", (38, 42, 45), 220, 150),
    ("CyanLamp", (66, 173, 191), 12, 190),
    ("BronzeGradient", (37, 34, 25), 230, 210),
    ("Sole", (27, 29, 28), 0, 45),
    ("HazardStripe", (188, 119, 38), 120, 100),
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
        variation = grain * 1.2 + broad * 0.75
        if index in (3, 13):
            variation *= 0.22
        colors = np.clip(np.asarray(self.base)[None, None, :] + variation[:, :, None], 0.0, 255.0)
        self.color = Image.fromarray(np.rint(colors).astype(np.uint8))
        self.metal = Image.new("L", (TILE_SIZE, TILE_SIZE), self.base_metal)
        self.gloss = Image.fromarray(np.rint(np.clip(self.base_gloss + grain * 1.1, 0.0, 255.0)).astype(np.uint8))
        self.height = Image.fromarray((grain * (0.002 if index in (3, 13) else 0.013)).astype(np.float32))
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

    def text(self, label, y, size, color, metal=0, emission=None):
        font = ImageFont.load_default(size=size)
        options = {"font": font, "anchor": "mt", "spacing": 0}
        for field, value in (("color", color), ("metal", metal), ("emission", emission)):
            if value is not None:
                ImageDraw.Draw(getattr(self, field)).text((TILE_SIZE // 2, y), label, fill=value, **options)

    def bolts(self):
        for x, y in ((55, 55), (457, 55), (55, 457), (457, 457)):
            self.paint("ellipse", (x - 9, y - 9, x + 9, y + 9),
                       color=(67, 74, 74), metal=220, gloss=155, height=0.16, ao=0.9)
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
    color = (66, 173, 191) if cyan else (224, 149, 48)
    surface.paint("rounded_rectangle", (35, 35, 477, 477), color=(33, 38, 39),
                  metal=180, gloss=130, height=0.18, radius=65)
    surface.paint("rounded_rectangle", (64, 64, 448, 448), color=(18, 24, 24),
                  metal=20, gloss=70, height=-0.12, ao=0.82, radius=48)
    surface.paint("rounded_rectangle", (78, 78, 434, 434), color=color,
                  metal=12, gloss=195, height=0.35, emission=0.8, radius=40)
    for coordinate in range(98, 426, 18):
        surface.paint("line", (coordinate, 98, coordinate, 414),
                      gloss=172, height=0.29, emission=0.62, width=2)
    surface.paint("rounded_rectangle", (118, 144, 394, 368), color=tuple(min(255, v + 18) for v in color),
                  emission=0.9, height=0.38, radius=30)


def decorate(surface):
    index = surface.index
    if index == 4:
        for y in range(40, 480, 36):
            surface.paint("rounded_rectangle", (34, y, 478, y + 23),
                          color=(34, 35, 31), gloss=68, height=0.64, radius=8)
            surface.paint("line", (42, y + 27, 470, y + 27),
                          color=(23, 24, 22), gloss=48, height=-0.22, ao=0.8, width=5)
    elif index == 5:
        for y in range(34, 480, 4):
            surface.paint("line", (34, y, 478, y), color=(114, 123, 123), height=-0.015, width=1)
    elif index in (6, 12):
        lamp(surface, index == 12)
    elif index == 8:
        surface.paint("rounded_rectangle", (34, 34, 478, 478),
                      color=(27, 32, 34), metal=75, gloss=95, height=0.15, radius=18)
        surface.paint("line", (85, 112, 427, 112), color=(188, 119, 38), metal=0, width=7)
        surface.text("VENUS-R", 153, 72, (213, 201, 168))
        surface.text("DONJ", 268, 56, (183, 167, 133))
        surface.text("SURFACE OPERATIONS", 379, 25, (166, 162, 146))
        surface.bolts()
    elif index == 9:
        surface.paint("rounded_rectangle", (34, 34, 478, 478),
                      color=(19, 26, 28), metal=40, gloss=115, height=-0.08, radius=24)
        surface.text("THERMAL", 80, 46, (178, 191, 188))
        surface.text("ACTIVE COOLING", 146, 32, (66, 173, 191), emission=0.22)
        surface.paint("line", (78, 205, 434, 205), color=(62, 76, 77), metal=150, width=3)
        for x in (132, 256, 380):
            surface.paint("ellipse", (x - 36, 250, x + 36, 322),
                          color=(47, 59, 61), metal=150, gloss=140, height=0.22)
            surface.paint("ellipse", (x - 15, 271, x + 15, 301),
                          color=(66, 173, 191), metal=0, gloss=180, height=0.25, emission=0.32)
        surface.text("COOLANT  /  POWER", 381, 27, (169, 178, 174))
        surface.bolts()
    elif index == 10:
        surface.paint("rounded_rectangle", (34, 34, 478, 478),
                      color=(40, 41, 35), metal=0, gloss=75, height=0.05, radius=18)
        surface.paint("polygon", ((256, 70), (421, 333), (91, 333)),
                      color=(188, 119, 38), metal=0, height=0.06)
        surface.paint("polygon", ((256, 98), (391, 317), (121, 317)),
                      color=(37, 39, 34), metal=0, height=0.06)
        surface.paint("line", (186, 281, 326, 281), color=(211, 181, 108), width=7)
        for x in (211, 256, 301):
            surface.paint("line", ((x, 263), (x - 9, 241), (x + 9, 218), (x, 195)),
                          color=(211, 181, 108), width=7)
        surface.text("HOT", 367, 64, (213, 181, 108))
    elif index == 11:
        for x in range(38, 478, 30):
            surface.paint("rectangle", (x, 35, x + 19, 477),
                          color=(101, 109, 108), metal=220, gloss=165, height=0.75)
            surface.paint("line", (x + 2, 35, x + 2, 477),
                          color=(117, 126, 126), height=0.82, width=2)
            surface.paint("rectangle", (x + 20, 35, x + 29, 477),
                          color=(29, 33, 33), metal=160, gloss=110, height=-0.25, ao=0.62)
    elif index in (3, 13):
        colors = np.asarray(surface.color, dtype=np.float32).copy()
        axis = np.linspace(0.0, 1.0, TILE_SIZE, dtype=np.float32)[:, None]
        blend = 0.35 + 0.65 * np.sin(axis * np.pi * 0.8) ** 2
        tint = np.array((15.0, 8.0, -1.0)) if index == 13 else np.array((4.0, 3.0, 1.0))
        colors += (blend - 0.5)[:, :, None] * tint
        surface.color = Image.fromarray(np.rint(np.clip(colors, 0.0, 255.0)).astype(np.uint8))
    elif index == 14:
        for row, y in enumerate(range(42, 464, 78)):
            for x in range(40, 475, 88):
                skew = 7 if row % 2 else -7
                surface.paint("polygon", ((x + 9, y), (min(478, x + 72), y),
                                           (min(478, x + 72 + skew), y + 52), (x + 9 + skew, y + 52)),
                              color=(38, 41, 38), metal=0, gloss=48, height=0.55)
                surface.paint("line", (x + 20, y + 24, min(474, x + 62), y + 24),
                              color=(25, 29, 27), height=0.24, ao=0.76, width=5)
    elif index == 15:
        y, x = np.indices((TILE_SIZE, TILE_SIZE))
        dark = (x + y) // 64 % 2 == 0
        colors = np.asarray(surface.color).copy()
        colors[dark] = (35, 39, 38)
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
