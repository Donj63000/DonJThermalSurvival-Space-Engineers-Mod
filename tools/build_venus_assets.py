import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import urllib.request

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree


SOURCE_URL = "https://pds-geosciences.wustl.edu/mgn/urn-nasa-pds-magellan_gxdr/data/sinusoidal/gtdr_sinus.img"
SOURCE_SHA256 = "13ca7a232bbe31762f5503896e4f7ba88fc4cd521576788c690be7f98e85772e"
SOURCE_SHAPE = (4096, 8192)
SOURCE_BYTES = 67108864
REFERENCE_RADIUS_METERS = 6051000.0
SOURCE_PIXEL_METERS = 4641.0589
SOURCE_RADIUS_OFFSET_METERS = 6039999.0
MIN_ELEVATION_METERS = -3000.0
MAX_ELEVATION_METERS = 12000.0
FACE_NAMES = ("front", "back", "left", "right", "up", "down")
MAP_DIRECTORY = Path("Data/PlanetDataFiles/DonJVenus")
TEXTURE_DIRECTORY = Path("Textures/DonJVenus")


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_source(path):
    path = Path(path)
    if path.stat().st_size != SOURCE_BYTES:
        raise ValueError("La carte Magellan doit contenir exactement 67 108 864 octets.")
    if sha256_file(path) != SOURCE_SHA256:
        raise ValueError("L'empreinte de la carte Magellan ne correspond pas au produit PDS attendu.")


def download_source(destination):
    destination = Path(destination)
    if destination.exists():
        verify_source(destination)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="venus-source-", dir=destination.parent) as directory:
        temporary = Path(directory) / "gtdr_sinus.img"
        with urllib.request.urlopen(SOURCE_URL, timeout=60) as response, temporary.open("wb") as stream:
            received = 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                received += len(chunk)
                if received > SOURCE_BYTES:
                    raise ValueError("La source reçue dépasse la taille du produit Magellan attendu.")
                stream.write(chunk)
        verify_source(temporary)
        os.replace(temporary, destination)


def unit_vectors(latitude, longitude):
    cosine = np.cos(latitude)
    return np.column_stack((cosine * np.sin(longitude), np.sin(latitude), cosine * np.cos(longitude)))


def source_coordinates(latitude, longitude):
    scale = REFERENCE_RADIUS_METERS / SOURCE_PIXEL_METERS
    longitude = (np.asarray(longitude) + np.pi) % (2.0 * np.pi) - np.pi
    return 2047.5 - np.asarray(latitude) * scale, 4095.5 + longitude * np.cos(latitude) * scale


def source_angles(rows, columns):
    scale = SOURCE_PIXEL_METERS / REFERENCE_RADIUS_METERS
    latitude = (2047.5 - rows) * scale
    longitude = (columns - 4095.5) * scale / np.maximum(np.cos(latitude), 1.0e-12)
    return latitude, longitude


def face_vectors(face, size, first_row=0, row_count=None):
    if face not in FACE_NAMES or size < 2:
        raise ValueError("Face ou résolution de cube invalide.")
    if row_count is None:
        row_count = size - first_row
    if first_row < 0 or row_count < 1 or first_row + row_count > size:
        raise ValueError("Plage de lignes invalide.")
    axis = np.linspace(-1.0, 1.0, size, dtype=np.float64)
    u, v = np.meshgrid(axis, axis[first_row:first_row + row_count])
    one = np.ones_like(u)
    if face == "left":
        x, y, z = one, -v, -u
    elif face == "right":
        x, y, z = -one, -v, u
    elif face == "up":
        x, y, z = -u, one, -v
    elif face == "down":
        x, y, z = u, -one, -v
    elif face == "back":
        x, y, z = u, -v, one
    else:
        x, y, z = -u, -v, -one
    length = np.sqrt(x * x + y * y + z * z)
    return x / length, y / length, z / length


def smooth_interpolated_samples(samples, missing):
    if samples.shape != missing.shape or samples.ndim != 2:
        raise ValueError("Masque d'interpolation incompatible.")
    if not np.any(missing):
        return
    support = ndimage.gaussian_filter((samples > 0.0).astype(np.float32), sigma=3.0, mode="constant")
    denominator = support[missing]
    if np.any(denominator <= 0.0):
        raise ValueError("Lacune sans voisin disponible.")
    for iteration in range(8):
        averaged = ndimage.gaussian_filter(samples, sigma=3.0, mode="constant")
        samples[missing] = averaged[missing] / denominator


class MagellanTopography:
    def __init__(self, path):
        verify_source(path)
        source = np.fromfile(path, dtype="<u2").reshape(SOURCE_SHAPE)
        self.samples = source.astype(np.float32)
        valid = source > 0
        boundary = valid & ~ndimage.binary_erosion(valid)
        rows, columns = np.nonzero(boundary)
        latitude, longitude = source_angles(rows, columns)
        self.boundary_values = self.samples[rows, columns].astype(np.float64)
        self.boundary_tree = cKDTree(unit_vectors(latitude, longitude))
        latitude = source_angles(np.arange(SOURCE_SHAPE[0]), np.full(SOURCE_SHAPE[0], 4095.5))[0]
        half_width = np.pi * REFERENCE_RADIUS_METERS / SOURCE_PIXEL_METERS * np.cos(latitude)
        footprint = np.abs(np.arange(SOURCE_SHAPE[1])[None, :] - 4095.5) <= half_width[:, None]
        missing = footprint & ~valid
        missing_rows, missing_columns = np.nonzero(missing)
        self.missing_pixels = len(missing_rows)
        self.footprint_pixels = int(np.count_nonzero(footprint))
        for start in range(0, self.missing_pixels, 65536):
            row = missing_rows[start:start + 65536]
            column = missing_columns[start:start + 65536]
            latitude, longitude = source_angles(row, column)
            self.samples[row, column] = self.interpolate_missing(latitude, longitude)
        smooth_interpolated_samples(self.samples, missing)
        self.minimum_elevation = float(source[valid].min() + SOURCE_RADIUS_OFFSET_METERS - REFERENCE_RADIUS_METERS)
        self.maximum_elevation = float(source[valid].max() + SOURCE_RADIUS_OFFSET_METERS - REFERENCE_RADIUS_METERS)

    def interpolate_missing(self, latitude, longitude):
        shape = np.shape(latitude)
        coordinates = unit_vectors(np.asarray(latitude).reshape(-1), np.asarray(longitude).reshape(-1))
        distances, indices = self.boundary_tree.query(coordinates, k=8, workers=1)
        weights = 1.0 / np.maximum(distances * distances, 1.0e-24)
        values = np.sum(self.boundary_values[indices] * weights, axis=1) / weights.sum(axis=1)
        return values.reshape(shape)

    def elevation(self, latitude, longitude):
        latitude, longitude = np.broadcast_arrays(latitude, longitude)
        rows, columns = source_coordinates(latitude, longitude)
        rows = np.clip(rows, 0.0, SOURCE_SHAPE[0] - 1.0)
        columns = np.clip(columns, 0.0, SOURCE_SHAPE[1] - 1.0)
        r0, c0 = rows.astype(np.int32), columns.astype(np.int32)
        r1 = np.minimum(r0 + 1, SOURCE_SHAPE[0] - 1)
        c1 = np.minimum(c0 + 1, SOURCE_SHAPE[1] - 1)
        dy, dx = rows - r0, columns - c0
        result = np.zeros(rows.shape, dtype=np.float64)
        total_weight = np.zeros(rows.shape, dtype=np.float64)
        for row, column, weight in ((r0, c0, (1.0 - dy) * (1.0 - dx)),
                                    (r0, c1, (1.0 - dy) * dx),
                                    (r1, c0, dy * (1.0 - dx)),
                                    (r1, c1, dy * dx)):
            values = self.samples[row, column]
            weight = weight * (values > 0.0)
            result += values * weight
            total_weight += weight
        available = total_weight > 1.0e-12
        np.divide(result, total_weight, out=result, where=available)
        if not np.all(available):
            result[~available] = self.interpolate_missing(latitude[~available], longitude[~available])
        return result + SOURCE_RADIUS_OFFSET_METERS - REFERENCE_RADIUS_METERS


def encode_elevation(elevation):
    values = np.asarray(elevation, dtype=np.float64)
    if not np.all(np.isfinite(values)) or np.any(values < MIN_ELEVATION_METERS) or np.any(values > MAX_ELEVATION_METERS):
        raise ValueError("Altitude hors de la plage physique prévue pour Vénus.")
    normalized = (values - MIN_ELEVATION_METERS) / (MAX_ELEVATION_METERS - MIN_ELEVATION_METERS)
    return np.rint(normalized * 65535.0).astype(np.uint16)


def material_ids(elevation, x, y, z):
    material = np.full(np.shape(elevation), 10, dtype=np.uint8)
    sediment = np.sin(71.0 * x + 41.0 * y) * np.cos(67.0 * z - 31.0 * x)
    material[(elevation < 1100.0) & (sediment > 0.55)] = 30
    material[elevation >= 3200.0] = 50
    return material


def build_faces(topography, directory, size):
    directory.mkdir(parents=True, exist_ok=True)
    for face in FACE_NAMES:
        heights = np.empty((size, size), dtype=np.uint16)
        materials = np.zeros((size, size, 3), dtype=np.uint8)
        for first in range(0, size, 128):
            count = min(128, size - first)
            x, y, z = face_vectors(face, size, first, count)
            elevation = topography.elevation(np.arcsin(np.clip(y, -1.0, 1.0)), np.arctan2(x, z))
            heights[first:first + count] = encode_elevation(elevation)
            materials[first:first + count, :, 0] = material_ids(elevation, x, y, z)
        Image.fromarray(heights).save(directory / (face + ".png"), compress_level=9)
        Image.fromarray(materials).save(directory / (face + "_mat.png"), compress_level=9)
        print("Carte générée : " + face, flush=True)


def periodic_cloud_field(width, height):
    longitude, latitude = np.meshgrid(np.linspace(-np.pi, np.pi, width), np.linspace(np.pi / 2.0, -np.pi / 2.0, height))
    random = np.random.default_rng(20261209)
    shear = longitude + 1.8 * np.sin(2.0 * latitude) + 0.25 * np.sin(6.0 * latitude)
    field = np.zeros((height, width), dtype=np.float64)
    for octave in range(7):
        rows, columns = 8 * 2 ** octave, 16 * 2 ** octave
        noise = random.standard_normal((rows, columns))
        coordinates = np.array(((latitude + np.pi / 2.0) / np.pi * (rows - 1),
                                (shear + np.pi) / (2.0 * np.pi) * columns))
        layer = ndimage.map_coordinates(noise, coordinates, order=3, mode="grid-wrap", prefilter=True)
        field += layer * 0.52 ** octave
    pole_weight = np.cos(latitude) ** 2
    field = field * pole_weight + 0.18 * np.sin(12.0 * latitude)
    field /= max(float(np.max(np.abs(field))), 1.0e-12)
    field[:, -1] = field[:, 0]
    field[0, :] = field[0, 0]
    field[-1, :] = field[-1, 0]
    return field


def save_dds_mipmaps(image, destination):
    image = image.convert("RGBA")
    width, height = image.size
    if width & (width - 1) or height & (height - 1):
        raise ValueError("Les textures DDS doivent avoir des dimensions puissance de deux.")
    payloads = []
    header = None
    while True:
        buffer = io.BytesIO()
        image.save(buffer, format="DDS", pixel_format="DXT5")
        data = buffer.getvalue()
        expected = max(1, (image.width + 3) // 4) * max(1, (image.height + 3) // 4) * 16
        if data[:4] != b"DDS " or data[84:88] != b"DXT5" or len(data) != 128 + expected:
            raise ValueError("Encodage DDS inattendu.")
        if header is None:
            header = bytearray(data[:128])
        payloads.append(data[128:])
        if image.size == (1, 1):
            break
        size = (max(1, image.width // 2), max(1, image.height // 2))
        image = Image.merge("RGBA", tuple(band.resize(size, Image.Resampling.BOX) for band in image.split()))
    flags = struct.unpack_from("<I", header, 8)[0] | 0x20000
    struct.pack_into("<I", header, 8, flags)
    struct.pack_into("<I", header, 20, len(payloads[0]))
    struct.pack_into("<I", header, 28, len(payloads))
    struct.pack_into("<I", header, 108, 0x401008)
    with Path(destination).open("wb") as stream:
        stream.write(header)
        for payload in payloads:
            stream.write(payload)


def build_clouds(directory):
    directory.mkdir(parents=True, exist_ok=True)
    field = periodic_cloud_field(2048, 1024)
    rgba = np.zeros((1024, 2048, 4), dtype=np.uint8)
    for channel, center in enumerate((226.0, 218.0, 189.0)):
        rgba[:, :, channel] = np.rint(np.clip(center + field * 10.0, 0.0, 255.0)).astype(np.uint8)
    save_dds_mipmaps(Image.fromarray(rgba), directory / "Clouds_cm.dds")
    density = np.rint(248.0 + field * 6.0).astype(np.uint8)
    rgba[:, :, :3] = density[:, :, None]
    rgba[:, :, 3] = 255
    save_dds_mipmaps(Image.fromarray(rgba), directory / "Clouds_alphamask.dds")
    rgba[:, :, :] = (128, 128, 255, 0)
    save_dds_mipmaps(Image.fromarray(rgba), directory / "Clouds_ng.dds")
    print("Textures nuageuses générées avec tous les niveaux de détail.", flush=True)


def periodic_surface_noise(size, grid, random):
    samples = random.standard_normal((grid, grid)).astype(np.float32)
    axis = np.arange(size, dtype=np.float32) * (grid / float(size))
    x, y = np.meshgrid(axis, axis)
    result = ndimage.map_coordinates(samples, (y, x), order=3, mode="grid-wrap")
    result -= result.mean()
    result /= max(float(result.std()) * 3.0, 1.0e-8)
    return np.clip(result, -1.0, 1.0)


def fracture_field(size, count, random, warp_x, warp_y, tile_meters):
    centers = random.random((count, 2))
    tree = cKDTree(centers, boxsize=1.0)
    axis = np.arange(size, dtype=np.float64) / size
    gaps = np.empty((size, size), dtype=np.float32)
    cells = np.empty((size, size), dtype=np.int32)
    for first in range(0, size, 64):
        count_rows = min(64, size - first)
        x, y = np.meshgrid(axis, axis[first:first + count_rows])
        x = (x + warp_x[first:first + count_rows] * 0.012) % 1.0
        y = (y + warp_y[first:first + count_rows] * 0.012) % 1.0
        distances, indices = tree.query(np.column_stack((x.ravel(), y.ravel())), k=2, workers=1)
        gaps[first:first + count_rows] = ((distances[:, 1] - distances[:, 0]) * tile_meters * 0.5).reshape(count_rows, size)
        cells[first:first + count_rows] = indices[:, 0].reshape(count_rows, size)
    return gaps, cells


def surface_maps(name, size=2048):
    settings = {
        "Basalt": (20261210, 64, 8.0, (103.0, 97.0, 84.0), 0.034),
        "Regolith": (20261211, 280, 4.0, (94.0, 86.0, 71.0), 0.010),
        "Highlands": (20261212, 104, 8.0, (105.0, 100.0, 90.0), 0.044)
    }
    if name not in settings or size < 8 or size & (size - 1):
        raise ValueError("Matériau ou résolution de surface invalide.")
    seed, count, tile_meters, base_color, thickness = settings[name]
    random = np.random.default_rng(seed)
    broad = periodic_surface_noise(size, 7, random)
    medium = periodic_surface_noise(size, 29, random)
    fine = periodic_surface_noise(size, max(8, size // 6), random)
    grain = random.standard_normal((size, size)).astype(np.float32)
    grain = ndimage.gaussian_filter(grain, sigma=0.65, mode="wrap")
    warp = periodic_surface_noise(size, 13, random)
    gap, cells = fracture_field(size, count, random, medium, warp, tile_meters)
    bevel = np.clip(gap / (0.055 if name != "Regolith" else 0.018), 0.0, 1.0)
    bevel = bevel * bevel * (3.0 - 2.0 * bevel)
    crack = np.exp(-gap / (0.012 if name != "Regolith" else 0.004))
    plate = random.uniform(0.55, 1.45, count).astype(np.float32)[cells]
    tone = random.uniform(-0.09, 0.09, count).astype(np.float32)[cells]
    if name == "Regolith":
        fragments = np.clip((medium + 0.12) * 2.4, 0.0, 1.0)
        height = thickness * plate * bevel * fragments + 0.0025 * medium + 0.0014 * fine + 0.0007 * grain
        crack *= fragments
        variation = 1.0 + 0.12 * broad + 0.07 * medium + 0.09 * fine + 0.035 * grain + tone * fragments
    else:
        height = thickness * plate * bevel + 0.006 * medium + 0.0028 * fine + 0.0008 * grain
        second_gap, second_cells = fracture_field(size, count * 3, random, warp, broad, tile_meters)
        fractures = np.exp(-second_gap / 0.006) * np.clip((broad + 0.35) * 1.7, 0.0, 1.0)
        height -= 0.009 * fractures
        crack = np.maximum(crack, fractures * 0.6)
        variation = 1.0 + tone + 0.13 * broad + 0.055 * medium + 0.06 * fine + 0.025 * grain
        if name == "Highlands":
            axis = np.arange(size, dtype=np.float32) / size
            x, y = np.meshgrid(axis, axis)
            folds = np.sin(2.0 * np.pi * (9.0 * x + 5.0 * y + medium * 0.14))
            height += 0.008 * folds
            variation += 0.04 * folds
    variation -= 0.18 * crack
    color = np.zeros((size, size, 4), dtype=np.uint8)
    for channel, center in enumerate(base_color):
        color[:, :, channel] = np.rint(np.clip(center * variation, 20.0, 170.0)).astype(np.uint8)
    pixel_meters = tile_meters / size
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) / (2.0 * pixel_meters)
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) / (2.0 * pixel_meters)
    vectors = np.stack((-dx, dy, np.ones_like(height)), axis=2)
    vectors /= np.linalg.norm(vectors, axis=2, keepdims=True)
    normal = np.empty_like(color)
    normal[:, :, :3] = np.rint((vectors * 0.5 + 0.5) * 255.0).astype(np.uint8)
    gloss = (34.0 if name == "Regolith" else 49.0) + 10.0 * medium - 16.0 * crack
    normal[:, :, 3] = np.rint(np.clip(gloss, 12.0, 70.0)).astype(np.uint8)
    extension = np.zeros_like(color)
    ao = np.clip(0.96 - 0.28 * crack - 0.04 * np.abs(fine), 0.55, 1.0)
    extension[:, :, 0] = np.rint((1.055 * ao ** (1.0 / 2.4) - 0.055) * 255.0).astype(np.uint8)
    extension[:, :, 2] = 255
    return {"cm": Image.fromarray(color), "ng": Image.fromarray(normal), "add": Image.fromarray(extension)}


def resize_material_mip(image, kind):
    pixels = np.asarray(image, dtype=np.float32) / 255.0
    if kind == "normal":
        pixels[:, :, :3] = pixels[:, :, :3] * 2.0 - 1.0
    else:
        rgb = pixels[:, :, :3]
        pixels[:, :, :3] = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    if image.height > 1:
        pixels = (pixels[::2] + pixels[1::2]) * 0.5
    if image.width > 1:
        pixels = (pixels[:, ::2] + pixels[:, 1::2]) * 0.5
    if kind == "normal":
        vectors = pixels[:, :, :3]
        length = np.linalg.norm(vectors, axis=2, keepdims=True)
        zero = length[:, :, 0] < 1.0e-8
        vectors /= np.maximum(length, 1.0e-8)
        vectors[zero] = (0.0, 0.0, 1.0)
        pixels[:, :, :3] = vectors * 0.5 + 0.5
    else:
        rgb = pixels[:, :, :3]
        pixels[:, :, :3] = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.maximum(rgb, 0.0) ** (1.0 / 2.4) - 0.055)
    return Image.fromarray(np.rint(np.clip(pixels, 0.0, 1.0) * 255.0).astype(np.uint8))


def save_bc7_mipmaps(image, destination, kind):
    import ispc_texcomp

    if kind not in ("color", "normal", "extension"):
        raise ValueError("Type de matériau DDS inconnu.")
    image = image.convert("RGBA")
    width, height = image.size
    if width < 1 or height < 1 or width & (width - 1) or height & (height - 1):
        raise ValueError("Les textures DDS doivent avoir des dimensions puissance de deux.")
    settings = ispc_texcomp.BC7EncSettings.from_profile("alpha_basic")
    payloads = []
    while True:
        pixels = np.asarray(image)
        pad_y, pad_x = max(0, 4 - image.height), max(0, 4 - image.width)
        if pad_y or pad_x:
            pixels = np.pad(pixels, ((0, pad_y), (0, pad_x), (0, 0)), mode="edge")
        surface = ispc_texcomp.RGBASurface(pixels.tobytes(), pixels.shape[1], pixels.shape[0])
        data = ispc_texcomp.compress_blocks_bc7(surface, settings)
        expected = max(1, (image.width + 3) // 4) * max(1, (image.height + 3) // 4) * 16
        if len(data) != expected:
            raise ValueError("Bloc BC7 de taille incorrecte.")
        payloads.append(data)
        if image.size == (1, 1):
            break
        image = resize_material_mip(image, kind)
    header = bytearray(148)
    header[:4] = b"DDS "
    struct.pack_into("<7I", header, 4, 124, 0xA1007, height, width, len(payloads[0]), 0, len(payloads))
    struct.pack_into("<2I", header, 76, 32, 4)
    header[84:88] = b"DX10"
    struct.pack_into("<I", header, 108, 0x401008)
    struct.pack_into("<5I", header, 128, 98 if kind == "normal" else 99, 3, 0, 1, 0)
    with Path(destination).open("wb") as stream:
        stream.write(header)
        for data in payloads:
            stream.write(data)


def build_surface(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("Basalt", "Regolith", "Highlands"):
        maps = surface_maps(name)
        for suffix, kind in (("cm", "color"), ("ng", "normal"), ("add", "extension")):
            save_bc7_mipmaps(maps[suffix], directory / (name + "_" + suffix + ".dds"), kind)
        print("Matériau basaltique généré : " + name, flush=True)


def build_manifest(topography, output, size):
    files = sorted(path for path in output.rglob("*") if path.is_file())
    manifest = {
        "planet_subtype": "DonJVenus",
        "heightmap_resolution": size,
        "heightmap_bits": 16,
        "reference_radius_m": REFERENCE_RADIUS_METERS,
        "height_range_m": [MIN_ELEVATION_METERS, MAX_ELEVATION_METERS],
        "vertical_exaggeration": 1.0,
        "latitude": "planetocentric; +Y is north",
        "longitude": "positive east; 0 degrees is +Z; 90 degrees east is +X",
        "cubemap_sampling": "endpoints; u=2*x/(resolution-1)-1; v=2*y/(resolution-1)-1",
        "source": {
            "identifier": "urn:nasa:pds:magellan_gxdr:data:gtdr_sinus::1.0",
            "url": SOURCE_URL,
            "sha256": SOURCE_SHA256,
            "bytes": SOURCE_BYTES,
            "shape": list(SOURCE_SHAPE),
            "encoding": "unsigned 16-bit little endian; row major; no header",
            "nodata": 0,
            "projection": "sinusoidal; central meridian 0 degrees; radius 6051000 m",
            "pixel_size_m": SOURCE_PIXEL_METERS,
            "radius_m": "DN + 6039999",
            "pixel_center": "row=2047.5-latitude_rad*R/pixel_size; column=4095.5+longitude_rad*cos(latitude_rad)*R/pixel_size",
            "observed_elevation_range_m": [topography.minimum_elevation, topography.maximum_elevation],
            "missing_footprint_pixels": topography.missing_pixels,
            "footprint_pixels": topography.footprint_pixels,
            "gap_fill": "8 nearest valid boundary samples on the unit sphere; inverse squared chord-distance weighting; 8 constrained normalized Gaussian relaxation passes with sigma 3 source pixels on missing samples only; observed samples preserved",
            "resampling": "bilinear; valid-weight normalization at sinusoidal footprint edges",
            "coordinate_reference": "https://pds-geosciences.wustl.edu/mgn/mgn-v-gxdr-v1/mg_3002/label/dsmap.lbl"
        },
        "appearance": {
            "materials": {"10": "DonJVenusBasalt", "30": "DonJVenusRegolith", "50": "DonJVenusHighlands"},
            "material_placement": "artist approximation from elevation and deterministic sediment patches; not measured surface color or mapped geology",
            "surface_texture": "original deterministic procedural fractured basalt slabs, regolith grains and tessera-inspired highlands; not an observational color mosaic",
            "surface_texture_seeds": {"Basalt": 20261210, "Regolith": 20261211, "Highlands": 20261212},
            "surface_texture_size": [2048, 2048],
            "surface_texture_formats": {"cm": "BC7_UNORM_SRGB", "ng": "BC7_UNORM", "add": "BC7_UNORM_SRGB"},
            "surface_texture_mips": "complete chain; linear-light color filtering; independently filtered packed alpha; renormalized normal vectors",
            "surface_reference": "https://ntrs.nasa.gov/citations/19840015391",
            "surface_detail": {"native_texture": "Data/PlanetDataFiles/Extra/material_detail_4", "size_m": 96.0, "scale_m": 2.5, "origin": "native repeated geometric detail; not measured Magellan topography"},
            "surface_rocks": "native GPU pebbles plus sparse collidable voxel rocks through DonJVenusEnvironment; original custom material textures",
            "surface_lighting": "per-planet native DonJVenusHaze persistent weather and warm atmospheric scattering; visual approximation, not calibrated true-color radiative transfer",
            "cloud_texture": "deterministic procedural pale cream cloud field; not a true-color observational mosaic",
            "cloud_texture_seed": 20261209,
            "cloud_texture_size": [2048, 1024],
            "cloud_texture_format": "BC3/DXT5 with complete mip chain",
            "cloud_heights_m": [50000, 70000]
        },
        "assets": [{"path": path.relative_to(output).as_posix(), "bytes": path.stat().st_size, "sha256": sha256_file(path)} for path in files]
    }
    path = output / MAP_DIRECTORY / "provenance.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reconstruit les ressources Vénus depuis le produit Magellan GTDR vérifié.")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--resolution", type=int, choices=(512, 1024, 2048), default=2048)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "Mod")
    args = parser.parse_args(argv)
    if args.download:
        download_source(args.source)
    topography = MagellanTopography(args.source)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="venus-build-", dir=output.parent) as directory:
        staging = Path(directory)
        build_faces(topography, staging / MAP_DIRECTORY, args.resolution)
        build_clouds(staging / TEXTURE_DIRECTORY)
        build_surface(staging / TEXTURE_DIRECTORY / "Surface")
        build_manifest(topography, staging, args.resolution)
        files = sorted(path for path in staging.rglob("*") if path.is_file())
        manifest_path = staging / MAP_DIRECTORY / "provenance.json"
        files.remove(manifest_path)
        files.append(manifest_path)
        for path in files:
            destination = output / path.relative_to(staging)
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.replace(path, destination)
    print("Ressources Vénus prêtes : " + str(output), flush=True)


if __name__ == "__main__":
    main()
