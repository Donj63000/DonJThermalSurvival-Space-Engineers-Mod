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
WORLD = "Monde vide - Venus Magellan"
MOD = "DonJThermalSurvivalVenusMagellan"
OLD_MOD = "DonJThermalSurvival"
PLANET = "DonJVenusReliefs"
MAPS = Path("Data/PlanetDataFiles") / PLANET
SECTOR = "SANDBOX_0_0_0_.sbs"
TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
CORE, FADE = 250.0, 500.0
FALLOFF = 10.15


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
    for entity in sector.find("SectorObjects"):
        if entity.get(TYPE) != "MyObjectBuilder_CubeGrid":
            continue
        pose = entity.find("PositionAndOrientation")
        offset = xyz(pose.find("Position")) - center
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
        return vectors, {"edited_cells": 0, "edited_sites": 0, "grids": [], "center_m": center.tolist()}
    if not len(vectors) or not np.all(np.isfinite(norms) & (norms > 0)):
        raise ValueError("Aucun site de surface fiable à protéger.")
    sites = vectors * (radius / norms[:, None])
    tree = cKDTree(sites[:len(edits)])
    neighbors = tree.sparse_distance_matrix(tree, 2 * CORE, output_type="coo_matrix")
    groups = int(connected_components(neighbors, directed=False, return_labels=False))
    return sites, {"edited_cells": len(edits), "edited_sites": groups,
                   "grids": grids, "center_m": center.tolist()}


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


def blend_face(face, size, sites, radius, old_maps, new_maps):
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
        if affected.any():
            if mode == "I;16":
                w = weight[affected]
                current[affected] = np.rint(old[affected] * w + current[affected] * (1 - w))
            else:
                # Les identifiants sont discrets. Je décale la limite avec une
                # variation continue en 3D sans créer d'indice intermédiaire.
                rows, cols = np.nonzero(affected)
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


def protect_maps(legacy, staged, sites, radius):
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
        pixels, core, total = blend_face(face, size, sites, radius, old_maps, new_maps)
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
    index.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return coverage


def replace_once(data, before, after):
    if data.count(before) != 1:
        raise ValueError("Champ XML manquant ou ambigu dans la sauvegarde.")
    return data.replace(before, after)


def update_config(path):
    # Je préserve les octets des autres réglages, mods, identités et inventaires.
    data = path.read_bytes()
    root = ET.fromstring(data)
    mods = root.findall("Mods/ModItem")
    local = [m for m in mods if m.findtext("Name") == OLD_MOD]
    if (len(local) != 1 or local[0].findtext("PublishedFileId", "0") != "0"
            or any(m.findtext("Name") == MOD for m in mods)):
        raise ValueError("Référence au mod local absente ou ambiguë.")
    for template, before, after in (
        ("<SessionName>{}</SessionName>", escape(root.findtext("SessionName")), WORLD),
        ('<ModItem FriendlyName="{}">', OLD_MOD, MOD),
        ("<Name>{}</Name>", OLD_MOD, MOD),
    ):
        data = replace_once(data, template.format(before).encode(), template.format(after).encode())
    ET.fromstring(data)
    path.write_bytes(data)


def update_sector(path, planet):
    data = path.read_bytes()
    anchor = f'<EntityId>{planet.findtext("EntityId")}</EntityId>'.encode()
    start = data.index(anchor)
    end = data.index(b"</MyObjectBuilder_EntityBase>", start)
    before = f'<GravityFalloff>{planet.findtext("GravityFalloff")}</GravityFalloff>'.encode()
    after = f"<GravityFalloff>{FALLOFF}</GravityFalloff>".encode()
    result = data[:start] + replace_once(data[start:end], before, after) + data[end:]
    # Je vérifie que l'unique changement de l'arbre XML concerne bien Venus.
    expected = deepcopy(planet)
    expected.find("GravityFalloff").text = str(FALLOFF)
    check = find_venus(ET.fromstring(result))
    if ET.tostring(check) != ET.tostring(expected):
        raise ValueError("Le changement de gravité cible une autre entité.")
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


def gravity_offset(data, sector):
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
    offset = None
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
                offset = start
    if offset is None:
        raise ValueError("Champ de gravité de Venus introuvable.")
    return offset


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
        start = gravity_offset(original, sector)
        result = original[:start] + struct.pack("<f", FALLOFF) + original[start + 4:]
        if gravity_offset(result, ET.parse(copied / SECTOR).getroot()) != start:
            raise ValueError("Le champ de gravité a changé d'emplacement.")
    except (ValueError, TypeError, OverflowError, struct.error) as error:
        return {"mode": "xml", "reason": str(error)}
    with (copied / cache.name).open("xb") as stream:
        stream.write(result)
    return {"mode": "sbsB5", "gravity_offset": start, "bytes": len(result)}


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


def inventory(directory):
    return {p.relative_to(directory): base.sha256_file(p) for p in directory.rglob("*")
            if p.is_file() and p.relative_to(directory).parts[0] != "Backup"}


def stage(source, legacy, mod, destination):
    source, legacy, mod, destination = (Path(p).resolve() for p in (source, legacy, mod, destination))
    for folder in (source, legacy, mod):
        if destination.is_relative_to(folder):
            raise ValueError("La destination doit être indépendante des sources.")
    if destination.exists():
        raise FileExistsError(destination)
    check_definition(legacy, mod)
    before = inventory(source)
    sector = ET.parse(source / SECTOR).getroot()
    planet = find_venus(sector)
    sites, report = protected_positions(source, sector, planet)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix="venus-") as work:
        out = Path(work) / "staging"
        copied, staged = out / "Saves" / WORLD, out / "Mods" / MOD
        shutil.copytree(source, copied, ignore=lambda p, names: {
            n for n in names if Path(p) == source and n.lower() in ("backup", SECTOR.lower() + "b5")})
        shutil.copytree(mod, staged)
        # Le moteur cherche les données thermiques sous le nom du dossier de mod.
        storage = copied / "Storage"
        old_storage = storage / (OLD_MOD + "_DonJThermal")
        new_storage = storage / (MOD + "_DonJThermal")
        if old_storage.is_dir():
            old_storage.rename(new_storage)
        for name in ("Sandbox.sbc", "Sandbox_config.sbc"):
            update_config(copied / name)
        update_sector(copied / SECTOR, planet)
        report["sector_cache"] = stage_cache(source, copied, sector)
        report["faces"] = protect_maps(legacy, staged, sites, float(planet.findtext("Radius")))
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
        report.update({"world": WORLD, "mod": MOD, "gravity_falloff": FALLOFF,
                       "entity_id": planet.findtext("EntityId"), "storage": planet.findtext("StorageName")})
        (out / "migration.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        out.rename(destination)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Dossier de la sauvegarde à copier.")
    parser.add_argument("--legacy-mod", type=Path, default=Path(os.environ["APPDATA"]) / "SpaceEngineers/Mods" / OLD_MOD)
    parser.add_argument("--mod", type=Path, default=ROOT / "Mod")
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/venus-world")
    args = parser.parse_args()
    print(json.dumps(stage(args.source, args.legacy_mod, args.mod, args.output), indent=2))
