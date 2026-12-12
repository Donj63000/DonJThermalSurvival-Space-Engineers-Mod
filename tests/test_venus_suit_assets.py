import hashlib
import json
from pathlib import Path
import struct
import unittest
import xml.etree.ElementTree as ET

import numpy as np

from test_venus_assets import read_dds_levels
from test_venus_surface import read_bc7_levels
from test_venus_suit_mwm import Cursor, read_blocks, stream_array


ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "Mod"
SUBTYPE = "DonJVenusReinforcedSuit"
MODELS = MOD / "Models/Characters" / SUBTYPE


def read_parts(block):
    cursor = Cursor(block)
    parts = []
    for _ in range(cursor.read("i")[0]):
        cursor.read("i")
        count, = cursor.read("i")
        indices = np.array(cursor.read(f"{count}i"))
        if cursor.read("B") != (1,):
            raise ValueError("Skinned mesh part has no material descriptor.")
        name = cursor.string()
        textures = {cursor.string(): cursor.string() for _ in range(cursor.read("i")[0])}
        user_data = {cursor.string(): cursor.string() for _ in range(cursor.read("i")[0])}
        technique = cursor.string()
        parts.append({"name": name, "indices": indices, "textures": textures,
                      "user_data": user_data, "technique": technique})
    if cursor.stream.read():
        raise ValueError("Unexpected material data after mesh parts.")
    return parts


class VenusSuitAssetsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((MODELS / "assets.json").read_text(encoding="utf-8"))
        cls.rig = json.loads((ROOT / "tools/assets/venus_suit_rig.json").read_text(encoding="utf-8"))
        cls.character = ET.parse(MOD / "Data/DonJVenusCharacter.sbc").getroot().find("Characters/Character")
        cls.paths = [MODELS / (SUBTYPE + suffix + ".mwm") for suffix in ("", "_LOD1", "_LOD2", "_LOD3")]
        cls.blocks = [read_blocks(path) for path in cls.paths]
        cls.parts = [read_parts(blocks["MeshParts"]) for blocks in cls.blocks]

    def test_manifest_covers_complete_installed_asset_set(self):
        files = self.manifest["files"]
        expected = {path.relative_to(MOD).as_posix() for path in self.paths}
        expected.update("Textures/DonJVenusSuit/Suit_" + suffix + ".dds" for suffix in ("cm", "ng", "add"))
        expected.add("Textures/GUI/Icons/" + SUBTYPE + ".dds")
        self.assertEqual(set(files), expected)
        self.assertEqual(len(files), 8)
        self.assertEqual(self.manifest["character_subtype"], SUBTYPE)
        self.assertEqual(self.manifest["rig_source_sha256"], self.rig["source"]["sha256"])
        for relative, expected_file in files.items():
            with self.subTest(path=relative):
                path = MOD / relative
                self.assertEqual(path.stat().st_size, expected_file["bytes"])
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected_file["sha256"])
        self.assertEqual(self.character.findtext("Id/SubtypeId"), SUBTYPE)
        for field in ("Model", "Icon"):
            self.assertIn(self.character.findtext(field).replace("\\", "/"), files)

    def test_lod_chain_uses_real_reduced_geometry_and_existing_links(self):
        cursor = Cursor(self.blocks[0]["LODs"])
        self.assertEqual(cursor.read("i"), (3,))
        for index, distance in enumerate((25.0, 65.0, 140.0), 1):
            self.assertEqual(cursor.read("f")[0], distance)
            self.assertEqual(MOD / cursor.string().replace("\\", "/"), self.paths[index])
            self.assertEqual(cursor.string(), "")
        self.assertEqual(cursor.stream.read(), b"")
        reports = {item["file"]: item for item in self.manifest["models"]}
        self.assertEqual(len(reports), 4)
        previous = None
        for path, blocks, parts in zip(self.paths, self.blocks, self.parts):
            with self.subTest(path=path.name):
                triangles, vertices = struct.unpack_from("<ii", blocks["ModelInfo"])
                report = reports[path.relative_to(MOD).as_posix()]
                self.assertEqual(triangles, report["triangles"])
                self.assertEqual(vertices, report["vertices"])
                self.assertEqual(triangles * 3, sum(len(part["indices"]) for part in parts))
                self.assertEqual(vertices, len(stream_array(blocks["Vertices"], "<f2", 4)))
                self.assertGreater(triangles, 0)
                if previous is not None:
                    self.assertLess(triangles, previous)
                    self.assertEqual(struct.unpack_from("<i", blocks["LODs"])[0], 0)
                previous = triangles

    def test_every_lod_preserves_native_rig_and_embedded_ragdoll(self):
        self.assertEqual(len(self.rig["bones"]), 81)
        ragdoll = (ROOT / "tools/assets" / self.rig["ragdoll"]["file"]).read_bytes()
        self.assertEqual(hashlib.sha256(ragdoll).hexdigest(), self.rig["ragdoll"]["sha256"])
        for path, blocks in zip(self.paths, self.blocks):
            with self.subTest(path=path.name):
                bones = Cursor(blocks["Bones"])
                self.assertEqual(bones.read("i"), (81,))
                for expected in self.rig["bones"]:
                    self.assertEqual(bones.string(), expected["name"])
                    self.assertEqual(bones.read("i")[0], expected["parent"])
                    actual = np.array(bones.read("16f"), dtype="<f4").view("<u4")
                    expected_matrix = np.array(expected["transform"], dtype="<f4").view("<u4")
                    np.testing.assert_array_equal(actual, expected_matrix)
                self.assertEqual(bones.stream.read(), b"")
                self.assertEqual(struct.unpack_from("<i", blocks["HavokCollisionGeometry"])[0], len(ragdoll))
                self.assertEqual(blocks["HavokCollisionGeometry"][4:], ragdoll)

    def test_skinned_materials_fit_renderer_palettes_and_resolve_textures(self):
        required = {"ColorMetalTexture", "NormalGlossTexture", "AddMapsTexture"}
        for path, blocks, parts in zip(self.paths, self.blocks, self.parts):
            indices = stream_array(blocks["BlendIndices"], "<i4", 4)
            weights = stream_array(blocks["BlendWeights"], "<f4", 4)
            self.assertEqual(len(indices), len(stream_array(blocks["Vertices"], "<f2", 4)))
            self.assertTrue(np.all(weights >= 0))
            np.testing.assert_allclose(weights.sum(axis=1), 1.0, atol=1e-5)
            self.assertTrue(np.all((indices >= 0) & (indices < 81)))
            claimed = set()
            self.assertEqual(len(parts), 7)
            for part in parts:
                with self.subTest(path=path.name, material=part["name"]):
                    self.assertEqual(part["technique"], "SKINNED")
                    self.assertTrue(required.issubset(part["textures"]))
                    for texture in part["textures"].values():
                        relative = texture.replace("\\", "/")
                        self.assertIn(relative, self.manifest["files"])
                        self.assertTrue((MOD / relative).is_file())
                    vertices = np.unique(part["indices"])
                    self.assertFalse(claimed.intersection(vertices.tolist()))
                    claimed.update(vertices.tolist())
                    used = np.unique(indices[vertices][weights[vertices] > 0])
                    self.assertLessEqual(len(used), 60)
                    self.assertGreater(len(used), 0)

    def test_first_person_hides_helmet_without_hiding_hands_and_body(self):
        hidden = {item.text for item in self.character.findall("MaterialsDisabledIn1st/Material")}
        self.assertTrue({"DonJVenusHelmet", "DonJVenusVisor", "DonJVenusCollar", "DonJVenusLightsHead"}.issubset(hidden))
        visible = {"DonJVenusArmor", "DonJVenusJoint", "DonJVenusPack"}
        self.assertFalse(hidden.intersection(visible))
        self.assertEqual(self.character.findtext("EnableFirstPersonView"), "true")
        for path, parts in zip(self.paths, self.parts):
            with self.subTest(path=path.name):
                names = {part["name"] for part in parts}
                self.assertTrue(hidden.issubset(names))
                self.assertTrue(visible.issubset(names))

    def test_panoramic_visor_wraps_both_temples_and_follows_glass_bone(self):
        glass = [bone["name"] for bone in self.rig["bones"]].index("SE_RigHelmetGlassBone")
        for path, blocks, parts in zip(self.paths, self.blocks, self.parts):
            with self.subTest(path=path.name):
                visor = next(part for part in parts if part["name"] == "DonJVenusVisor")
                vertices = np.unique(visor["indices"])
                indices = stream_array(blocks["BlendIndices"], "<i4", 4)[vertices]
                weights = stream_array(blocks["BlendWeights"], "<f4", 4)[vertices]
                self.assertEqual(set(indices[weights > 0]), {glass})

                packed = stream_array(blocks["Vertices"], "<f2", 4)[vertices].astype(float)
                x, y, z = (packed[:, :3] * packed[:, 3:]).T
                self.assertGreater(np.ptp(x), 0.23)
                self.assertGreater(np.ptp(y), 0.10)
                # Je vérifie le galbe de face, sans confondre l'épaisseur d'un boîtier avec la courbure.
                centre = z[np.abs(x) < 0.03]
                self.assertGreater(centre.size, 0)
                for side in (-1, 1):
                    temple = z[side * x > 0.95 * np.max(side * x)]
                    self.assertGreater(temple.min() - centre.min(), 0.04)

    def test_visor_uses_one_continuous_upright_gold_gradient(self):
        for path, blocks, parts in zip(self.paths, self.blocks, self.parts):
            with self.subTest(path=path.name):
                visor = next(part for part in parts if part["name"] == "DonJVenusVisor")
                vertices = np.unique(visor["indices"])
                packed = stream_array(blocks["Vertices"], "<f2", 4)[vertices].astype(float)
                xyz = packed[:, :3] * packed[:, 3:]
                uv = stream_array(blocks["TexCoords0"], "<f2", 2)[vertices].astype(float)
                self.assertTrue(np.all(np.floor(uv * 4) == (1, 3)))
                # Même position sur deux faces voisines, mêmes UV, y compris au centre de la visière.
                self.assertEqual(len(np.unique(xyz, axis=0)), len(np.unique(np.column_stack((xyz, uv)), axis=0)))
                for coordinate, channel in zip(xyz[:, :2].T, uv.T):
                    self.assertGreater(channel[coordinate.argmin()], channel[coordinate.argmax()])

    def test_cyan_lights_are_present_on_helmet_and_pack_at_every_lod(self):
        for path, blocks, parts in zip(self.paths, self.blocks, self.parts):
            uv = stream_array(blocks["TexCoords0"], "<f2", 2)
            cyan = np.all(np.floor(uv * 4) == (0, 3), axis=1)
            for name in ("DonJVenusLightsHead", "DonJVenusPack"):
                with self.subTest(path=path.name, material=name):
                    part = next(part for part in parts if part["name"] == name)
                    triangles = part["indices"].reshape(-1, 3)
                    self.assertTrue(np.any(np.all(cyan[triangles], axis=1)))

    def test_packed_faces_stay_inside_one_tile_and_keep_their_area(self):
        for path, blocks, parts in zip(self.paths, self.blocks, self.parts):
            with self.subTest(path=path.name):
                packed = stream_array(blocks["Vertices"], "<f2", 4).astype(float)
                xyz = packed[:, :3] * packed[:, 3:]
                uv = stream_array(blocks["TexCoords0"], "<f2", 2).astype(float)
                faces = np.concatenate([part["indices"] for part in parts]).reshape(-1, 3)
                # Aucun triangle ne doit interpoler entre deux matériaux de l'atlas.
                self.assertTrue(np.all((uv >= 0) & (uv < 1)))
                self.assertTrue(np.all(np.ptp(np.floor(uv[faces] * 4), axis=1) == 0))
                a, b, c = xyz[faces].transpose(1, 0, 2)
                self.assertTrue(np.all(np.linalg.norm(np.cross(b - a, c - a), axis=1) > 0))

    def test_character_attachment_animation_and_finger_bones_exist(self):
        names = {bone["name"] for bone in self.rig["bones"]}
        self.assertEqual(self.character.findtext("Skeleton"), "Humanoid")
        self.assertEqual(self.character.findtext("AnimationController"), "Default_Astronaut")
        for node in self.character:
            if node.tag.endswith("Bone") or node.tag.endswith("BoneName"):
                with self.subTest(field=node.tag):
                    self.assertIn(node.text, names)
        for node in self.character.findall(".//BoneSet/Bones"):
            self.assertTrue(set(node.text.split()).issubset(names))
        required_pins = {"HeadDummy", "ThirdCameraDummy", "LeftLightDummy", "RightLightDummy",
                         "SE_RigL_Weapon_pin", "SE_RigR_Weapon_pin", "MagazineDummy_01", "SE_RigSpine4"}
        self.assertTrue(required_pins.issubset(names))
        indices = stream_array(self.blocks[0]["BlendIndices"], "<i4", 4)
        weights = stream_array(self.blocks[0]["BlendWeights"], "<f4", 4)
        weighted = {self.rig["bones"][index]["name"] for index in np.unique(indices[weights > 0])}
        for side in ("L", "R"):
            for finger in ("Thumb", "Index", "Middle", "Ring", "Little"):
                for segment in (1, 2, 3):
                    name = f"SE_Rig{side}_{finger}_{segment}"
                    self.assertIn(name, names)
                    self.assertIn(name, weighted)

    def test_pbr_textures_and_character_icon_have_complete_mip_chains(self):
        for relative in self.manifest["files"]:
            if not relative.endswith(".dds"):
                continue
            with self.subTest(path=relative):
                is_icon = "/Icons/" in relative
                if is_icon:
                    levels = read_dds_levels(MOD / relative)
                else:
                    texture_format, levels = read_bc7_levels(MOD / relative)
                    self.assertEqual(texture_format, 98 if relative.endswith("_ng.dds") else 99)
                expected_size = (512, 512) if is_icon else (2048, 2048)
                self.assertEqual(levels[0].size, expected_size)
                self.assertEqual(levels[-1].size, (1, 1))
                self.assertEqual(len(levels), 10 if expected_size[0] == 512 else 12)
                if is_icon:
                    alpha = np.asarray(levels[0].getchannel("A"))
                    self.assertTrue(np.any(alpha == 0))
                    self.assertTrue(np.any(alpha > 200))


if __name__ == "__main__":
    unittest.main()
