"""Je prépare une copie locale de Venus et son mod, sans toucher à la partie source."""

import argparse
from copy import deepcopy
import gzip
import io
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import numpy as np
from PIL import Image
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

if __package__:
    from . import build_venus_assets as base
else:
    import build_venus_assets as base


ROOT = Path(__file__).resolve().parents[1]
WORLD = "Monde vide - Venus Venera"
MOD = "DonJThermalSurvivalVenusVenera"
OLD_MOD = "DonJThermalSurvival"
ISS_MOD = MOD + "ISS"
BRUME_MOD = MOD + "Brume"
VOLCANS_MOD = OLD_MOD + "VenusVolcans"
BRUME_WORLD = WORLD + " - Brume"
PLANET = "DonJVenusReliefs"
MAPS = Path("Data/PlanetDataFiles") / PLANET
SECTOR = "SANDBOX_0_0_0_.sbs"
TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
CORE, FADE = 250.0, 500.0
FALLOFF = 10.15
# Je ne touche qu'aux paramètres visuels de la nouvelle édition. Les tailles
# des enveloppes et les valeurs physiques de la planète restent celles du monde.
SCATTERING = {"RayleighScattering": 1, "MieColorScattering": 7}
ATMOSPHERE_SCALARS = {"MieG": 22, "Intensity": 25, "FogIntensity": 28}
LIGHT_COLORS = ("SunColor", "SunSpecularColor")


def read_varint(stream, bits=32):
    value = 0
    for shift in range(0, bits, 7):
        byte = stream.read(1)
        if not byte:
            break
        value |= (byte[0] & 127) << shift
        if byte[0] < 128:
            if value >= 1 << bits or (shift and byte[0] == 0):
                break
            return value
    raise ValueError("Entier à longueur variable tronqué ou invalide.")


def read_voxels(path, seed, radius):
    """Je lis uniquement les emplacements des feuilles modifiées du format Octree 2."""
    data = gzip.decompress(path.read_bytes())
    stream = io.BytesIO(data)
    if stream.read(8) != b"\x06Octree\x02" or len(data) < 10:
        raise ValueError("Format voxel non pris en charge.")
    access_lod, = struct.unpack("<H", stream.read(2))
    size, provider = None, None
    cells = set()
    while True:
        kind, version, length = (read_varint(stream) for _ in range(3))
        if kind == 65535:
            if length or stream.tell() != len(data):
                raise ValueError("Fin de stockage voxel incorrecte.")
            break
        if kind == 3 and version == 2:
            # MyOctreeStorage compte 17 octets par nœud. Les horodatages
            # MyStorageBase.LoadAccess du niveau enregistré s'y ajoutent.
            if length % 17 or stream.tell() + length > len(data):
                raise ValueError("Nœuds de contenu invalides.")
            for _ in range(length // 17):
                node = stream.read(17)
                if len(node) != 17:
                    raise ValueError("Nœud de contenu tronqué.")
                if (node[7] >> 4) + 5 == access_lod:
                    stream.read(2)
            continue
        block = stream.read(length)
        if len(block) != length:
            raise ValueError("Bloc voxel tronqué.")
        if kind == 1 and version == 1 and length == 17:
            depth, x, y, z, _ = struct.unpack("<4IB", block)
            if depth != 4 or not x == y == z or x < 2 * radius:
                raise ValueError("Dimensions du stockage incompatibles.")
            size = x
        elif kind == 9 and version == 2 and length >= 29:
            provider_id, fmt, vx_seed, vx_radius = struct.unpack_from("<Iqqd", block)
            if provider_id != 10042:
                raise ValueError("Le stockage n'est pas celui d'une planète.")
            provider = (fmt, vx_seed, vx_radius, block[28:])
        elif kind in (6, 8) and version == 3 and length >= 8:
            # MyCellCoord.PackId64 réserve 20 bits par axe et 4 au niveau.
            key, = struct.unpack_from("<Q", block)
            if key >> 60:
                raise ValueError("Feuille modifiée de niveau inattendu.")
            cells.add(tuple((key >> shift) & 0xFFFFF for shift in (40, 20, 0)))
        elif kind not in (2, 4, 5, 7):
            raise ValueError(f"Bloc voxel inconnu ou incompatible ({kind}, {version}).")
    expected = (1, seed, radius, bytes([len(PLANET)]) + PLANET.encode("ascii"))
    if size is None or provider != expected:
        raise ValueError("Le générateur, la graine ou le rayon du .vx2 diffère du secteur.")
    # Chaque feuille représente un cube de 16 mètres dans le repère du stockage.
    points = np.array(sorted(cells), dtype=float).reshape(-1, 3) * 16 + 8
    if np.any(points >= size):
        raise ValueError("Excavation hors du stockage.")
    return size, points - size / 2


def xyz(node):
    return np.array([float(node.attrib[axis]) for axis in "xyz"])


def protected_positions(directory, sector, planet):
    radius = float(planet.findtext("Radius"))
    storage = planet.findtext("StorageName")
    if radius != 60000 or not storage or Path(storage).name != storage:
        raise ValueError("Une Venus de 120 km avec son stockage local est attendue.")
    size, edits = read_voxels(directory / (storage + ".vx2"), int(planet.findtext("Seed")), radius)
    if not len(edits) and planet.findtext("ContentChanged") == "true":
        raise ValueError("Aucune excavation retrouvée dans un terrain marqué modifié.")
    center = xyz(planet.find("PositionAndOrientation/Position")) + size / 2
    points = [edits]
    grids = []
    characters = 0
    for entity in sector.find("SectorObjects"):
        kind = entity.get(TYPE)
        if kind not in ("MyObjectBuilder_CubeGrid", "MyObjectBuilder_Character"):
            continue
        pose = entity.find("PositionAndOrientation")
        offset = xyz(pose.find("Position")) - center
        if kind == "MyObjectBuilder_Character":
            # Un personnage en vol bas peut se retrouver sous une nouvelle crête.
            if abs(np.linalg.norm(offset) - radius) < 150:
                points.append(offset[None, :])
                characters += 1
            continue
        if abs(np.linalg.norm(offset) - radius) > 1000:
            continue
        # Je projette aussi les blocs excentrés des grandes bases et des vaisseaux.
        orientation = Rotation.from_quat([float(pose.findtext("Orientation/" + a)) for a in "XYZW"])
        scale = {"Large": 2.5, "Small": 0.5}[entity.findtext("GridSizeEnum")]
        blocks = [xyz(node) for node in entity.findall("CubeBlocks/*/Min")]
        points.append(offset + orientation.apply(np.array([[0, 0, 0], *blocks]) * scale))
        grids.append(entity.findtext("EntityId"))
    vectors = np.concatenate(points)
    norms = np.linalg.norm(vectors, axis=1)
    if not len(vectors) and planet.findtext("ContentChanged") == "false":
        # Sur une planète vierge sans grille au sol, je garde les cartes neuves intégrales.
        return vectors, {"edited_cells": 0, "edited_sites": 0, "grids": [], "characters": 0,
                         "center_m": center.tolist()}
    if not len(vectors) or not np.all(np.isfinite(norms) & (norms > 0)):
        raise ValueError("Aucun site de surface fiable à protéger.")
    sites = vectors * (radius / norms[:, None])
    tree = cKDTree(sites[:len(edits)])
    neighbors = tree.sparse_distance_matrix(tree, 2 * CORE, output_type="coo_matrix")
    groups = int(connected_components(neighbors, directed=False, return_labels=False))
    return sites, {"edited_cells": len(edits), "edited_sites": groups,
                   "grids": grids, "characters": characters, "center_m": center.tolist()}


def surface_mask(face, size, sites, radius):
    # Les distances sont mesurées sur la sphère, y compris au raccord des faces.
    result = np.zeros((size, size), dtype=np.float64)
    index = cKDTree(sites)
    outer = CORE + FADE
    for start in range(0, size, 128):
        count = min(128, size - start)
        vectors = np.stack(base.face_vectors(face, size, start, count), axis=-1)
        points = vectors.reshape(-1, 3) * radius
        distances, _ = index.query(points, distance_upper_bound=outer)
        arc = 2 * radius * np.arcsin(np.minimum(distances, outer) / (2 * radius))
        t = np.clip((outer - arc) / FADE, 0, 1)
        result[start:start+count] = (t * t * (3 - 2 * t)).reshape(count, size)
    return result


def valley_patch(face, size, anchor, radius):
    """Je projette deux épaulements ouverts de part et d'autre d'une piste sinueuse."""
    up = anchor / np.linalg.norm(anchor)
    axis = [0, 1, 0] if abs(up[1]) < 0.98 else [0, 0, 1]
    east = np.cross(axis, up)
    east /= np.linalg.norm(east)
    north = np.cross(up, east)
    # Je calcule la fenêtre sur la sphère, y compris si elle chevauche deux faces.
    for start in range(0, size, 128):
        v = base.face_vectors(face, size, start, min(128, size - start))
        close = sum((a - b) ** 2 for a, b in zip(v, up)) < (1900 / radius) ** 2
        if not close.any():
            continue
        rows, cols = np.nonzero(close)
        pos = np.stack([a[close] for a in v], axis=1) * radius
        x, y = pos @ east, pos @ north
        # Le fond serpente vers le nord. Les deux versants ont des lignes
        # de crête et des ouvertures différentes, sans rempart circulaire.
        path = x - 112 * np.sin(y / 374)
        west = path + 671 + 84 * np.sin(y / 185) + 32 * np.cos(y / 68)
        right = path - 724 - 80 * np.cos(y / 221) + 50 * np.sin(y / 109)
        a = np.exp(-(west / np.where(west > 0, 235, 354)) ** 2 - ((y + 96) / 920) ** 2)
        b = np.exp(-(right / np.where(right > 0, 274, 193)) ** 2 - ((y - 180) / 885) ** 2)
        ridge = a * (51 + 7 * np.sin(y / 137) + 3 * np.cos(x / 57))
        ridge += b * (42 + 6 * np.cos(y / 111) + 3 * np.sin(x / 45))
        ridge += 31 * np.exp(-((x - 324) / 430) ** 2 - ((y + 873 + 0.31 * x) / 181) ** 2)
        blend = np.clip((1900 - np.hypot(x, y)) / 755, 0, 1)
        blend = blend ** 2 * (3 - 2 * blend)
        # Je garde un peu de grain sur les flancs et une bande roulante au centre.
        mix = blend * (0.95 - 0.17 * np.minimum(1, np.abs(path) / 430))
        yield (start + rows, cols), mix, ridge, blend


def blend_face(face, size, sites, radius, old_maps, new_maps, anchor=None):
    weight = surface_mask(face, size, sites, radius)
    affected = weight > 0
    core = weight == 1
    for suffix, mode in ((".png", "I;16"), ("_mat.png", "RGB")):
        name = face + suffix
        with Image.open(new_maps / name) as fresh, Image.open(old_maps / name) as previous:
            for image in (fresh, previous):
                if image.mode != mode or image.size != (size, size):
                    raise ValueError("Format de carte incompatible pour " + name)
            current = np.array(fresh)
            old = np.asarray(previous)
        patches = list(valley_patch(face, size, anchor, radius)) if anchor is not None else []
        if affected.any() or patches:
            if mode == "I;16":
                step = (base.MAX_ELEVATION_METERS - base.MIN_ELEVATION_METERS) * radius / (
                    base.REFERENCE_RADIUS_METERS * 65535)
                for idx, mix, ridge, blend in patches:
                    terrain = current[idx] * (1 - mix) + old[idx] * mix + ridge * blend / step
                    current[idx] = np.rint(np.clip(terrain, 0, 65535))
                w = weight[affected]
                current[affected] = np.rint(old[affected] * w + current[affected] * (1 - w))
            else:
                # Les identifiants sont discrets. Je décale la limite avec une
                # variation continue en 3D sans créer d'indice intermédiaire.
                for idx, _, ridge, blend in patches:
                    steep = (ridge * blend > 27) & (weight[idx] < 0.35)
                    current[idx[0][steep], idx[1][steep], 0] = 40
                rows, cols = np.nonzero(affected)
                if not rows.size:
                    Image.fromarray(current).save(new_maps / name, compress_level=6)
                    continue
                xyz_face = base.face_vectors(face, size, rows.min(), np.ptp(rows) + 1)
                x, y, z = (axis[rows - rows.min(), cols] * radius for axis in xyz_face)
                threshold = 0.5 + 0.19 * np.sin((x + y) / 75) + 0.16 * np.cos((z - y) / 50)
                use = weight[affected] >= threshold
                idx = rows[use], cols[use]
                current[idx] = old[idx]
            if not np.array_equal(current[core], old[core]):
                raise ValueError("Le terrain d'origine a changé dans une zone protégée.")
            Image.fromarray(current).save(new_maps / name, compress_level=6)
    return np.bincount(current[:, :, 0].ravel(), minlength=256), int(core.sum()), int(affected.sum())


def protect_maps(legacy, staged, sites, radius, anchor=None):
    old_maps, new_maps = legacy / MAPS, staged / MAPS
    index = new_maps / "provenance.json"
    previous = json.loads((old_maps / "provenance.json").read_text(encoding="utf-8"))
    manifest = json.loads(index.read_text(encoding="utf-8"))
    size = manifest["heightmap_resolution"]
    names = [face + suffix for face in base.FACE_NAMES for suffix in (".png", "_mat.png")]
    for directory, metadata in ((old_maps, previous), (new_maps, manifest)):
        if metadata["planet_subtype"] != PLANET or metadata["heightmap_resolution"] != size:
            raise ValueError("Cartes de Venus incompatibles.")
        for name in names:
            if base.sha256_file(directory / name) != metadata["files"][name]:
                raise ValueError("Empreinte invalide pour " + name)
    if not len(sites):
        return {}
    if all(previous["files"][name] == manifest["files"][name] for name in names):
        raise ValueError("Cartes identiques. Pour protéger les sites, indiquez avec --legacy-mod "
                         "le dossier du mod qui contient les anciennes cartes de Venus.")
    counts = np.zeros(256, dtype=np.int64)
    coverage = {}
    for face in base.FACE_NAMES:
        pixels, core, total = blend_face(face, size, sites, radius, old_maps, new_maps, anchor)
        counts += pixels
        if total:
            coverage[face] = {"preserved_pixels": core, "transition_pixels": total - core}
    if not coverage:
        raise ValueError("Aucun pixel de terrain couvert par les zones protégées.")
    manifest["pixels_by_material"] = {str(i): int(n) for i, n in enumerate(counts) if n}
    manifest["files"] = {p.name: base.sha256_file(p) for p in sorted(new_maps.glob("*.png"))}
    manifest["local_preservation"] = {
        "radius_m": CORE, "blend_width_m": FADE, "faces": coverage,
        "original_manifest_sha256": base.sha256_file(old_maps / "provenance.json"),
    }
    if anchor is not None:
        manifest["local_preservation"]["valley_anchor_m"] = anchor.tolist()
    index.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return coverage


def replace_once(data, before, after):
    if data.count(before) != 1:
        raise ValueError("Champ XML manquant ou ambigu dans la sauvegarde.")
    return data.replace(before, after)


def update_config(path, source_mod=OLD_MOD, target_mod=MOD, world=WORLD):
    # Je préserve les octets des autres réglages, mods, identités et inventaires.
    data = path.read_bytes()
    root = ET.fromstring(data)
    mods = root.findall("Mods/ModItem")
    local = [m for m in mods if m.findtext("Name") == source_mod]
    variants = {OLD_MOD, MOD, ISS_MOD, BRUME_MOD, VOLCANS_MOD, "DonJThermalSurvivalVenusMagellan"}
    if (len(local) != 1 or local[0].findtext("PublishedFileId", "0") != "0"
            or any(m.findtext("Name") in variants - {source_mod} for m in mods)):
        raise ValueError("Référence au mod local absente ou ambiguë.")
    for template, before, after in (
        ("<SessionName>{}</SessionName>", escape(root.findtext("SessionName")), world),
        ('<ModItem FriendlyName="{}">', source_mod, target_mod),
        ("<Name>{}</Name>", source_mod, target_mod),
    ):
        if after is None:
            continue
        data = replace_once(data, template.format(before).encode(), template.format(after).encode())
    # Le cache de voisinage peut contenir le chemin absolu de la combinaison.
    for item in root.findall("./VicinityArmorModelsCache/string") + root.findall("./VicinityModelsCache/string"):
        model = item.text or ""
        key = f"\\Mods\\{source_mod}\\Models\\"
        if key in model:
            data = data.replace(escape(model).encode(), escape(model.replace(key, f"\\Mods\\{target_mod}\\Models\\")).encode())
    ET.fromstring(data)
    path.write_bytes(data)


def update_sector(path, planet, atmosphere=None):
    data = path.read_bytes()
    anchor = f'<EntityId>{planet.findtext("EntityId")}</EntityId>'.encode()
    start = data.index(anchor)
    end = data.index(b"</MyObjectBuilder_EntityBase>", start)
    before = f'<GravityFalloff>{planet.findtext("GravityFalloff")}</GravityFalloff>'.encode()
    after = f"<GravityFalloff>{FALLOFF}</GravityFalloff>".encode()
    entity = replace_once(data[start:end], before, after)
    expected = deepcopy(planet)
    expected.find("GravityFalloff").text = str(FALLOFF)
    if atmosphere is not None:
        settings = expected.find("AtmosphereSettings")
        if settings is None or len(expected.findall("AtmosphereSettings")) != 1:
            raise ValueError("Atmosphère de Venus absente ou ambiguë dans le secteur.")
        for field in (*SCATTERING, *ATMOSPHERE_SCALARS, *LIGHT_COLORS):
            channels = ("",) if field in ATMOSPHERE_SCALARS else ("X", "Y", "Z")
            for axis in channels:
                key = field + ("/" + axis if axis else "")
                node = settings.find(key)
                value = atmosphere.findtext(key)
                if node is None or not value or not np.isfinite(float(value)) or float(value) <= 0:
                    raise ValueError("Paramètre atmosphérique de Venus incompatible : " + key)
                node.text = value
        # Je réécris seulement ce bloc numérique, sans re-sérialiser le monde.
        first = entity.index(b"<AtmosphereSettings>")
        last = entity.index(b"</AtmosphereSettings>", first) + len(b"</AtmosphereSettings>")
        settings.tail = None
        replacement = ET.tostring(settings, encoding="utf-8")
        if b"\r\n" in entity:
            replacement = replacement.replace(b"\n", b"\r\n")
        settings.tail = planet.find("AtmosphereSettings").tail
        entity = entity[:first] + replacement + entity[last:]
    result = data[:start] + entity + data[end:]
    check = find_venus(ET.fromstring(result))
    if ET.tostring(check) != ET.tostring(expected):
        raise ValueError("Les réglages de Venus ne correspondent pas au secteur attendu.")
    path.write_bytes(result)


class B5Message:
    """Je délimite les champs Protobuf sans réencoder les champs inconnus du jeu."""

    def __init__(self, data, offset=0):
        self.fields = {}
        stream = io.BytesIO(data)
        while stream.tell() < len(data):
            number, wire = divmod(read_varint(stream), 8)
            if not number or wire not in (0, 1, 2, 5):
                raise ValueError("En-tête Protobuf non reconnu.")
            if wire == 2:
                size = read_varint(stream)
            else:
                size = 8 if wire == 1 else 4
            start = offset + stream.tell()
            if wire == 0:
                value = read_varint(stream, 64)
            else:
                value = stream.read(size)
                if len(value) != size:
                    raise ValueError("Champ Protobuf tronqué.")
            self.fields.setdefault(number, []).append((wire, start, value))

    def one(self, number, wire):
        entries = self.fields.get(number, [])
        if len(entries) != 1 or entries[0][0] != wire:
            raise ValueError(f"Champ B5 {number} absent, dupliqué ou de type inattendu.")
        return entries[0][1:]

    def child(self, number):
        start, data = self.one(number, 2)
        return B5Message(data, start)

    def check(self, number, wire, expected):
        start, value = self.one(number, wire)
        if value != expected:
            raise ValueError(f"Champ B5 {number} différent du secteur XML.")
        return start


def sector_offsets(data, sector):
    # Dans la version 1.211.019 de Keen, la hiérarchie est Secteur > objets
    # > EntityBase > VoxelMap > Planet. Je refuse un autre schéma de cache.
    root = B5Message(data)
    if set(root.fields) != {115731} or sector.findtext("AppVersion") != "1211019":
        raise ValueError("Version de secteur B5 inconnue.")
    binary = root.child(115731)
    binary.check(10, 0, 1211019)
    position = binary.child(1)
    for tag, axis in zip((1, 4, 7), "XYZ"):
        position.check(tag, 0, int(sector.findtext("Position/" + axis)) % (1 << 64))
    objects = sector.find("SectorObjects")
    target = find_venus(sector)
    records = binary.fields.get(4, [])
    if len(records) != len(objects) or len({e.findtext("EntityId") for e in objects}) != len(objects):
        raise ValueError("Liste d'entités absente, périmée ou ambiguë.")
    offsets = {}
    for xml, (wire, start, payload) in zip(objects, records):
        if wire != 2:
            raise ValueError("Enveloppe d'entité B5 incorrecte.")
        entity = B5Message(payload, start).child(94866)
        entity.check(1, 0, int(xml.findtext("EntityId")) % (1 << 64))
        if 7 in entity.fields or xml.findtext("Name"):
            entity.check(7, 2, xml.findtext("Name", "").encode())
        coords = entity.child(10).child(1)
        for tag, value in zip((1, 4, 7), xyz(xml.find("PositionAndOrientation/Position"))):
            coords.check(tag, 1, struct.pack("<d", value))
        if 83054 not in entity.fields and xml.get(TYPE) not in ("MyObjectBuilder_VoxelMap", "MyObjectBuilder_Planet"):
            continue
        voxel = entity.child(83054)
        voxel.check(1, 2, xml.findtext("StorageName", "").encode())
        if (102104 in voxel.fields) != (xml.get(TYPE) == "MyObjectBuilder_Planet"):
            raise ValueError("Type de planète différent du secteur XML.")
        if 102104 not in voxel.fields:
            continue
        planet = voxel.child(102104)
        planet.check(52, 2, xml.findtext("PlanetGenerator", "").encode())
        if xml is not target:
            continue
        planet.check(55, 0, int(xml.findtext("Seed")) % (1 << 64))
        for tag, name in ((10, "Radius"), (16, "AtmosphereRadius"), (19, "MinimumSurfaceRadius"),
                          (22, "MaximumHillRadius"), (40, "SurfaceGravity"), (31, "GravityFalloff")):
            start = planet.check(tag, 5, struct.pack("<f", float(xml.findtext(name))))
            if tag == 31:
                offsets[name] = start
        if xml.find("AtmosphereSettings") is not None or 37 in planet.fields:
            # Dans le cache 1.211.019, les deux couleurs solaires restent propres
            # au XML. Le moteur reçoit aussi ces couleurs par la météo du mod.
            settings = planet.child(37)
            for name, tag in ATMOSPHERE_SCALARS.items():
                key = "AtmosphereSettings/" + name
                offsets[key] = settings.check(tag, 5, struct.pack("<f", float(xml.findtext(key))))
            for name, tag in SCATTERING.items():
                vector = settings.child(tag)
                for axis, component in zip("XYZ", (1, 4, 7)):
                    key = "AtmosphereSettings/" + name + "/" + axis
                    offsets[key] = vector.check(component, 5, struct.pack("<f", float(xml.findtext(key))))
    if not offsets:
        raise ValueError("Champ de gravité de Venus introuvable.")
    return offsets


def gravity_offset(data, sector):
    return sector_offsets(data, sector)["GravityFalloff"]


def stage_cache(source, copied, sector):
    # Je ne transporte jamais l'ancien cache tel quel. Si le couple XML/B5
    # est incertain, le jeu reconstruira lui-même le cache à partir du XML.
    cache = source / (SECTOR + "B5")
    if not cache.is_file():
        return {"mode": "xml", "reason": "Cache B5 absent."}
    if cache.stat().st_mtime_ns < (source / SECTOR).stat().st_mtime_ns:
        return {"mode": "xml", "reason": "Cache B5 antérieur au XML."}
    original = cache.read_bytes()
    try:
        offsets = sector_offsets(original, sector)
        target = ET.parse(copied / SECTOR).getroot()
        planet = find_venus(target)
        result = bytearray(original)
        for key, start in offsets.items():
            struct.pack_into("<f", result, start, float(planet.findtext(key)))
        if sector_offsets(result, target) != offsets:
            raise ValueError("Les champs du secteur ont changé d'emplacement.")
    except (ValueError, TypeError, OverflowError, struct.error) as error:
        return {"mode": "xml", "reason": str(error)}
    with (copied / cache.name).open("xb") as stream:
        stream.write(result)
    return {"mode": "sbsB5", "gravity_offset": offsets["GravityFalloff"],
            "atmosphere_fields": len(offsets) - 1, "bytes": len(result)}


def find_venus(sector):
    planets = [e for e in sector.find("SectorObjects") if e.get(TYPE) == "MyObjectBuilder_Planet"
               and e.findtext("PlanetGenerator") == PLANET]
    if len(planets) != 1:
        raise ValueError("Le monde doit contenir exactement une Venus de ce générateur.")
    return planets[0]


def check_definition(legacy, mod):
    old, new = [ET.parse(folder / "Data" / (PLANET + ".sbc")).find("Definition")
                for folder in (legacy, mod)]
    if (any(d.findtext("Id/SubtypeId") != PLANET or d.findtext("FolderName") != PLANET
            for d in (old, new)) or old.find("HillParams").attrib != new.find("HillParams").attrib
            or old.findtext("SurfaceGravity") != new.findtext("SurfaceGravity")
            or float(new.findtext("GravityFalloffPower")) != FALLOFF):
        raise ValueError("Les bornes, le générateur ou la gravité ne correspondent pas au plan.")
    return new.find("AtmosphereSettings")


def inventory(directory):
    return {p.relative_to(directory): base.sha256_file(p) for p in directory.rglob("*")
            if p.is_file() and p.relative_to(directory).parts[0] != "Backup"}


def stage(source, legacy, mod, destination, *, brume=False, volcans=False):
    source_mod, target_mod, world = (ISS_MOD, BRUME_MOD, BRUME_WORLD) if brume else (OLD_MOD, MOD, WORLD)
    source, legacy, mod, destination = (Path(p).resolve() for p in (source, legacy, mod, destination))
    if volcans:
        if brume:
            raise ValueError("Choisir une seule migration.")
        target_mod, world = VOLCANS_MOD, source.name
    for folder in (source, legacy, mod):
        if destination.is_relative_to(folder):
            raise ValueError("La destination doit être indépendante des sources.")
    if destination.exists():
        raise FileExistsError(destination)
    atmosphere = check_definition(legacy, mod)
    before = inventory(source)
    sector = ET.parse(source / SECTOR).getroot()
    planet = find_venus(sector)
    sites, report = protected_positions(source, sector, planet)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix="venus-") as work:
        out = Path(work) / "staging"
        copied, staged = out / "Saves" / world, out / "Mods" / target_mod
        shutil.copytree(source, copied, ignore=lambda p, names: {
            n for n in names if Path(p) == source and n.lower() in ("backup", SECTOR.lower() + "b5")})
        shutil.copytree(mod, staged)
        if brume:
            # La copie Venera utilise son propre chargement alimentaire pour
            # les capsules. Le cache binaire du préfabriqué sera reconstruit.
            for name in ("Data/Prefabs/DonJ_ISS_R04.sbc", "Data/Scripts/DonJThermal/ISS/IssCost.cs"):
                shutil.copy2(legacy / name, staged / name)
        # Le moteur cherche les données thermiques sous le nom du dossier de mod.
        storage = copied / "Storage"
        old_storage = storage / (source_mod + "_DonJThermal")
        new_storage = storage / (target_mod + "_DonJThermal")
        if old_storage.is_dir():
            old_storage.rename(new_storage)
        for name in ("Sandbox.sbc", "Sandbox_config.sbc"):
            update_config(copied / name, source_mod, target_mod, None if volcans else world)
        update_sector(copied / SECTOR, planet, atmosphere)
        report["sector_cache"] = stage_cache(source, copied, sector)
        anchor = None
        if volcans and report["grids"]:
            # Je centre la vallée sur la plus forte concentration de blocs, même
            # si le pilote s'est éloigné. Tous les autres sites restent protégés.
            blocks = sites[report["edited_cells"]:]
            tree = cKDTree(blocks)
            counts = tree.query_ball_point(blocks, CORE, return_length=True)
            group = tree.query_ball_point(blocks[np.argmax(counts)], CORE)
            anchor = blocks[group].mean(axis=0)
            report["valley_anchor_m"] = anchor.tolist()
        report["faces"] = protect_maps(legacy, staged, sites, float(planet.findtext("Radius")), anchor)
        if before != inventory(source):
            raise RuntimeError("La partie a changé pendant la copie. Recommencer hors jeu.")
        after = inventory(copied)
        changed = {Path(n) for n in (SECTOR, SECTOR + "B5", "Sandbox.sbc", "Sandbox_config.sbc")}
        for name, digest in before.items():
            if name in changed:
                continue
            if name.is_relative_to(old_storage.relative_to(copied)):
                name = new_storage.relative_to(copied) / name.relative_to(old_storage.relative_to(copied))
            if after.get(name) != digest:
                raise ValueError("Copie incomplète du fichier " + str(name))
        report.update({"world": world, "mod": target_mod, "gravity_falloff": FALLOFF,
                       "entity_id": planet.findtext("EntityId"), "storage": planet.findtext("StorageName")})
        (out / "migration.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        out.rename(destination)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Dossier de la sauvegarde à copier.")
    parser.add_argument("--volcans", action="store_true", help="Préparer la partie existante avec sa vallée et ses évents.")
    parser.add_argument("--brume", action="store_true", help="Copier Venera ISS vers une nouvelle partie Brume.")
    parser.add_argument("--legacy-mod", type=Path)
    parser.add_argument("--mod", type=Path, default=ROOT / "Mod")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    legacy = args.legacy_mod or Path(os.environ["APPDATA"]) / "SpaceEngineers/Mods" / (ISS_MOD if args.brume else OLD_MOD)
    output = args.output or ROOT / "artifacts" / ("venus-volcans" if args.volcans else "venus-brume" if args.brume else "venus-venera")
    print(json.dumps(stage(args.source, legacy, args.mod, output, brume=args.brume, volcans=args.volcans), indent=2))
