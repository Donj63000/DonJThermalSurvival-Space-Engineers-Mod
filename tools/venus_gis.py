"""Je projette les unités géologiques de Venus GIS sur la sphère de Magellan."""

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


GIS_URL = "https://zenodo.org/records/18943246/files/Geojson.zip?download=1"
GIS_BYTES = 87621472
GIS_SHA256 = "b3daf190c5bbf1a8b165522821f192972f5732b6cd4f7433fa335ec094a91a3d"
WIDTH = 8192
CRATERS = "IMP Schaber+ 1998"
CALDERAS = "VOLC CALDERA Crumpler 2001"
VOLCANOES = {
    "VOLC 100 LARGE v2 Hahn Byrne 2022": "large",
    "VOLC 5-100 INTER v2 Hahn Byrne 2022": "intermediate",
}
LINES = {
    "wrinkle": ("TECT WRINkle Bilotti Suppe 1999",),
    "valley": ("TECT VALLEY Komatsu+ 2001", "CHA WIDEVALLEY Khawja+ 2020 Baker+ 1992"),
}
LAYERS = {
    "plain": ("VOLC SHIELD PLAINS 05_psh Ivanov Head 2011",
              "VOLC PLAINS REG 06_rp1 Ivanov Head 2011",
              "VOLC PLAINS REG 07_rp2 Ivanov Head 2011",
              "VOLC PLAINSSMOOTH 09_ps Ivanov Head 2011"),
    "tessera": ("TECT TESS 01_t Ivanov Head 2011",),
    "rift": ("TECT RIFT 11_rz Ivanov Head 2011",),
    "mountain": ("TECT MTNBLT 03a_mb Ivanov Head 2011",),
    "flow": ("VOLC LOBPLAINS 10_pl Ivanov Head 2011",),
    "groove": ("TECT GROOVBELT 14_gb Ivanov Head 2011",),
    "corona": ("VOLCTECT COR Price 1995r",),
    "volcano": tuple(VOLCANOES),
    **LINES,
}


@dataclass(frozen=True, slots=True)
class Landform:
    """Les centres sont en radians, est positif. Une hauteur inconnue vaut zéro."""

    lat: float
    lon: float
    diameter_km: float
    kind: str
    name: str = ""
    height_km: float = 0.0
    degradation: str = ""
    uncertain: bool = False

    def __post_init__(self):
        if not (-math.pi / 2 <= self.lat <= math.pi / 2 and -math.pi <= self.lon <= math.pi
                and 0 < self.diameter_km < math.inf and 0 <= self.height_km < math.inf):
            raise ValueError("Centre ou dimensions invalides dans Venus GIS.")


def _features(archive, name):
    collection = json.loads(archive.read("geojson/" + name + ".geojson"))
    if collection.get("type") != "FeatureCollection" or not collection.get("features"):
        raise ValueError("Couche Venus GIS vide ou invalide : " + name)
    return collection["features"]


def _crater(feature):
    data = feature["properties"]
    lon, lat = feature["geometry"]["coordinates"]
    return Landform(math.radians(lat), math.radians(lon), float(data["Diam km"]),
                    data.get("Type") or data.get("Subtype") or "unknown",
                    name=data.get("Name") or "", degradation=data.get("Degradatio") or "")


def _volcano(feature, kind):
    data = feature["properties"]
    return Landform(math.radians(data["Lat_Center"]), math.radians(data["Lon_Center"]),
                    float(data["Diam_Geo"]), kind, height_km=float(data.get("Height_km") or 0))


def _caldera(feature):
    data = feature["properties"]
    lon, lat = feature["geometry"]["coordinates"]
    # Le catalogue donne deux axes sans orientation. Je conserve le diamètre
    # moyen et l'indication de doute de Crumpler sur certaines dépressions.
    diameter = (float(data["Diam min w"]) + float(data["Diam max /"])) / 2
    return Landform(math.radians(lat), math.radians(lon), diameter, "caldera",
                    name=data.get("Name") or "", uncertain=data.get("Confidence") == "?")


def _ring_pixels(ring, width, projected):
    points = np.asarray(ring, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 2 or len(points) < 4:
        raise ValueError("Anneau géologique incomplet.")
    # Les .prj Hahn et Byrne décrivent des polygones en mètres en projection
    # plate carrée, rayon 6 051 km. Leurs attributs de centre restent en degrés.
    angles = points / 6051000.0 if projected else np.deg2rad(points)
    if (not np.isfinite(angles).all() or np.max(np.abs(angles[:, 0])) > math.pi
            or np.max(np.abs(angles[:, 1])) > math.pi / 2):
        raise ValueError("Projection hors limites dans Venus GIS.")
    # Je garde un seul contour autour de 180° avant de le rabattre sur la carte.
    if np.ptp(angles[:, 0]) > math.pi:
        angles[:, 0] = np.unwrap(angles[:, 0])
    angles[:, 0] += math.pi
    angles[:, 1] = math.pi / 2 - angles[:, 1]
    return np.floor(angles * (width / math.tau)).astype(np.int32)


def _draw_polygon(canvas, draw, rings, projected):
    width = canvas.width
    outer = _ring_pixels(rings[0], width, projected)
    left, top = outer.min(axis=0).tolist()
    right, bottom = outer.max(axis=0).tolist()
    offsets = [0]
    if left < 0:
        offsets.append(width)
    if right >= width:
        offsets.append(-width)
    if len(rings) == 1:
        for offset in offsets:
            draw.polygon((outer + (offset, 0)).ravel().tolist(), fill=255)
        return

    # J'évide seulement le polygone courant. Un îlot cartographié dans un trou
    # doit survivre, quel que soit l'ordre des objets dans le catalogue.
    patch = Image.new("L", (right - left + 1, bottom - top + 1))
    local = ImageDraw.Draw(patch)
    local.polygon((outer - (left, top)).ravel().tolist(), fill=255)
    for ring in rings[1:]:
        hole = _ring_pixels(ring, width, projected)
        shift = round(((left + right) / 2 - hole[:, 0].mean()) / width) * width
        local.polygon((hole - (left - shift, top)).ravel().tolist(), fill=0)
    for offset in offsets:
        canvas.paste(255, (left + offset, top, right + offset + 1, bottom + 1), patch)


def _draw_line(draw, coordinates, width):
    # Certaines rides se prolongent au-delà de ±180°. Je déroule d'abord la
    # ligne, puis reporte sa partie hors carte sur le méridien opposé.
    points = np.asarray(coordinates, dtype=np.float64)
    if (points.ndim != 2 or points.shape[1] != 2 or len(points) < 2
            or not np.isfinite(points).all() or np.max(np.abs(points[:, 1])) > 90):
        raise ValueError("Tracé géologique invalide.")
    longitude = points[:, 0]
    if np.ptp(longitude) > 180:
        longitude = np.unwrap(longitude, period=360)
    x = (longitude + 180) * (width / 360)
    y = (90 - points[:, 1]) * (width / 360)
    for cell in range(math.floor(x.min() / width), math.floor(x.max() / width) + 1):
        draw.line(np.column_stack((x - cell * width, y)).ravel().tolist(), fill=255)


def _add_layer(archive, name, canvas, volcanoes, linear):
    features = _features(archive, name)
    draw = ImageDraw.Draw(canvas)
    for feature in features:
        geometry = feature["geometry"]
        if linear:
            if geometry["type"] != "LineString":
                raise ValueError("Tracé attendu dans la couche " + name)
            _draw_line(draw, geometry["coordinates"], canvas.width)
            continue
        if name in VOLCANOES:
            volcanoes.append(_volcano(feature, VOLCANOES[name]))
        if geometry["type"] == "Polygon":
            polygons = [geometry["coordinates"]]
        elif geometry["type"] == "MultiPolygon":
            polygons = geometry["coordinates"]
        else:
            raise ValueError("Géométrie inattendue dans la couche " + name)
        for rings in polygons:
            _draw_polygon(canvas, draw, rings, name in VOLCANOES)
    return len(features)


class VenusGIS:
    """Masques mondiaux à 8 bits, partagés par les six faces et leurs marges."""

    def __init__(self, path):
        path = Path(path)
        if path.stat().st_size != GIS_BYTES:
            raise ValueError("Taille de l'archive Venus GIS incorrecte.")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != GIS_SHA256:
                raise ValueError("Empreinte de l'archive Venus GIS incorrecte.")

        self._masks = {}
        self._width = WIDTH
        counts = {}
        volcanoes = []
        with ZipFile(path) as archive:
            self.craters = tuple(_crater(item) for item in _features(archive, CRATERS))
            self.calderas = tuple(_caldera(item) for item in _features(archive, CALDERAS))
            counts[CRATERS] = len(self.craters)
            counts[CALDERAS] = len(self.calderas)
            for key, names in LAYERS.items():
                canvas = Image.new("L", (WIDTH, WIDTH // 2))
                for name in names:
                    # Je libère les coordonnées de chaque couche avant de lire la suivante.
                    counts[name] = _add_layer(archive, name, canvas, volcanoes, key in LINES)
                # Les limites cartographiques sont incertaines à quelques pixels près.
                # Je fonds les bords en longitude sans raccorder les deux pôles.
                self._masks[key] = ndimage.gaussian_filter(np.asarray(canvas), 0.65 if key in LINES else 1.25,
                                                          mode=("nearest", "wrap"))
        self.volcanoes = tuple(volcanoes)
        self.metadata = {
            "dataset": "H. Hargitai, Venus GIS v1.1, Zenodo, 2026",
            "doi": "10.5281/zenodo.18943246",
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "url": GIS_URL, "bytes": GIS_BYTES, "sha256": GIS_SHA256,
            "processing": "Unités vectorielles reprojetées et lissées. Diamètre moyen des caldeiras. "
                          "Centres des impacts, volcans et caldeiras en radians.",
            "layers": counts,
            "mask_size": [WIDTH, WIDTH // 2],
        }

    def sample(self, lat, lon):
        """Je renvoie le poids de chaque unité entre 0 et 1 pour des angles en radians."""
        lat, lon = np.broadcast_arrays(np.asarray(lat, dtype=np.float64), np.asarray(lon, dtype=np.float64))
        if not (np.all(np.abs(lat) <= math.pi / 2) and np.isfinite(lon).all()):
            raise ValueError("Latitude ou longitude invalide pour Venus GIS.")
        scale = self._width / math.tau
        rows = np.clip((math.pi / 2 - lat.ravel()) * scale - 0.5, 0, self._width // 2 - 1)
        cols = ((lon.ravel() + math.pi) % math.tau) * scale - 0.5
        coordinates = np.stack((rows, cols))
        result = {}
        for name, mask in self._masks.items():
            values = ndimage.map_coordinates(mask, coordinates, order=1, mode="grid-wrap", output=np.float32)
            values /= 255.0
            result[name] = values.reshape(lat.shape)
        return result
