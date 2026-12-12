"""Reconstitution procédurale des huit sols de Vénus pour Space Engineers."""

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image
from scipy import ndimage

if __package__:
    from .build_venus_assets import fracture_field, periodic_surface_noise, save_bc7_mipmaps, sha256_file
else:
    from build_venus_assets import fracture_field, periodic_surface_noise, save_bc7_mipmaps, sha256_file


@dataclass(frozen=True)
class Rock:
    seed: int
    meters: float
    color: tuple[int, int, int]
    gloss: float
    slabs: int
    thickness: float
    exposure: float


# Je règle la teinte sous lumière blanche. Le ciel et la brume se chargent du
# jaune de la scène, y compris sur les surfaces éclairées sous un angle rasant.
ROCKS = {
    "Basalt": Rock(20261210, 8, (89, 84, 76), 43, 61, 0.058, 0.40),
    "Regolith": Rock(20261211, 4, (89, 81, 71), 25, 117, 0.017, -0.22),
    "Highlands": Rock(20261212, 8, (110, 106, 98), 52, 94, 0.083, 0.57),
    "LavaFlow": Rock(20261215, 12, (62, 59, 57), 56, 88, 0.040, 0.22),
    "Talus": Rock(20261216, 3.2, (85, 79, 71), 32, 262, 0.080, 0.30),
    "Tessera": Rock(20261217, 13.5, (102, 97, 88), 46, 118, 0.128, 0.68),
    "Caldera": Rock(20261218, 4.5, (77, 70, 63), 29, 152, 0.040, 0.37),
    "Scarp": Rock(20261219, 16, (99, 92, 82), 39, 139, 0.116, 0.76),
}
BASE = ("Basalt", "Regolith", "Highlands")
CHANNELS = {"cm": "color", "ng": "normal", "add": "extension"}

# Je réserve deux triplets aux grandes distances. Chaque famille retrouve
# la luminosité de ses sols de près, sans agrandir les graviers à l'horizon.
DISTANT = {
    "Plains": Rock(240316, 64, (78, 72, 65), 34, 96, 0.085, 0.0),
    "Ridges": Rock(240317, 96, (104, 97, 88), 39, 153, 0.26, 0.0),
}


def smooth(value):
    t = np.clip(value, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def strata(phase):
    # Une marche abrupte et un versant plus doux font ressortir les bancs
    # sous un éclairage rasant, sans ombre directionnelle peinte sur le sol.
    t = phase % 1.0
    return smooth(t / 0.17) * smooth((1.0 - t) / 0.83)


def geology(name, broad, warp, medium, fine):
    """Je plisse ou fracture le substrat en plus des cassures des dalles."""
    axis = np.arange(len(broad), dtype=np.float32) / len(broad)
    x, y = axis[None, :], axis[:, None]
    # Je laisse des bancs disparaître sous d'autres. Le masque traverse
    # les bords de la tuile et casse les alignements trop réguliers.
    outcrop = smooth(0.52 + 1.3 * warp + 0.68 * medium + 0.18 * fine)
    # Des fréquences entières et des déformations périodiques gardent le raccord.
    if name == "Basalt":
        # Des lamines tronquées sous les dalles affleurent dans les joints.
        layer = strata(2 * x + 17 * y + 0.80 * broad + 0.24 * medium) * outcrop
        return 0.009 * layer, 0.05 * layer
    if name == "Regolith":
        ripples = np.cos(2 * np.pi * (36 * x - 8 * y + 1.33 * warp + 0.4 * medium))
        ripples *= smooth(-broad * 1.5) * (1.0 - outcrop)
        return 0.0013 * ripples, 0.035 * ripples
    if name == "Highlands":
        beds = strata(5 * x + 8 * y + 1.67 * broad + 0.36 * medium) * (0.32 + 0.68 * outcrop)
        vein = np.exp(-np.abs(medium + 0.24 * warp + 0.13 * fine) * 18) * outcrop
        return 0.055 * beds - 0.005 * vein, 0.08 * beds + 0.21 * vein
    if name == "LavaFlow":
        # Les cordes de lave figée se resserrent au bord des lobes.
        front = 4 * x + 10 * y + 2.4 * broad + 0.65 * warp + 0.12 * medium
        lobe = strata(front) * (0.44 + 0.56 * outcrop)
        cord = strata(4 * front + 1.8 * warp + 0.16 * medium) * smooth(2.0 * lobe - 0.1)
        return 0.075 * lobe + 0.025 * cord, 0.14 * lobe + 0.09 * cord
    if name == "Talus":
        chips = smooth((medium + 0.5 * fine - 0.05) * 2.3) * (1.0 - 0.45 * outcrop)
        return 0.024 * chips, 0.16 * chips
    if name == "Tessera":
        # Deux familles de failles s'entrecoupent sur les plateaux tectoniques.
        fold = strata(12 * x - 5 * y + 1.20 * broad + 0.25 * medium) * (0.38 + 0.62 * outcrop)
        cross = strata(6 * x + 17 * y + 0.70 * warp + 0.27 * fold + 0.16 * medium) * (1.0 - 0.68 * outcrop)
        return 0.120 * fold + 0.076 * cross, 0.13 * fold + 0.08 * cross
    if name == "Caldera":
        # Les poches de gaz laissent des cavités de taille irrégulière.
        pits = smooth((fine + 0.54 * medium - 0.36) * 3.4) * (0.35 + 0.65 * outcrop)
        cinders = smooth(1.4 * (warp + 0.10))
        return 0.017 * cinders - 0.022 * pits, 0.12 * cinders - 0.31 * pits
    # Les escarpements exposent les tranches de coulées superposées.
    beds = 2 * x + 23 * y + 0.8 * broad + 0.18 * medium
    ledge = strata(beds) * (0.41 + 0.59 * outcrop)
    flake = strata(3 * beds + warp) * smooth(0.65 - medium) * outcrop
    return 0.115 * ledge + 0.038 * flake, 0.18 * ledge + 0.09 * flake


def distant_maps(name, rock, rng, broad, warp, medium, fine, grit):
    # Dans les plaines, des nappes de lave se recouvrent en lobes. Sur les
    # reliefs, les rides se recoupent par endroits et s'effacent ailleurs.
    size = len(broad)
    axis = np.arange(size, dtype=np.float32) / size
    x, y = axis[None, :], axis[:, None]
    cover = smooth(0.55 + warp + 0.46 * medium)
    if name == "Plains":
        flow = 1.6 * broad + 0.58 * warp + 0.13 * medium + 0.033 * fine
        edge = strata(2 * x + 3 * y + flow)
        beds = edge * cover + strata(3 * x - 2 * y + 0.73 * flow) * (1.0 - cover)
    else:
        folds = strata(4 * x - 11 * y + 1.7 * broad + 0.5 * warp + 0.1 * medium)
        faults = strata(9 * x + 3 * y + broad + 0.41 * medium + 0.31 * folds)
        beds = folds * (0.3 + 0.7 * cover) + faults * (0.85 - 0.7 * cover)
    gap, _ = fracture_field(size, rock.slabs, rng, medium + fine, warp + 0.6 * fine, rock.meters)
    crevice = np.exp(-gap / rock.thickness) * smooth(medium + 0.45 * warp + 0.47)
    # J'atténue les contrastes locaux, y compris l'occlusion et le brillant
    # des fissures qui deviennent trop fines pour être visibles en survol.
    height = rock.thickness * (1.7 * beds + 0.57 * medium + 0.22 * fine + 0.06 * grit - 0.29 * crevice)
    tone = 0.08 + 0.12 * (beds - 0.5) + 0.08 * broad + 0.10 * medium + 0.07 * fine + 0.04 * grit
    return pack_surface(rock, height, tone - 0.12 * crevice, 0.48 * broad + 0.22 * warp,
                        rock.gloss + 7 * medium - 6 * crevice, 0.58 * crevice)


def surface_maps(name, size=2048):
    rock = ROCKS.get(name) or DISTANT.get(name)
    if rock is None or not isinstance(size, int) or size < 8 or size & (size - 1):
        raise ValueError("Matériau ou résolution de surface invalide.")
    rng = np.random.default_rng(rock.seed)

    def noise(grid):
        return periodic_surface_noise(size, min(grid, size), rng)

    broad, warp, medium = noise(5), noise(11), noise(33)
    fine, grit = noise(107), noise(318)
    if name in DISTANT:
        return distant_maps(name, rock, rng, broad, warp, medium, fine, grit)
    grain = rng.standard_normal((size, size), dtype=np.float32)
    grain = ndimage.gaussian_filter(grain, sigma=0.56, mode="wrap")
    height, tone = geology(name, broad, warp, medium, fine)

    # Je laisse la poussière remonter sur certaines dalles et en couvrir
    # d'autres. La limite suit les irrégularités des éclats et des grains.
    gap, cells = fracture_field(size, rock.slabs, rng, medium + 0.25 * fine,
                                warp + 0.19 * fine + 0.07 * grit, rock.meters)
    lift = rng.uniform(0.50, 1.55, rock.slabs).astype(np.float32)[cells]
    width = rock.thickness * (1.0 + 0.41 * medium + 0.13 * grit)
    bevel = smooth(gap / width)
    shoulder = smooth((gap / width - 0.80) * 2.9)
    burial = 0.81 * broad + 0.45 * warp + 0.31 * medium + 0.18 * fine + 0.10 * grit
    exposed = smooth((rock.exposure + burial + 0.50 * (lift - 1.0)) * 1.7)
    if name in ("LavaFlow", "Caldera"):
        # La croûte ne se débite qu'en plaques isolées sur les coulées.
        exposed *= smooth(0.43 + 0.9 * warp + 0.55 * medium)
    slab = exposed * (0.73 * bevel + 0.27 * shoulder)
    if name == "Basalt":
        # Les dalles débitées en feuillets laissent des terrasses sur leur
        # bord. Je varie leur retrait et leur hauteur le long des joints.
        terrace = smooth((gap / width + 0.21 * fine - 1.08) * 3.2)
        slab = 0.68 * slab + 0.32 * exposed * terrace
        del terrace
    elif name == "Talus":
        # Les blocs d'un talus ont des coins cassés et émergent du lit de gravier.
        slab *= 0.35 + 0.65 * smooth(gap / 0.13)
    height *= 0.56 + 0.44 * slab
    height += rock.thickness * lift * slab
    tone += slab * rng.uniform(-0.15, 0.19, rock.slabs).astype(np.float32)[cells]
    crevice = exposed * np.exp(-gap / (0.35 * width))
    del lift, gap, cells, shoulder, bevel, width, burial

    # Les cassures secondaires sillonnent les tables. Les mêmes éclats
    # détachés forment de petits amas entre les dalles et au pied des falaises.
    gap, cells = fracture_field(size, rock.slabs * 7, rng, fine * 0.27, grit * 0.15, rock.meters)
    fissure = np.exp(-gap / (rock.meters * 0.0013)) * smooth(warp + 0.55) * exposed
    chips = smooth(gap / (rock.meters * 0.006)) * smooth((fine + medium + 0.19) * 1.9)
    chips *= (1.0 - slab) * rng.uniform(0.24, 1.0, rock.slabs * 7).astype(np.float32)[cells]
    height += rock.thickness * (0.53 * chips - 0.31 * fissure)
    crevice = np.maximum(crevice, 0.77 * fissure)
    del gap, cells, fissure, exposed

    # Les plus petits fragments s'accumulent sur la matrice meuble. Leurs
    # ombres de contact viennent de la même hauteur que les normales.
    rubble = 1.0 - 0.77 * slab
    gravel = smooth((grit + 0.47 * fine + 0.18 * grain - 0.21) * 3.0) * rubble
    height += rock.meters * (0.0026 * medium + 0.0007 * fine + 0.00031 * grit
                            + 0.00019 * grain + 0.0019 * gravel)
    tone += (0.17 * broad + 0.11 * medium + 0.075 * fine + 0.06 * grit
             + 0.060 * grain + 0.15 * gravel + 0.14 * chips - 0.25 * crevice)
    # Les variations d'oxydation restent minérales même sous une lampe blanche.
    oxide = 0.52 * warp + 0.33 * fine + 0.28 * rubble
    gloss = rock.gloss + 13.0 * medium + 11.0 * slab - 16.0 * crevice - 7.0 * rubble
    del broad, warp, medium, fine, grit, grain, chips, gravel, slab, rubble
    return pack_surface(rock, height, tone, oxide, gloss, crevice)


def pack_surface(rock, height, tone, oxide, gloss, crevice):
    size = len(height)
    color = np.zeros((size, size, 4), dtype=np.uint8)
    for channel, tint in enumerate((0.080, -0.014, -0.102)):
        value = rock.color[channel] * (0.92 + tone + tint * oxide)
        color[:, :, channel] = np.rint(np.clip(value, 12.0, 185.0)).astype(np.uint8)

    # J'échantillonne les deux bords ensemble pour garder une normale continue
    # entre tuiles. La pente limite évite les normales rasantes instables en BC7.
    pixel = rock.meters / size
    filtered = ndimage.gaussian_filter(height, sigma=0.8, mode="wrap")
    dx = (np.roll(filtered, 1, axis=1) - np.roll(filtered, -1, axis=1)) / (2.0 * pixel)
    dy = (np.roll(filtered, -1, axis=0) - np.roll(filtered, 1, axis=0)) / (2.0 * pixel)
    slope_squared = dx * dx + dy * dy
    z = np.sqrt(1.0 + slope_squared / 0.46 ** 2)
    length = np.sqrt(slope_squared + z * z)
    normal = np.empty_like(color)
    for channel, gradient in enumerate((dx, dy, z)):
        normal[:, :, channel] = np.rint((1.0 + gradient / length) * 127.5).astype(np.uint8)
    normal[:, :, 3] = np.rint(np.clip(gloss, 8.0, 94.0)).astype(np.uint8)

    ao = 0.98 - 0.23 * crevice
    for radius, strength in ((0.004, 0.32), (0.024, 0.23)):
        width = 2 * max(1, round(size * radius)) + 1
        mean = ndimage.uniform_filter(height, size=width, mode="wrap")
        ao -= strength * smooth((mean - height) / (radius * rock.meters * 0.35))
    extension = np.zeros_like(color)
    extension[:, :, 0] = np.rint((1.055 * ao ** (1.0 / 2.4) - 0.055) * 255).astype(np.uint8)
    extension[:, :, 2] = 255
    return {"cm": Image.fromarray(color), "ng": Image.fromarray(normal), "add": Image.fromarray(extension)}


def stage_surface_manifests(output, staging):
    # Les trois sols historiques restent partagés. Je ne recalcule que les
    # empreintes des DDS que cette exécution va effectivement remplacer.
    base = Path("Data/PlanetDataFiles/DonJVenus/provenance.json")
    relief = base.parent.with_name("DonJVenusRelief") / base.name
    if not (output / base).is_file():
        return []
    files = {path.relative_to(staging).as_posix(): path for path in staging.rglob("*.dds")}
    manifest = json.loads((output / base).read_text(encoding="utf-8"))
    for asset in manifest["assets"]:
        path = files.get(asset["path"])
        if path is not None:
            asset.update(bytes=path.stat().st_size, sha256=sha256_file(path))

    def stage(relative, data):
        path = staging / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        return path

    paths = [stage(base, manifest)]
    if (output / relief).is_file():
        linked = json.loads((output / relief).read_text(encoding="utf-8"))
        linked["source_manifest_sha256"] = sha256_file(paths[0])
        paths.append(stage(relief, linked))
    return paths


def build_surfaces(output, channel=None):
    # Je termine tous les encodages avant de remplacer les fichiers du mod.
    channels = CHANNELS if channel is None else {channel: CHANNELS[channel]}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        staging = Path(temp)
        for name in (*ROCKS, *DISTANT):
            group = "DonJVenus" if name in BASE else "DonJVenusRelief"
            directory = staging / "Textures" / group / "Surface"
            directory.mkdir(parents=True, exist_ok=True)
            stem = "Volcanic" if name == "LavaFlow" else name
            maps = surface_maps(name)
            for suffix, kind in channels.items():
                save_bc7_mipmaps(maps[suffix], directory / f"{stem}_{suffix}.dds", kind)
            del maps
            print(f"Textures de {name} encodées.", flush=True)
        manifests = stage_surface_manifests(output, staging)
        for path in (*staging.rglob("*.dds"), *manifests):
            target = output / path.relative_to(staging)
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "Mod")
    parser.add_argument("--channel", choices=CHANNELS, help="Reconstruit uniquement le canal indiqué.")
    args = parser.parse_args()
    build_surfaces(args.output, args.channel)
