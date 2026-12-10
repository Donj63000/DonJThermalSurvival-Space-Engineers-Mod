from pathlib import Path

import numpy as np
from PIL import Image

if __package__:
    from .build_venus_assets import save_dds_mipmaps
else:
    from build_venus_assets import save_dds_mipmaps


def thermal_veil():
    x, y = np.meshgrid(np.linspace(-1.0, 1.0, 256), np.linspace(-1.0, 1.0, 128))
    warp = x + 0.07 * np.sin(6.0 * y + x * 2.0) + 0.035 * np.sin(13.0 * y - x)
    ridges = np.sin(warp * 17.0 + 3.0 * np.sin(warp * 3.0 + y)) ** 4
    curls = np.cos(9.0 * warp - 3.0 * y + np.sin(y * 7.0)) ** 2
    taper = (1.0 - x * x) ** 2 * (1.0 - y * y) ** 2
    alpha = np.clip(taper * (0.09 + 0.63 * ridges + 0.28 * curls), 0.0, 1.0)
    encoded = np.where(alpha > 0.0031308, 1.055 * alpha ** (1.0 / 2.4) - 0.055, 12.92 * alpha)
    rgba = np.stack((encoded, encoded, encoded, alpha), axis=2)
    return Image.fromarray(np.rint(rgba * 255.0).astype(np.uint8))


if __name__ == "__main__":
    directory = Path(__file__).resolve().parents[1] / "Mod/Textures/DonJVenusConvection"
    directory.mkdir(parents=True, exist_ok=True)
    save_dds_mipmaps(thermal_veil(), directory / "ThermalVeil_ca.dds")
