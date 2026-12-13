"""Je reconstruis les six faces de Venus avec Magellan, les unités géologiques et les impacts."""

import argparse
import json
import os
from pathlib import Path
import tempfile
import urllib.request

import numpy as np
from PIL import Image
from scipy import ndimage

if __package__:
    from . import build_venus_assets as base, venus_geology as geology, venus_gis as maps
else:
    import build_venus_assets as base
    import venus_geology as geology
    import venus_gis as maps


ROOT = Path(__file__).resolve().parents[1]
FOLDER = Path("Data/PlanetDataFiles/DonJVenusReliefs")
PDS = "https://pds-geosciences.wustl.edu/mgn/urn-nasa-pds-magellan_"
SAR_NAME = "Venus_Magellan_C3-MDIR_Global_Mosaic_2025m.tif"
SOURCES = {
    SAR_NAME: ("https://planetarymaps.usgs.gov/mosaic/" + SAR_NAME, 176335453,
               "833d5368564b626a787b6d0a2b2432a0afaa89f72d4b46e5221a19b3a01ec380"),
    "Geojson.zip": (maps.GIS_URL, maps.GIS_BYTES, maps.GIS_SHA256),
    "gtdr_sinus.img": (base.SOURCE_URL, base.SOURCE_BYTES, base.SOURCE_SHA256),
    "gsdr_sinus.img": (PDS + "gxdr/data/sinusoidal/gsdr_sinus.img", 33554432,
                       "645550689427fb844da674d846f415fec1118f19760d70689d6b0948769162a1"),
    "mosaic_allstereo.img": (PDS + "stereo_topography/data/mosaic_allstereo.img", 2974192980,
                             "590e148f68c919e12df5686e32d9788bf0f98bd95cb4e62d4e1263e0385d4522"),
}
STEREO_SHAPE = (21549, 34505)
STEREO_RADIUS = 6051800.0
STEREO_ORIGIN = (-1690078.35735304, 8143885.38509742)
STEREO_STEP = 600.0
BLOCK = 3


def source_file(directory, name, download):
    url, size, expected = SOURCES[name]
    path = directory / name
    if download and not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory) as work:
            temp = Path(work) / name
            with urllib.request.urlopen(url, timeout=120) as response, temp.open("wb") as stream:
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    stream.write(chunk)
                    if stream.tell() > size:
                        raise ValueError("Produit PDS trop grand : " + name)
            source_file(Path(work), name, False)
            os.replace(temp, path)
        return path
    if path.stat().st_size != size:
        raise ValueError("Taille de la source PDS incorrecte : " + name)
    if base.sha256_file(path) != expected:
        raise ValueError("Empreinte de la source PDS incorrecte : " + name)
    return path


def reduce_stereo(raw):
    # La grille de 600 m suréchantillonne la résolution effective de la stéréo.
    # Moyenne sur 1,8 km, sans inclure les pixels absents ni les bords incomplets.
    rows, cols = (d // BLOCK for d in raw.shape)
    heights = np.zeros((rows, cols), dtype=np.float32)
    coverage = np.zeros_like(heights)
    for start in range(0, rows, 64):
        stop = min(rows, start + 64)
        section = raw[start * BLOCK:stop * BLOCK, :cols * BLOCK]
        elevation = section.reshape(stop - start, BLOCK, cols, BLOCK) + (6040000.0 - base.REFERENCE_RADIUS_METERS)
        valid = (elevation >= base.MIN_ELEVATION_METERS) & (elevation <= base.MAX_ELEVATION_METERS)
        count = valid.sum(axis=(1, 3))
        heights[start:stop] = np.where(valid, elevation, 0).sum(axis=(1, 3)) / np.maximum(count, 1)
        coverage[start:stop] = count / float(BLOCK ** 2)
    # J'efface progressivement le raccord sur les bords et autour des lacunes.
    confidence = ndimage.gaussian_filter(coverage, sigma=2.0, mode="constant")
    confidence = np.clip((confidence - 0.50) * 2, 0, 1)
    confidence *= confidence * (3 - 2 * confidence) * coverage
    return heights * confidence, confidence


def stereo_coordinates(lat, lon):
    # Je pars du coin supérieur gauche publié, et non d'une hypothèse de couverture mondiale.
    lon = (lon + np.pi) % (2 * np.pi) - np.pi
    row = (STEREO_ORIGIN[1] - lat * STEREO_RADIUS) / (STEREO_STEP * BLOCK) - 0.5
    col = (lon * STEREO_RADIUS - STEREO_ORIGIN[0]) / (STEREO_STEP * BLOCK) - 0.5
    return row, col


def blend_stereo(gtdr, stereo, lat, lon):
    weighted, confidence = stereo
    y, x = stereo_coordinates(lat, lon)
    use = (x >= 0) & (y >= 0) & (x <= confidence.shape[1] - 1) & (y <= confidence.shape[0] - 1)
    if not use.any():
        return gtdr
    coordinates = y[use], x[use]
    amount = ndimage.map_coordinates(confidence, coordinates, order=1)
    sample = ndimage.map_coordinates(weighted, coordinates, order=1)
    gtdr[use] = gtdr[use] * (1.0 - amount) + sample
    return gtdr


def fill_roughness(dn, weight):
    # Le DN nul est une lacune, le DN 1 correspond bien à une pente nulle.
    if np.any(weight < 0.999):
        density = ndimage.gaussian_filter(weight, 3)
        mean = ndimage.gaussian_filter(dn * weight, 3)
        local = np.divide(mean, density, out=np.full_like(dn, 27), where=density > 0.01)
        dn = dn * weight + local * (1 - weight)
    return (dn - 1) * 0.1


def load_radar(path):
    # Seul le TIFF USGS vérifié par SHA-256 est admis à cette taille.
    limit = Image.MAX_IMAGE_PIXELS
    try:
        Image.MAX_IMAGE_PIXELS = 18775 * 9388
        with Image.open(path) as image:
            if (image.size != (18775, 9388) or image.mode != "L"
                    or image.tag_v2[33550][:2] != (2025.0, 2025.0)
                    or image.tag_v2[33922][3:5] != (-19009777.146872, 9504888.573436)):
                raise ValueError("Grille de la mosaïque Magellan incompatible.")
            return np.asarray(image)
    finally:
        Image.MAX_IMAGE_PIXELS = limit


def terrain_gradients(h, u, v, size):
    center = h[1:-1, 1:-1]
    left, right, up, down = h[1:-1, :-2], h[1:-1, 2:], h[:-2, 1:-1], h[2:, 1:-1]
    # La distance entre pixels varie sur le cube normalisé. Je mesure la pente sur la sphère.
    step = (base.REFERENCE_RADIUS_METERS + center) * (2.0 / (size - 1))
    du, dv = (right - left) / (2 * step), (down - up) / (2 * step)
    d = 1 + u * u + v * v
    slope = np.sqrt(d * (du ** 2 + dv ** 2 + (du * u + dv * v) ** 2))
    curvature = (left + right + up + down - 4.0 * center) * np.sqrt(d) / step
    return slope, curvature


def match_edges(vectors, heights, red, edges):
    # Le filtrage a toujours une marge sur la face voisine. Je partage aussi
    # l'échantillon final entre les faces, après quantification des deux cartes.
    border = np.zeros_like(red, dtype=bool)
    border[:, [0, -1]] = True
    border[[0, -1]] = True
    keys = np.rint(np.stack([v[border] for v in vectors], axis=1) * 1e9).astype(np.int64)
    for (i, j), key in zip(np.argwhere(border), keys):
        heights[i, j], red[i, j] = edges.setdefault(tuple(key), (heights[i, j], red[i, j]))


def build_face(face, size, directory, sample, rough, image, gis, structures, edges):
    pad = geology.MARGIN
    shape = (size + 2 * pad,) * 2
    inner = np.s_[pad:-pad, pad:-pad]
    gradient_area = np.s_[pad-1:1-pad, pad-1:1-pad]
    vectors = base.face_vectors(face, size, halo=pad)
    h, gsdr, radar, valid, radar_support = (np.empty(shape, np.float32) for _ in range(5))
    masks = {key: np.empty(shape, np.float32) for key in maps.LAYERS}
    for start in range(0, len(h), 128):
        band = slice(start, start + 128)
        x, y, z = (v[band] for v in vectors)
        lat, lon = np.arcsin(np.clip(y, -1, 1)), np.arctan2(x, z)
        h[band] = sample(lat, lon)
        gsdr[band], valid[band] = geology.normalized_sample(rough, *base.source_coordinates(lat, lon))
        radar[band], radar_support[band] = geology.radar_sample(image, lat, lon)
        for key, values in gis.sample(lat, lon).items():
            masks[key][band] = values
    roughness_map = fill_roughness(gsdr, valid)
    del gsdr, valid
    # J'échantillonne les données radar avec leur confiance, sans les confondre avec la couleur du sol.
    noise = [geology.spherical_noise(vectors, scale, seed)
             for scale, seed in ((56, 433), (178, 853), (405, 1471))]
    relief, line = geology.local_relief(h, roughness_map, masks, (radar, radar_support), noise)
    relief += geology.valley_relief(vectors, h, relief, masks, noise)
    caldera, ejecta = geology.apply_structures(face, size, vectors, structures, relief, noise[1], masks)
    surface = geology.soften_steps(geology.bounded_elevation(h, relief), size)
    heights = base.encode_elevation(surface[inner])
    axis = np.linspace(-1, 1, size, dtype=np.float32)
    slope, curvature = terrain_gradients(surface[gradient_area], axis[None, :], axis[:, None], size)
    red = geology.material_ids(surface[inner], slope, curvature, roughness_map[inner],
                               {k: v[inner] for k, v in masks.items()}, [v[inner] for v in noise],
                               line[inner], caldera[inner], ejecta[inner])
    match_edges(tuple(v[inner] for v in vectors), heights, red, edges)
    materials = np.zeros((size, size, 3), dtype=np.uint8)
    materials[:, :, 0] = red
    Image.fromarray(heights).save(directory / (face + ".png"), compress_level=6)
    Image.fromarray(materials).save(directory / (face + "_mat.png"), compress_level=6)
    return np.bincount(red.ravel(), minlength=81)


def build(directory, output, size=2048, download=False):
    # Chaque feuille de l'arbre de collision couvre 8 pixels, chaque niveau en regroupe 4 par axe.
    # Les faces 4096 s'affichent mais le moteur abandonne la construction de ses six arbres.
    if size != 2048:
        raise ValueError("Le terrain de Venus utilise des faces de 2048 pixels (8 × 4⁴).")
    for name in SOURCES:
        source_file(directory, name, download)
    print("Produits PDS vérifiés. Reconstruction de la mosaïque stéréo…", flush=True)
    stereo = reduce_stereo(np.memmap(directory / "mosaic_allstereo.img", "<f4", "r", shape=STEREO_SHAPE))
    topography = base.MagellanTopography(directory / "gtdr_sinus.img")
    rough = np.memmap(directory / "gsdr_sinus.img", np.uint8, "r", shape=base.SOURCE_SHAPE)
    image = load_radar(directory / SAR_NAME)
    print("Projection des cartes géologiques et des édifices de Venus GIS…", flush=True)
    gis = maps.VenusGIS(directory / "Geojson.zip")

    def sample(lat, lon):
        return blend_stereo(topography.elevation(lat, lon), stereo, lat, lon)

    structures = geology.prepare_structures(gis, sample, size)
    target = output / FOLDER
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target) as work:
        staging = Path(work)
        edges = {}
        counts = np.zeros(81, dtype=np.int64)
        for face in base.FACE_NAMES:
            counts += build_face(face, size, staging, sample, rough, image, gis, structures, edges)
            print("Face terminée : " + face, flush=True)
        files = sorted(staging.glob("*.png"))
        manifest = {
            "planet_subtype": FOLDER.name, "reference_radius_m": base.REFERENCE_RADIUS_METERS,
            "height_range_m": [base.MIN_ELEVATION_METERS, base.MAX_ELEVATION_METERS],
            "heightmap_resolution": size, "heightmap_bits": 16, "vertical_exaggeration": 1.0,
            "sources": {name: {"url": url, "bytes": n, "sha256": digest}
                        for name, (url, n, digest) in SOURCES.items()},
            "stereo": "PDS 1.1, 600 m, moyenne 3x3 sur données valides, raccord progressif au GTDR",
            "geology": gis.metadata,
            "relief": {"regional_scale": 1.0, "max_local_gain": geology.MAX_LOCAL_GAIN, "min_diameter_px": 5,
                       "valley_relief": "Crêtes asymétriques et vallées, avec modulation par province et relief existant.",
                       "local_detail": "Venus Volcans. Contreforts, plis croisés, escarpements et fronts de coulées interprétés. "
                                       "Rides de compression et vallées guidées par les tracés de Venus GIS.",
                       "craters": len(gis.craters), "volcanoes": len(gis.volcanoes),
                       "calderas": len(gis.calderas), "summit_detail": "Maat Mons",
                       "resolved_structures": sum(1 for s in structures if s.pixels >= 5),
                       "steep_steps": "Redistribution locale des sauts entre pixels dépassant 45°."},
            "materials": "Unités géologiques, morphologie, rugosité GSDR et orientation radar C3-MIDR. Détails interprétés.",
            "pixels_by_material": {str(i): int(n) for i, n in enumerate(counts) if n},
            "files": {p.name: base.sha256_file(p) for p in files}
        }
        index = staging / "provenance.json"
        index.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        for path in files + [index]:
            os.replace(path, target / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=ROOT / "artifacts/venus-maps")
    parser.add_argument("--output", type=Path, default=ROOT / "Mod")
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    build(args.source_dir, args.output, download=args.download)
