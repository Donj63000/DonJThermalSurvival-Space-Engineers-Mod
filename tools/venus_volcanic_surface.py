"""Reconstitution procédurale des huit sols de Vénus pour Space Engineers."""

import argparse
from concurrent.futures import ProcessPoolExecutor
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
    slope_limit: float = 0.61


# Je règle la teinte sous lumière blanche. Le ciel et la brume se chargent du
# jaune de la scène, y compris sur les surfaces éclairées sous un angle rasant.
ROCKS = {
    "Basalt": Rock(20261210, 8, (115, 109, 101), 39, 52, 0.081, 0.58),
    "Regolith": Rock(20261211, 4, (111, 102, 91), 25, 117, 0.022, -0.18),
    "Highlands": Rock(20261212, 8, (135, 129, 117), 47, 94, 0.092, 0.57),
    "LavaFlow": Rock(20261215, 12, (89, 84, 79), 50, 88, 0.053, 0.32),
    "Talus": Rock(20261216, 3.2, (112, 104, 93), 32, 216, 0.080, 0.30, slope_limit=0.54),
    "Tessera": Rock(20261217, 13.5, (129, 121, 112), 42, 118, 0.128, 0.68),
    "Caldera": Rock(20261218, 4.5, (104, 96, 87), 29, 152, 0.052, 0.37),
    "Scarp": Rock(20261219, 16, (125, 118, 109), 39, 139, 0.116, 0.76),
}
BASE = ("Basalt", "Regolith", "Highlands")
CHANNELS = {"cm": "color", "ng": "normal", "add": "extension"}

# Je réserve deux triplets aux grandes distances. Chaque famille retrouve
# la luminosité de ses sols de près, sans agrandir les graviers à l'horizon.
DISTANT = {
    "Plains": Rock(240316, 64, (102, 95, 87), 34, 46, 0.13, 0.0),
    "Ridges": Rock(240317, 96, (128, 121, 111), 39, 153, 0.29, 0.0),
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
        # Je dessine des fronts interrompus et décalés entre coulées
        # successives. Les lobes sombres coupent les bancs les plus clairs.
        flow = broad + 0.48 * warp + 0.16 * medium + 0.04 * fine
        sheets = smooth(6 * (flow + 0.07)) * (0.50 + 0.50 * cover)
        toes = smooth(-11 * (flow + 0.27)) * (1.0 - 0.72 * cover)
        beds = sheets + 0.83 * toes
        pattern = 0.22 * (beds - 0.5) + 0.14 * broad + 0.07 * medium
    else:
        folds = strata(4 * x - 11 * y + 0.86 * broad + 0.27 * warp + 0.1 * medium)
        faults = strata(9 * x + 3 * y + 0.66 * broad + 0.22 * medium + 0.31 * folds)
        beds = folds * (0.19 + 0.81 * cover) + faults * (1.0 - 0.92 * cover)
        pattern = 0.31 * (beds - 0.5) + 0.13 * warp - 0.16 * broad
    gap, cells = fracture_field(size, rock.slabs, rng, 0.32 * medium, 0.41 * warp + 0.1 * fine, rock.meters)
    crevice = np.exp(-gap / rock.thickness) * smooth(medium + 0.45 * warp + 0.58)
    unit = rng.uniform(-0.094, 0.094, rock.slabs).astype(np.float32)[cells]
    del gap, cells
    # J'atténue les contrastes locaux, y compris l'occlusion et le brillant
    # des fissures qui deviennent trop fines pour être visibles en survol.
    height = rock.thickness * (1.7 * beds + 0.6 * medium + 0.23 * fine + 0.06 * grit + unit - 0.52 * crevice)
    tone = pattern + unit * cover + 0.08 * fine + 0.045 * grit - 0.23 * crevice
    tone += 0.08 - tone.mean()
    return pack_surface(rock, height, tone, 0.48 * broad + 0.22 * warp,
                        rock.gloss + 7 * medium - 6 * crevice, 0.58 * crevice)


def fragment_field(size, rng):
    # Je taille chaque éclat en recoupant des plans inclinés, avec un sommet
    # plat ou biseauté. Les lots bornent la mémoire et le modulo raccorde les
    # éclats traversant un bord. La hauteur est exprimée en fraction de tuile.
    relief = np.zeros((size, size), dtype=np.float32)
    for radius, count in ((0.022, 490), (0.009, 2400), (0.0038, 8200)):
        if size * radius < 0.9:
            continue
        extent = int(np.ceil(size * radius * 1.6)) + 1
        axis = np.arange(-extent, extent + 1, dtype=np.int32)
        for start in range(0, count, 64):
            batch = (min(count - start, 64), 1, 1)

            def sample(low, high):
                return rng.uniform(low, high, batch).astype(np.float32)

            x, y = sample(0, size), sample(0, size)
            cols = x.astype(np.int32) + axis[None, None, :]
            rows = y.astype(np.int32) + axis[None, :, None]
            angle, span = sample(0, np.pi), sample(0.42, 1) * radius
            dx = (cols.astype(np.float32) - x) / (size * span)
            dy = (rows.astype(np.float32) - y) / (size * span)
            u = dx * np.cos(angle) + dy * np.sin(angle)
            v = (dy * np.cos(angle) - dx * np.sin(angle)) / sample(0.32, 0.86)
            side = np.maximum(np.abs(u + 0.16 * v), np.abs(v - 0.12 * u))
            side = np.maximum(side, np.abs(u + sample(0.54, 1.36) * v + sample(-0.34, 0.34)))
            cap = 0.57 + sample(-0.36, 0.36) * u + sample(-0.18, 0.18) * v
            shard = np.minimum(cap, (1.0 - side) * sample(1.3, 3.5))
            np.maximum.at(relief, (rows % size, cols % size), shard * span)
    return relief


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
    gap, cells = fracture_field(size, rock.slabs, rng, 0.32 * medium + 0.09 * fine,
                                0.42 * warp + 0.12 * fine + 0.042 * grit, rock.meters)
    lift = rng.uniform(0.50, 1.55, rock.slabs).astype(np.float32)[cells]
    width = rock.thickness * (0.84 + 0.21 * medium + 0.11 * grit)
    # Plusieurs marches courtes forment la tranche des dalles. Les bancs
    # supérieurs se retirent davantage là où le joint est ébréché.
    section = gap / width + 0.095 * fine
    bevel = np.clip((section - 0.035) * 4.1, 0, 1)
    shoulder = np.clip((section + 0.15 * medium - 0.44) * 5.3, 0, 1)
    burial = 0.81 * broad + 0.45 * warp + 0.31 * medium + 0.18 * fine + 0.10 * grit
    exposed = smooth((rock.exposure + burial + 0.50 * (lift - 1.0)) * 1.7)
    if name in ("LavaFlow", "Caldera"):
        # La croûte ne se débite qu'en plaques isolées sur les coulées.
        exposed *= smooth(0.43 + 0.9 * warp + 0.55 * medium)
    slab = exposed * (0.61 * bevel + 0.39 * shoulder)
    if name in ("Basalt", "Scarp", "Highlands"):
        terrace = np.clip((section + 0.19 * warp + 0.12 * medium - 1.11) * 5.7, 0, 1)
        slab = 0.70 * slab + 0.30 * exposed * terrace
        tone += 0.16 * (bevel - shoulder) * exposed - 0.09 * (shoulder - terrace) * exposed
        del terrace
    elif name == "Talus":
        # Les blocs d'un talus ont des coins cassés et émergent du lit de gravier.
        slab *= 0.35 + 0.65 * smooth(gap / 0.13)
    height *= 0.56 + 0.44 * slab
    height += rock.thickness * lift * slab
    tone += slab * rng.uniform(-0.22, 0.27, rock.slabs).astype(np.float32)[cells]
    crevice = exposed * np.exp(-gap / (0.23 * width))
    del lift, gap, cells, shoulder, bevel, width, burial, section

    # Les cassures secondaires sillonnent les tables. Les mêmes éclats
    # détachés forment de petits amas entre les dalles et au pied des falaises.
    gap, cells = fracture_field(size, rock.slabs * 9, rng, fine * 0.16, grit * 0.07, rock.meters)
    fissure = np.exp(-gap / (rock.meters * 0.0015)) * smooth(warp + 0.69) * exposed
    chips = np.clip((gap / rock.meters - 0.0011) * 520, 0, 1)
    chips *= smooth(0.65 + medium + 0.29 * fine) * (1.0 - 0.86 * slab)
    chips *= rng.uniform(0.07, 1.0, rock.slabs * 9).astype(np.float32)[cells]
    height += rock.thickness * (0.57 * chips - 0.37 * fissure)
    crevice = np.maximum(crevice, 0.94 * fissure)
    del gap, cells, fissure, exposed

    # Les plus petits fragments s'accumulent sur la matrice meuble. Leurs
    # ombres de contact viennent de la même hauteur que les normales.
    rubble = 1.0 - 0.83 * slab
    gravel = fragment_field(size, rng)
    deposit = smooth(0.64 - 0.86 * broad + 0.28 * medium + 0.75 * crevice)
    gravel *= (0.18 + 0.82 * deposit) * (0.29 + 0.71 * rubble)
    if name in ("Regolith", "LavaFlow"):
        gravel *= 0.52
    if name == "Talus":
        gravel *= 1.65
    height += rock.meters * (0.0015 * medium + 0.00045 * fine + 0.00017 * grit
                             + 0.00012 * grain + 0.63 * gravel)
    tone += (0.21 * broad + 0.13 * medium + 0.064 * fine + 0.045 * grit + 0.062 * grain
             + 0.36 * np.minimum(430 * gravel, 1) + 0.25 * chips - 0.46 * crevice)
    tone += 0.06 - tone.mean()
    # Les variations d'oxydation restent minérales même sous une lampe blanche.
    oxide = 0.52 * warp + 0.33 * fine + 0.28 * rubble
    gloss = rock.gloss + 13.0 * medium + 11.0 * slab - 16.0 * crevice - 7.0 * rubble
    del broad, warp, medium, fine, grit, grain, chips, gravel, slab, rubble, deposit
    return pack_surface(rock, height, tone, oxide, gloss, crevice)


def pack_surface(rock, height, tone, oxide, gloss, crevice):
    size = len(height)
    color = np.zeros((size, size, 4), dtype=np.uint8)
    # Je comprime ensemble les trois composantes des faces les plus claires.
    # J'évite ainsi les aplats écrêtés et la métallicité parasite en BC7.
    excess = np.maximum(rock.color[0] * (0.92 + tone + 0.080 * oxide) - 173.0, 0)
    tone = tone - (excess - 28.0 * np.tanh(excess / 28.0)) / rock.color[0]
    del excess
    for channel, tint in enumerate((0.080, -0.014, -0.102)):
        value = rock.color[channel] * (0.92 + tone + tint * oxide)
        color[:, :, channel] = np.rint(np.clip(value, 12.0, 213.0)).astype(np.uint8)

    # J'échantillonne les deux bords ensemble pour garder une normale continue
    # entre tuiles. La pente limite évite les normales rasantes instables en BC7.
    pixel = rock.meters / size
    filtered = ndimage.gaussian_filter(height, sigma=0.59, mode="wrap")
    dx = (np.roll(filtered, 1, axis=1) - np.roll(filtered, -1, axis=1)) / (2.0 * pixel)
    dy = (np.roll(filtered, -1, axis=0) - np.roll(filtered, 1, axis=0)) / (2.0 * pixel)
    slope_squared = dx * dx + dy * dy
    z = np.sqrt(1.0 + slope_squared / rock.slope_limit ** 2)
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


def encode_surface(name, staging, channels):
    group = "DonJVenus" if name in BASE else "DonJVenusRelief"
    directory = staging / "Textures" / group / "Surface"
    directory.mkdir(parents=True, exist_ok=True)
    stem = "Volcanic" if name == "LavaFlow" else name
    maps = surface_maps(name)
    for suffix, kind in channels.items():
        save_bc7_mipmaps(maps[suffix], directory / f"{stem}_{suffix}.dds", kind)
    print(f"Textures de {name} encodées.", flush=True)


def build_surfaces(output, channel=None, workers=1):
    # Je termine tous les encodages avant de remplacer les fichiers du mod.
    if not isinstance(workers, int) or workers < 1 or workers > 4:
        raise ValueError("Choisir entre un et quatre processus pour l'encodage.")
    channels = CHANNELS if channel is None else {channel: CHANNELS[channel]}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        staging = Path(temp)
        names = (*ROCKS, *DISTANT)
        if workers == 1:
            for name in names:
                encode_surface(name, staging, channels)
        else:
            # Chaque processus traite une roche entière, sans transférer ses
            # tableaux en mémoire. Je garde les manifestes dans le processus parent.
            with ProcessPoolExecutor(max_workers=workers) as pool:
                tasks = [pool.submit(encode_surface, name, staging, channels) for name in names]
                for task in tasks:
                    task.result()
        manifests = stage_surface_manifests(output, staging)
        for path in (*staging.rglob("*.dds"), *manifests):
            target = output / path.relative_to(staging)
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "Mod")
    parser.add_argument("--channel", choices=CHANNELS, help="Reconstruit uniquement le canal indiqué.")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1,
                        help="Nombre de matériaux à encoder en parallèle.")
    args = parser.parse_args()
    build_surfaces(args.output, args.channel, args.workers)
