import gzip
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

from tools import venus_world as world


def varint(number):
    value = number % (1 << 64)
    data = bytearray()
    while value >= 128:
        data.append((value & 127) | 128)
        value >>= 7
    data.append(value)
    return bytes(data)


def field(number, wire, value):
    if wire == 2:
        value = varint(len(value)) + value
    elif wire == 0:
        value = varint(value)
    elif wire == 5:
        value = struct.pack("<f", value)
    elif wire == 1:
        value = struct.pack("<d", value)
    return varint(number * 8 + wire) + value


def sector_cache(entity_id=-42, storage=b"venus", generator=world.PLANET.encode(), seed=12345,
                 extra=b"", duplicate=False, app_version=1211019, tag=102104, falloff=2.0):
    def entity(identifier, position, payload, name=b""):
        coords = b"".join(field(t, 1, x) for t, x in zip((1, 4, 7), position))
        body = payload + field(1, 0, identifier) + field(10, 2, field(1, 2, coords))
        if name:
            body += field(7, 2, name)
        return field(4, 2, field(94866, 2, body))

    # Le même exposant se retrouve ailleurs dans le cache, y compris dans
    # un champ inconnu dont le contenu imite une définition de planète.
    props = (field(10, 5, 60000) + field(16, 5, 105000) + field(19, 5, 59970.2539)
             + field(22, 5, 60118.99) + field(31, 5, falloff) + field(40, 5, 0.9041794)
             + field(52, 2, generator) + field(55, 0, seed) + extra)
    venus = field(83054, 2, field(tag, 2, props) + field(1, 2, storage))
    other = field(83054, 2, field(102104, 2, field(52, 2, b"Other") + field(31, 5, 2))
                  + field(1, 2, b"other"))
    objects = entity(2, (0, 0, 0), other)
    objects += entity(entity_id, (-65536,) * 3, venus, b"Venus42") * (2 if duplicate else 1)
    objects += entity(77, (0, 0, -60000), field(98616, 2, props))
    sector = field(1, 2, b"".join(field(t, 0, 0) for t in (1, 4, 7)))
    return field(115731, 2, sector + objects + field(10, 0, app_version))


def voxel_data(seed=12345, edited=True):
    # Deux modifications au même endroit et une cellule d'un autre site.
    # Le nœud du niveau 10 contient aussi un horodatage hors taille déclarée.
    provider = struct.pack("<IqqdB", 10042, 1, seed, 60000, len(world.PLANET)) + world.PLANET.encode()
    data = b"\x06Octree\x02\x0a\x00\x01\x01\x11" + struct.pack("<4IB", 4, 131072, 131072, 131072, 0)
    data += bytes((9, 2, len(provider))) + provider
    data += bytes((3, 2, 17)) + struct.pack("<Q9xH", 5 << 60, 321)
    cells = ((6, 7846), (8, 7846), (6, 346)) if edited else ()
    for kind, x in cells:
        key = (x << 40) | (4096 << 20) | 4096
        data += bytes((kind, 3, 8)) + struct.pack("<Q", key)
    return data + b"\xff\xff\x03\x00\x00"


def sample_mod(root, old):
    directory = root / world.MAPS
    directory.mkdir(parents=True)
    (root / "Data" / (world.PLANET + ".sbc")).write_text(f"""
    <Definitions><Definition><Id><SubtypeId>{world.PLANET}</SubtypeId></Id>
    <FolderName>{world.PLANET}</FolderName><SurfaceGravity>0.904179409</SurfaceGravity>
    <HillParams Min="-0.0005" Max="0.002"/>
    <GravityFalloffPower>{2 if old else 10.15}</GravityFalloffPower>
    </Definition></Definitions>""", encoding="utf-8")
    for face in world.base.FACE_NAMES:
        height = np.full((41, 41), 2000 if old else 60000, dtype=np.uint16)
        mat = np.zeros((41, 41, 3), dtype=np.uint8)
        mat[..., 0] = 10 if old else 80
        Image.fromarray(height).save(directory / f"{face}.png")
        Image.fromarray(mat).save(directory / f"{face}_mat.png")
    metadata = {"planet_subtype": world.PLANET, "heightmap_resolution": 41,
                "files": {p.name: world.base.sha256_file(p) for p in directory.glob("*.png")}}
    (directory / "provenance.json").write_text(json.dumps(metadata), encoding="utf-8")


class VenusWorldTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.legacy = self.root / "old"
        self.mod = self.root / "new"
        self.out = self.root / "staging"
        self.voxels = self.source / "venus.vx2"
        self.voxels.write_bytes(gzip.compress(voxel_data()))

    def prepare_world(self):
        sample_mod(self.legacy, True)
        sample_mod(self.mod, False)
        for name in ("Sandbox.sbc", "Sandbox_config.sbc"):
            (self.source / name).write_bytes(b'<World><SessionName>Test &amp; base</SessionName>\r\n'
                b'<Mods><ModItem FriendlyName="DonJThermalSurvival"><Name>DonJThermalSurvival</Name>'
                b'</ModItem><ModItem><Name>other</Name></ModItem></Mods></World>')
        (self.source / world.SECTOR).write_text(f"""
        <Sector xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
        <Position><X>0</X><Y>0</Y><Z>0</Z></Position><AppVersion>1211019</AppVersion>
        <SectorObjects>
          <MyObjectBuilder_EntityBase xsi:type="MyObjectBuilder_Planet">
            <EntityId>2</EntityId><PlanetGenerator>Other</PlanetGenerator>
            <StorageName>other</StorageName>
            <PositionAndOrientation><Position x="0" y="0" z="0"/></PositionAndOrientation>
            <GravityFalloff>2</GravityFalloff>
          </MyObjectBuilder_EntityBase>
          <MyObjectBuilder_EntityBase xsi:type="MyObjectBuilder_Planet">
            <EntityId>-42</EntityId><PlanetGenerator>{world.PLANET}</PlanetGenerator>
            <Name>Venus42</Name><AtmosphereRadius>105000</AtmosphereRadius>
            <MinimumSurfaceRadius>59970.2539</MinimumSurfaceRadius>
            <MaximumHillRadius>60118.99</MaximumHillRadius><SurfaceGravity>0.9041794</SurfaceGravity>
            <PositionAndOrientation><Position x="-65536" y="-65536" z="-65536"/></PositionAndOrientation>
            <StorageName>venus</StorageName><Seed>12345</Seed><Radius>60000</Radius>
            <ContentChanged>true</ContentChanged><GravityFalloff>2</GravityFalloff>
          </MyObjectBuilder_EntityBase>
          <MyObjectBuilder_EntityBase xsi:type="MyObjectBuilder_CubeGrid">
            <EntityId>77</EntityId><GridSizeEnum>Large</GridSizeEnum>
            <PositionAndOrientation><Position x="0" y="0" z="-60000"/>
              <Orientation><X>0</X><Y>0</Y><Z>0</Z><W>1</W></Orientation></PositionAndOrientation>
            <CubeBlocks><Block><Min x="1200" y="0" z="0"/></Block></CubeBlocks>
          </MyObjectBuilder_EntityBase>
        </SectorObjects></Sector>""", encoding="utf-8")
        (self.source / (world.SECTOR + "B5")).write_bytes(b"old")
        storage = self.source / "Storage" / (world.OLD_MOD + "_DonJThermal")
        storage.mkdir(parents=True)
        (storage / "ThermalState0.xml").write_bytes(b"<state/>")
        (storage / "ThermalConfiguration.xml").write_bytes(b"<config/>")
        (self.source / "Backup").mkdir()
        (self.source / "Backup/old").write_bytes(b"backup")

    def test_cells_and_storage_coordinates(self):
        size, points = world.read_voxels(self.voxels, 12345, 60000)
        self.assertEqual(size, 131072)
        np.testing.assert_array_equal(points, [[-59992, 8, 8], [60008, 8, 8]])
        with self.assertRaisesRegex(ValueError, "graine"):
            world.read_voxels(self.voxels, 9999, 60000)
        for data in (b"bad", voxel_data()[:-2], voxel_data() + b"extra"):
            self.voxels.write_bytes(gzip.compress(data))
            with self.assertRaises(ValueError):
                world.read_voxels(self.voxels, 12345, 60000)

    def test_only_the_gravity_float_changes_in_a_matched_binary_sector(self):
        self.prepare_world()
        original = sector_cache()
        cache = self.source / (world.SECTOR + "B5")
        cache.write_bytes(original)
        report = world.stage(self.source, self.legacy, self.mod, self.out)
        self.assertEqual(report["sector_cache"]["mode"], "sbsB5")
        copied = self.out / "Saves" / world.WORLD
        emitted = (copied / cache.name).read_bytes()
        self.assertEqual(cache.read_bytes(), original)
        self.assertEqual(len(emitted), len(original))
        start = report["sector_cache"]["gravity_offset"]
        differences = [i for i, (a, b) in enumerate(zip(emitted, original)) if a != b]
        self.assertEqual(differences, list(range(start, start + 4)))
        self.assertEqual(emitted[start:start+4], struct.pack("<f", 10.15))
        self.assertEqual(world.gravity_offset(emitted, ET.parse(copied / world.SECTOR).getroot()), start)

    def test_stale_absent_unknown_or_ambiguous_cache_uses_only_xml(self):
        self.prepare_world()
        sector = ET.parse(self.source / world.SECTOR).getroot()
        copied = self.root / "copy"
        copied.mkdir()
        (copied / world.SECTOR).write_bytes((self.source / world.SECTOR).read_bytes())
        world.update_sector(copied / world.SECTOR, world.find_venus(sector))
        cache = self.source / (world.SECTOR + "B5")
        cache.unlink()
        self.assertEqual(world.stage_cache(self.source, copied, sector)["mode"], "xml")
        for data in (sector_cache()[:-1], sector_cache() + b"\x00", gzip.compress(sector_cache()),
                     sector_cache() * 2, sector_cache(duplicate=True), sector_cache(tag=102103),
                     sector_cache(storage=b"another"), sector_cache(generator=b"Another"),
                     sector_cache(seed=12346), sector_cache(entity_id=-43), sector_cache(falloff=7),
                     sector_cache(app_version=1211020), sector_cache(extra=field(31, 5, 2)),
                     sector_cache().replace(b"Venus42", b"Venus43")):
            cache.write_bytes(data)
            self.assertEqual(world.stage_cache(self.source, copied, sector)["mode"], "xml")
            self.assertFalse((copied / cache.name).exists())
        cache.write_bytes(sector_cache())
        os.utime(cache, (1_500_000_000, 1_500_000_000))
        self.assertEqual(world.stage_cache(self.source, copied, sector)["mode"], "xml")
        self.assertFalse((copied / cache.name).exists())

    def test_height_blend_is_smooth_and_matches_the_next_cube_face(self):
        radius = 5000
        mask = world.surface_mask("front", 101, [[0, 0, -radius]], radius)
        self.assertTrue(np.all(mask[50, 48:53] == 1))
        self.assertTrue(np.all(np.diff(mask[50, 52:59]) < 0))
        self.assertAlmostEqual(mask[50, 55], 0.5, delta=0.01)
        self.assertEqual(mask[50, 58], 0)
        edge = [[radius / np.sqrt(2), 0, -radius / np.sqrt(2)]]
        front = world.surface_mask("front", 101, edge, radius)
        left = world.surface_mask("left", 101, edge, radius)
        self.assertEqual(front[50, 0], 1)
        np.testing.assert_array_equal(front[:, 0], left[:, -1])

    def test_stage_preserves_edits_grids_and_other_planets(self):
        self.prepare_world()
        before = {p: world.inventory(p) for p in (self.source, self.legacy, self.mod)}
        report = world.stage(self.source, self.legacy, self.mod, self.out)
        self.assertEqual(report["edited_cells"], 2)
        self.assertEqual(report["edited_sites"], 2)
        self.assertEqual(report["grids"], ["77"])
        copied = self.out / "Saves" / world.WORLD
        self.assertFalse((copied / "Backup").exists())
        self.assertFalse((copied / (world.SECTOR + "B5")).exists())
        self.assertEqual((copied / "venus.vx2").read_bytes(), self.voxels.read_bytes())
        for name in ("Sandbox.sbc", "Sandbox_config.sbc"):
            config = ET.parse(copied / name)
            self.assertEqual(config.findtext("SessionName"), world.WORLD)
            self.assertEqual([m.findtext("Name") for m in config.findall("Mods/ModItem")],
                             [world.MOD, "other"])
        state = copied / "Storage" / (world.MOD + "_DonJThermal")
        self.assertEqual((state / "ThermalState0.xml").read_bytes(), b"<state/>")
        self.assertEqual((state / "ThermalConfiguration.xml").read_bytes(), b"<config/>")
        old = (self.source / world.SECTOR).read_bytes()
        self.assertEqual((copied / world.SECTOR).read_bytes(),
                         old.replace(b"true</ContentChanged><GravityFalloff>2",
                                     b"true</ContentChanged><GravityFalloff>10.15"))
        maps = self.out / "Mods" / world.MOD / world.MAPS
        manifest = json.loads((maps / "provenance.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["pixels_by_material"], {"10": 4, "80": 6 * 41**2 - 4})
        for name, digest in manifest["files"].items():
            self.assertEqual(world.base.sha256_file(maps / name), digest)
        for face, col in (("left", 20), ("right", 20), ("front", 20), ("front", 19)):
            with Image.open(maps / (face + ".png")) as im:
                self.assertEqual(im.getpixel((col, 20)), 2000)
                self.assertEqual(im.getpixel((0, 0)), 60000)
            with Image.open(maps / (face + "_mat.png")) as im:
                self.assertEqual(im.getpixel((col, 20)), (10, 0, 0))
        for path, hashes in before.items():
            self.assertEqual(world.inventory(path), hashes)
        with self.assertRaises(FileExistsError):
            world.stage(self.source, self.legacy, self.mod, self.out)

    def test_unmodified_planet_without_surface_grids_uses_the_complete_new_maps(self):
        self.prepare_world()
        self.voxels.write_bytes(gzip.compress(voxel_data(edited=False)))
        path = self.source / world.SECTOR
        data = path.read_bytes().replace(b'z="-60000"', b'z="-120000"')
        path.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "excavation"):
            world.stage(self.source, self.legacy, self.mod, self.out)
        path.write_bytes(data.replace(b"<ContentChanged>true", b"<ContentChanged>false"))
        report = world.stage(self.source, self.legacy, self.mod, self.out)
        self.assertEqual(report["edited_cells"], 0)
        self.assertEqual(report["faces"], {})
        self.assertEqual(world.inventory(self.out / "Mods" / world.MOD), world.inventory(self.mod))

    def test_protection_requires_the_original_maps_even_in_a_different_folder(self):
        self.prepare_world()
        before = world.inventory(self.source)
        # Je simule un mod déjà mis à jour dont seule la définition est restée ancienne.
        for path in (self.mod / world.MAPS).iterdir():
            (self.legacy / world.MAPS / path.name).write_bytes(path.read_bytes())
        with self.assertRaisesRegex(ValueError, "anciennes cartes"):
            world.stage(self.source, self.legacy, self.mod, self.out)
        self.assertFalse(self.out.exists())
        self.assertEqual(world.inventory(self.source), before)

    def test_refuse_unsafe_destination_ambiguous_planet_or_bad_maps(self):
        self.prepare_world()
        with self.assertRaisesRegex(ValueError, "indépendante"):
            world.stage(self.source, self.legacy, self.mod, self.source / "new")
        path = self.source / world.SECTOR
        old = path.read_bytes()
        path.write_bytes(old.replace(b"Other", world.PLANET.encode()))
        with self.assertRaisesRegex(ValueError, "exactement une"):
            world.stage(self.source, self.legacy, self.mod, self.out)
        path.write_bytes(old)
        (self.legacy / world.MAPS / "front.png").write_bytes(b"corrupted")
        with self.assertRaisesRegex(ValueError, "Empreinte"):
            world.stage(self.source, self.legacy, self.mod, self.out)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
