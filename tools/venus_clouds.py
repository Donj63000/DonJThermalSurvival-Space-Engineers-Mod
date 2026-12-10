from pathlib import Path
from typing import NamedTuple

import numpy as np
from PIL import Image
from scipy import ndimage

if __package__:
    from .build_venus_assets import save_dds_mipmaps
else:
    from build_venus_assets import save_dds_mipmaps


class Layer(NamedTuple):
    name: str
    seed: int
    color: tuple
    opacity: int
    contrast: int
    cells: int
    shear: float


LAYERS = (
    Layer("Deck", 48193, (206, 179, 126), 246, 8, 14, 0.11),
    Layer("Veil", 57861, (223, 203, 161), 222, 22, 10, 0.22),
    Layer("Cirrus", 70927, (237, 228, 201), 187, 36, 6, 0.38),
)


def cloud_field(layer, width=2048, height=1024):
    random = np.random.default_rng(layer.seed)
    x, y = np.meshgrid(np.linspace(0.0, 1.0, width), np.linspace(0.0, 1.0, height))
    latitude = np.pi * (0.5 - y)
    pole = np.abs(latitude)

    def sample(rows, columns, u, v):
        grid = random.standard_normal((rows, columns))
        return ndimage.map_coordinates(grid, (v * rows, u * columns), mode="grid-wrap", order=3)

    curl = sample(7, 11, x, y)
    shear = layer.shear * np.sin(latitude) ** 2
    u = x + shear + 0.032 * curl + 0.006 * sample(18, 24, x + shear, y)
    v = y + 0.012 * sample(9, 13, x + shear, y) + 0.003 * sample(31, 40, u, y)
    field = np.zeros_like(x)
    for octave in range(6):
        rows = layer.cells * 2 ** octave
        structure = sample(rows, 2 * rows, u, v)
        field += (0.59 ** octave) * structure
    streamers = sample(41, 17, u, v + 0.015 * curl)
    mid_latitudes = np.sin(2.0 * latitude) ** 2
    field += 0.65 * mid_latitudes * streamers
    cap = np.clip((pole - np.deg2rad(60)) / np.deg2rad(27), 0.0, 1.0)
    cap = cap * cap * (3.0 - 2.0 * cap)
    collar = np.exp(-((pole - np.deg2rad(67)) / 0.088) ** 2)
    field = np.tanh(field * 0.57 - 0.38 * collar) * (1.0 - cap) + 0.46 * cap
    field[:, -1] = field[:, 0]
    return field


def build_clouds(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for layer in LAYERS:
        field = cloud_field(layer)
        rgba = np.zeros((*field.shape, 4), dtype=np.uint8)
        for channel, center in enumerate(layer.color):
            rgba[:, :, channel] = np.rint(center + 14.0 * field)
        save_dds_mipmaps(Image.fromarray(rgba), directory / (layer.name + "_cm.dds"))
        density = np.rint(layer.opacity + layer.contrast * field).astype(np.uint8)
        rgba[:, :, :3] = density[:, :, None]
        rgba[:, :, 3] = 255
        save_dds_mipmaps(Image.fromarray(rgba), directory / (layer.name + "_alphamask.dds"))
        rgba[:, :, :] = (128, 128, 255, 0)
        save_dds_mipmaps(Image.fromarray(rgba), directory / (layer.name + "_ng.dds"))


if __name__ == "__main__":
    build_clouds(Path(__file__).resolve().parents[1] / "Mod/Textures/DonJVenusRelief/Clouds")
