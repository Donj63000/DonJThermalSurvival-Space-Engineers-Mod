from pathlib import Path

import numpy as np
from PIL import Image

if __package__:
    from .build_venus_assets import periodic_surface_noise, save_bc7_mipmaps
else:
    from build_venus_assets import periodic_surface_noise, save_bc7_mipmaps


def volcanic_albedo(basalt):
    size = basalt.width
    if size != basalt.height or size < 32 or size & (size - 1):
        raise ValueError("Texture basaltique carrée et de taille puissance de deux requise.")
    pixels = np.array(basalt.convert("RGBA"))
    rng = np.random.default_rng(20261215)
    undulations = periodic_surface_noise(size, 5, rng)
    fractures = periodic_surface_noise(size, 27, rng)
    axis = np.arange(size, dtype=np.float64) / size
    phase = 2.0 * np.pi * (axis[:, None] * 11 + axis[None, :] * 3 + undulations * 1.6 + fractures * 0.12)
    bands = np.cos(phase) * 0.065 + np.cos(phase * 3.0) * 0.035
    shading = 1.0 + bands + undulations * 0.23 + fractures * 0.08
    for channel, factor in enumerate((0.66, 0.68, 0.74)):
        tone = pixels[:, :, channel] * factor * shading
        pixels[:, :, channel] = np.rint(np.clip(tone, 12.0, 160.0)).astype(np.uint8)
    pixels[:, :, 3] = 0
    return Image.fromarray(pixels)


def build_volcanic_surface(source, directory):
    directory = Path(directory)
    with Image.open(source) as basalt:
        if basalt.size != (2048, 2048):
            raise ValueError("La carte de couleur du basalte doit mesurer 2048 × 2048 pixels.")
        albedo = volcanic_albedo(basalt)
    directory.mkdir(parents=True, exist_ok=True)
    save_bc7_mipmaps(albedo, directory / "Volcanic_cm.dds", "color")


if __name__ == "__main__":
    textures = Path(__file__).resolve().parents[1] / "Mod" / "Textures"
    build_volcanic_surface(textures / "DonJVenus/Surface/Basalt_cm.dds",
                           textures / "DonJVenusRelief/Surface")
