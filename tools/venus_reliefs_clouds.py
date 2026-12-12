"""Reconstruit les trois nappes de Venus sans réécrire celles des anciens mondes."""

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
    cream: tuple
    contrast: float
    opacity: int
    shear: float


LAYERS = (
    Layer("Deck", 8509, (220, 199, 144), 10.0, 249, 0.12),
    Layer("Veil", 23143, (230, 219, 176), 11.0, 246, 0.23),
    Layer("Cirrus", 49117, (242, 233, 202), 12.0, 243, 0.38),
)


def cloud_fields(layer, width=4096, height=2048):
    """Je distingue les structures de la planète du grain optique répété par le jeu."""
    random = np.random.default_rng(layer.seed)
    u, v = np.meshgrid(np.linspace(0, 1, width, dtype=np.float32),
                       np.linspace(0, 1, height, dtype=np.float32))

    def noise(rows, columns, x, y):
        samples = random.standard_normal((rows, columns), dtype=np.float32)
        return ndimage.map_coordinates(samples, (y * rows, x * columns), mode="grid-wrap", order=3)

    latitude = np.pi * (0.5 - v)
    pole = np.abs(latitude)
    # Les cellules de l'équateur s'étirent en filaments et s'enroulent vers les pôles.
    mid = np.sin(2.0 * latitude) ** 2
    cap = np.clip((pole - np.deg2rad(63.0)) / np.deg2rad(24.0), 0.0, 1.0)
    cap = cap * cap * (3.0 - 2.0 * cap)
    drift = u + layer.shear * np.sin(latitude) ** 2 + 0.48 * cap
    curl = noise(10, 16, drift, v)
    x = drift + 0.021 * curl + 0.004 * noise(32, 54, drift, v)
    y = v + 0.008 * noise(12, 14, drift, v) + 0.002 * noise(42, 48, x, v)
    cells = noise(16, 32, x, y)
    strands = noise(74, 16, x, y)
    for octave in range(1, 6):
        scale = 2 ** octave
        cells += (0.58 ** octave) * noise(16 * scale, 32 * scale, x, y)
        strands += (0.53 ** octave) * noise(74 * scale, 16 * scale, x, y)

    # Le Y équatorial et le collier polaire observés en UV restent discrets en lumière visible.
    wave = np.cos(2.0 * np.pi * (x - 0.16 * np.abs(np.sin(2.0 * latitude))))
    collar = np.exp(-((pole - np.deg2rad(67.0)) / 0.085) ** 2)
    field = (1.0 - mid) * cells + mid * strands + 0.36 * wave - 0.46 * collar
    field = (1.0 - cap) * np.tanh(0.65 * field) + 0.38 * cap
    field[:, -1] = field[:, 0]

    # Clouds.hlsl lit la couleur à UV et l'opacité à 2 × UV. Un masque géographique
    # dupliquerait les pôles à l'équateur. Je le réserve au grain périodique.
    grain = noise(86, 108, u, v) + 0.47 * noise(208, 352, u, v)
    grain = np.tanh(grain) * np.clip(np.sin(np.pi * v) ** 2 * 64.0, 0.0, 1.0)
    grain[:, -1] = grain[:, 0]
    grain[-1] = grain[0]
    return field, grain


def build_clouds(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for layer in LAYERS:
        field, grain = cloud_fields(layer)
        rgba = np.zeros((*field.shape, 4), dtype=np.uint8)
        for channel, center in enumerate(layer.cream):
            rgba[:, :, channel] = np.rint(center + layer.contrast * field)
        save_dds_mipmaps(Image.fromarray(rgba), directory / (layer.name + "_cm.dds"))
        rgba[:, :, :3] = np.rint(layer.opacity + 6.0 * grain)[:, :, None]
        rgba[:, :, 3] = 255
        save_dds_mipmaps(Image.fromarray(rgba), directory / (layer.name + "_alphamask.dds"))
        rgba[:, :, :] = (128, 128, 255, 0)
        save_dds_mipmaps(Image.fromarray(rgba), directory / (layer.name + "_ng.dds"))
        print("Nappe nuageuse générée : " + layer.name, flush=True)


if __name__ == "__main__":
    build_clouds(Path(__file__).resolve().parents[1] / "Mod/Textures/DonJVenusReliefs/Clouds")
