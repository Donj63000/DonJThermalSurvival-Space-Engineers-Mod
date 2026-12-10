import argparse
import json
import os
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

if __package__:
    from .build_venus_assets import FACE_NAMES, MAP_DIRECTORY, REFERENCE_RADIUS_METERS, face_vectors, sha256_file
else:
    from build_venus_assets import FACE_NAMES, MAP_DIRECTORY, REFERENCE_RADIUS_METERS, face_vectors, sha256_file


ROOT = Path(__file__).resolve().parents[1]
TARGET = Path("Data/PlanetDataFiles/DonJVenusRelief")
MINIMUM = -8000.0
MAXIMUM = 30000.0
SIZE = 2048
REGIONS = (
    ("Maxwell", 65.2, 3.3, 0.113),
    ("Devana", 0.0, 288.0, 0.165),
    ("Ovda", -2.8, 91.4, 0.176),
    ("Maat", 0.5, 194.6, 0.094),
)


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def radial_distance(x, y, z, latitude, longitude):
    a, b = np.deg2rad([latitude, longitude])
    return np.sqrt((x - np.cos(a) * np.sin(b)) ** 2 + (y - np.sin(a)) ** 2
                   + (z - np.cos(a) * np.cos(b)) ** 2)


def landforms(x, y, z):
    shift = np.zeros_like(x)
    for name, latitude, longitude, radius in REGIONS:
        distance = radial_distance(x, y, z, latitude, longitude)
        active = distance < radius
        if not active.any():
            continue
        a, b = np.deg2rad([latitude, longitude])
        east = x[active] * np.cos(b) - z[active] * np.sin(b)
        north = y[active] * np.cos(a) - (x[active] * np.sin(b) + z[active] * np.cos(b)) * np.sin(a)
        r = distance[active]
        if name == "Maxwell":
            phase = 525 * east + 75 * north + 1.65 * np.sin(86 * north + 31 * east)
            local = 840 * np.sin(phase) + 385 * np.sin(2.07 * phase + 60 * north)
        elif name == "Devana":
            axis = east - 0.24 * north - 0.0021 * np.sin(98 * north)
            width = 0.0105 + 0.002 * np.sin(83 * north + 0.6)
            d = np.abs(axis) / width
            local = (-2600 * smooth((1.22 - d) / 0.54) + 850 * np.exp(-((d - 1.34) / 0.46) ** 2)
                     - 620 * np.exp(-((axis / width + 2.15) / 0.41) ** 2))
            local *= smooth((0.049 - np.abs(axis)) / 0.012)
        elif name == "Ovda":
            cross = np.sin(372 * north - 217 * east + 1.5 * np.cos(62 * east))
            parallel = np.sin(451 * east + 103 * north + np.sin(71 * north))
            local = 780 * parallel + 490 * cross + 320 * parallel * cross
        else:
            rim = np.exp(-((r - 0.0058) / 0.0025) ** 2)
            local = (1130 * rim - 2070 * smooth((0.0056 - r) / 0.0036)
                     + 310 * np.sin(480 * r + 1.3 * np.sin(130 * east)) * smooth(r / 0.012))
        shift[active] = local * smooth((radius - r) / (0.4 * radius))
    return shift


def uplift(elevation):
    return (elevation + 1.5 * np.maximum(0.0, elevation - 1300.0)
            + 0.5 * np.minimum(0.0, elevation + 500.0))


def encode(visual):
    if not np.isfinite(visual).all() or visual.min() < MINIMUM or visual.max() > MAXIMUM:
        raise ValueError("Altitude de terrain invalide pour DonJVenusRelief.")
    return np.rint((visual - MINIMUM) * (65535.0 / (MAXIMUM - MINIMUM))).astype(np.uint16)


def classify(elevation, slope, curvature, x, y, z):
    sediment = (np.sin(73 * x + 53 * y - 37 * z + 1.7 * np.sin(56 * z))
                + 0.58 * np.cos(137 * z + 87 * x + 111 * y) + 0.3 * np.sin(307 * y - 212 * x))
    flow = np.cos(139 * x + 107 * y - 74 * z + 2 * np.sin(66 * y + 29 * z))
    maat = radial_distance(x, y, z, 0.5, 194.6)
    ovda = radial_distance(x, y, z, -2.8, 91.4)
    ids = np.full(elevation.shape, 10, np.uint8)
    ids[(elevation < 1800) & (slope < 0.035) & (sediment + np.clip(curvature * 30, -0.4, 0.4) > 0.83)] = 30
    ids[((elevation < 2400) & (flow > 0.84) & (sediment < 0.36)) | (maat < 0.079)] = 20
    ids[(elevation > 3000) & (maat > 0.079)] = 50
    ids[((ovda < 0.152) & (slope > 0.026)) | ((elevation > 2100) & (slope > 0.074))] = 60
    ids[(slope > 0.052) & (curvature > 0.025)] = 40
    ids[slope > 0.265] = 80
    ids[maat < 0.0085] = 70
    return ids


def build_face(face, base, edges, directory):
    with Image.open(base / (face + ".png")) as image:
        if image.size != (SIZE, SIZE) or image.mode != "I;16":
            raise ValueError("Carte source de Vénus incompatible.")
        source = np.asarray(image, dtype=np.float64) * (15000.0 / 65535.0) - 3000.0
    visual = uplift(source)
    materials = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    for row in range(0, SIZE, 128):
        vectors = face_vectors(face, SIZE, row, 128)
        visual[row:row + 128] += landforms(*vectors)
    heights = encode(visual)
    h = 2.0 / (SIZE - 1)
    axis = np.linspace(-1.0, 1.0, SIZE)
    padded = np.pad(visual, 1, mode="edge")
    for row in range(0, SIZE, 128):
        band = slice(row, row + 128)
        x, y, z = face_vectors(face, SIZE, row, 128)
        u, v = axis[None, :], axis[band, None]
        d = 1 + u * u + v * v
        block = padded[row:row + 130]
        left, right = block[1:-1, :-2], block[1:-1, 2:]
        up, down = block[:-2, 1:-1], block[2:, 1:-1]
        step = (REFERENCE_RADIUS_METERS + visual[band]) * h
        du, dv = (right - left) / (2 * step), (down - up) / (2 * step)
        slope = np.sqrt(d * (du ** 2 + dv ** 2 + (du * u + dv * v) ** 2))
        curvature = (left + right + up + down - 4 * visual[band]) / step
        red = classify(source[band], slope, curvature, x, y, z)
        border = np.zeros_like(red, dtype=bool)
        border[:, [0, -1]] = True
        if row == 0:
            border[0] = True
        if row + 128 == SIZE:
            border[-1] = True
        keys = np.rint(np.stack([x[border], y[border], z[border]], axis=1) * 1e9).astype(np.int64)
        for (i, j), key in zip(np.argwhere(border), keys):
            red[i, j] = edges.setdefault(tuple(key), red[i, j])
        materials[band, :, 0] = red
    Image.fromarray(heights).save(directory / (face + ".png"), compress_level=9)
    Image.fromarray(materials).save(directory / (face + "_mat.png"), compress_level=9)


def build_relief(source, output):
    manifest = json.loads((source / "provenance.json").read_text(encoding="utf-8"))
    hashes = {Path(item["path"]).name: item["sha256"] for item in manifest["assets"]}
    if (manifest["height_range_m"] != [-3000, 12000] or manifest["vertical_exaggeration"] != 1
            or manifest["reference_radius_m"] != REFERENCE_RADIUS_METERS):
        raise ValueError("Référentiel Magellan incompatible.")
    for face in FACE_NAMES:
        name = face + ".png"
        if sha256_file(source / name) != hashes[name]:
            raise ValueError("Empreinte source incorrecte pour " + name)
    output.mkdir(parents=True, exist_ok=True)
    edges = {}
    with tempfile.TemporaryDirectory(dir=output) as temporary:
        staging = Path(temporary)
        for face in FACE_NAMES:
            build_face(face, source, edges, staging)
        files = sorted(staging.glob("*.png"))
        provenance = {
            "planet_subtype": "DonJVenusRelief",
            "reference_radius_m": REFERENCE_RADIUS_METERS,
            "source": manifest["source"]["identifier"],
            "source_manifest_sha256": sha256_file(source / "provenance.json"),
            "visual_range_m": [MINIMUM, MAXIMUM],
            "heightmap_resolution": SIZE,
            "heightmap_bits": 16,
            "enhancement": "procedural relief and lithology over Magellan GTDR",
            "regions": [item[0] for item in REGIONS],
            "files": {path.name: sha256_file(path) for path in files}
        }
        index = staging / "provenance.json"
        index.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8", newline="\n")
        for path in files + [index]:
            os.replace(path, output / path.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "Mod")
    args = parser.parse_args()
    build_relief(ROOT / "Mod" / MAP_DIRECTORY, args.output / TARGET)


if __name__ == "__main__":
    main()
