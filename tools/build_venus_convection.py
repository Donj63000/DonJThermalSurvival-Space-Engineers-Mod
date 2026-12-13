from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

if __package__:
    from .build_venus_assets import save_bc7_mipmaps, save_dds_mipmaps
    from .venus_suit_mwm import write_shield_mwm
else:
    from build_venus_assets import save_bc7_mipmaps, save_dds_mipmaps
    from venus_suit_mwm import write_shield_mwm


def premultiplied_mask(alpha):
    encoded = np.where(alpha > 0.0031308, 1.055 * alpha ** (1.0 / 2.4) - 0.055, 12.92 * alpha)
    rgba = np.stack((encoded, encoded, encoded, alpha), axis=2)
    return Image.fromarray(np.rint(rgba * 255.0).astype(np.uint8))


def thermal_veil():
    x, y = np.meshgrid(np.linspace(-1.0, 1.0, 256), np.linspace(-1.0, 1.0, 128))
    warp = x + 0.07 * np.sin(6.0 * y + x * 2.0) + 0.035 * np.sin(13.0 * y - x)
    ridges = np.sin(warp * 17.0 + 3.0 * np.sin(warp * 3.0 + y)) ** 4
    curls = np.cos(9.0 * warp - 3.0 * y + np.sin(y * 7.0)) ** 2
    taper = (1.0 - x * x) ** 2 * (1.0 - y * y) ** 2
    alpha = np.clip(taper * (0.09 + 0.63 * ridges + 0.28 * curls), 0.0, 1.0)
    return premultiplied_mask(alpha)


def turbulence(seed, shape, scales):
    # La trame se raccorde sur les deux axes pour que le défilement UV ne saute pas.
    rng = np.random.default_rng(seed)
    result = np.zeros(shape)
    for vertical, horizontal, weight in scales:
        octave = ndimage.gaussian_filter(rng.standard_normal(shape), (vertical, horizontal), mode="wrap")
        result += weight * (octave - octave.mean()) / octave.std()
    return result


def ripples():
    y, x = np.mgrid[-1:1:128j, -1:1:512j]
    bend = turbulence(44, x.shape, [(13, 30, 0.10), (6, 12, 0.045), (3, 5, 0.02)])
    bands = np.sin((y + bend) * 19.0 + 1.3 * np.sin(y * 4.0)) ** 6
    breakup = turbulence(45, x.shape, [(15, 20, 0.28), (4, 9, 0.17)])
    alpha = bands * (1.0 - x * x) ** 2 * (1.0 - y * y) ** 2 * np.clip(0.65 + breakup, 0.0, 1.0)
    return premultiplied_mask(alpha)


def plume():
    y, x = np.mgrid[1:0:256j, -1:1:256j]
    eddies = turbulence(55, x.shape, [(24, 19, 0.26), (10, 8, 0.13), (4, 3, 0.055), (2, 1, 0.022)])
    width = 0.18 + y * 0.62
    r = (x + 0.16 * np.sin(7 * y + eddies) + eddies * 0.17) / width
    alpha = np.exp(-2.2 * r * r) * (4 * y * (1 - y)) ** 2 * (1 - x * x) ** 2
    return premultiplied_mask(np.clip(alpha * (0.76 + eddies), 0.0, 1.0))


def vapor(seed):
    # Je creuse les bords avec trois échelles de turbulence. Le centre dense
    # diffuse la lumière, les volutes périphériques disparaissent progressivement.
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    billow = turbulence(seed, x.shape, [(19, 24, 0.17), (8, 11, 0.10), (4, 5, 0.058), (1.5, 2, 0.028)])
    swirl = turbulence(seed + 1, x.shape, [(23, 16, 0.18), (6, 9, 0.08)])
    distance = (x + 0.43 * swirl) ** 2 + (y + 0.33 * billow) ** 2
    density = np.clip(0.82 - 1.07 * distance + billow + 0.08 * np.sin(12 * (x + swirl)), 0, 1)
    edge = np.clip((1 - x * x) * (1 - y * y), 0, 1) ** 2
    return premultiplied_mask(0.82 * density * edge)


def refraction_normals():
    # U monte le long du voile, V traverse le panache. Les bords restent presque plans.
    y, x = np.mgrid[-1:1:256j, 0:1:128j]
    slope = turbulence(479, x.shape, [(21, 12, 0.13), (8, 5, 0.08), (4, 2, 0.04)])
    swirl = turbulence(482, x.shape, [(13, 8, 0.058), (4, 3, 0.045)])
    fade = (1 - y ** 2) ** 2
    normal = np.stack((slope * fade, swirl * fade, np.ones_like(x)), axis=2)
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    rgba = np.dstack((0.5 + 0.5 * normal, np.ones_like(x)))
    return Image.fromarray(np.rint(255.0 * rgba).astype(np.uint8))


def refraction_mesh(path):
    # Le contour irrégulier évite de découper un rectangle dans la silhouette des pierres.
    angle = np.linspace(0.0, np.pi * 2.0, 24, endpoint=False)
    x = np.r_[0, 2.35 * np.cos(angle) * (1.0 + 0.03 * np.sin(7.0 * angle))]
    y = np.r_[0, 0.43 * np.sin(angle) * (1.0 + 0.13 * np.sin(5.0 * angle))]
    vertices = np.stack((x, y, np.zeros_like(x)), axis=1)
    uv = np.stack((0.5 - y, 0.5 + x / 5.0), axis=1)
    triangles = [[0, 1 + i, 1 + (i + 1) % len(angle)] for i in range(len(angle))]
    return write_shield_mwm(path, vertices, uv, triangles, "DonJVenusRefraction")


def build(mod):
    directory = mod / "Textures/DonJVenusConvection"
    directory.mkdir(parents=True, exist_ok=True)
    save_dds_mipmaps(vapor(117), directory / "Vapor_ca.dds")
    save_dds_mipmaps(vapor(331), directory / "Mist_ca.dds")
    save_dds_mipmaps(thermal_veil(), directory / "ThermalVeil_ca.dds")
    save_dds_mipmaps(ripples(), directory / "Ripples_ca.dds")
    save_dds_mipmaps(plume(), directory / "MineralPlume_ca.dds")
    save_dds_mipmaps(Image.new("RGBA", (16, 16), (0, 0, 0, 0)), directory / "Heat_alphamask.dds")
    save_bc7_mipmaps(refraction_normals(), directory / "Heat_ng.dds", "normal")
    refraction_mesh(mod / "Models/DonJVenusConvection/Refraction.mwm")


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1] / "Mod")
