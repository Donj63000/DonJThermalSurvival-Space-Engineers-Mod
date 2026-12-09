import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("venus_suit_mwm", ROOT / "tools/venus_suit_mwm.py")
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


class Cursor:
    def __init__(self, value):
        self.stream = io.BytesIO(value)

    def read(self, format):
        return struct.unpack("<" + format, self.stream.read(struct.calcsize("<" + format)))

    def string(self):
        length = 0
        shift = 0
        while True:
            byte, = self.read("B")
            length |= (byte & 127) << shift
            if byte < 128:
                break
            shift += 7
            if shift > 28:
                raise ValueError("Invalid binary string length.")
        return self.stream.read(length).decode("utf-8")


def read_blocks(path):
    data = path.read_bytes()
    cursor = Cursor(data)
    if cursor.string() != "Debug" or cursor.read("i")[0] != 1 or cursor.string() != "Version:01157001":
        raise ValueError("Unsupported MWM header.")
    count, = cursor.read("i")
    directory = [(cursor.string(), cursor.read("i")[0]) for _ in range(count)]
    if len(set(name for name, _ in directory)) != count:
        raise ValueError("Duplicate tag.")
    blocks = {}
    positions = [position for _, position in directory]
    if positions != sorted(positions) or positions[0] != cursor.stream.tell():
        raise ValueError("Invalid tag index.")
    for index, (tag, start) in enumerate(directory):
        end = directory[index + 1][1] if index + 1 < count else len(data)
        record = Cursor(data[start:end])
        if record.string() != tag:
            raise ValueError("Tag index points at different data.")
        blocks[tag] = record.stream.read()
    return blocks


def stream_array(data, dtype, width):
    count, = struct.unpack_from("<i", data)
    values = np.frombuffer(data, dtype=dtype, offset=4)
    if len(values) != count * width:
        raise ValueError("Mismatched vertex stream length.")
    return values.reshape(count, width)


def fixture():
    vertices = []
    normals = []
    texcoords = []
    indices = []
    for row in range(9):
        for column in range(9):
            vertices.append([column * 0.5 - 2, row * 0.5 - 2, column * 0.025])
            normals.append([-0.05, 0, 1])
            texcoords.append([column / 8, row / 8])
    for row in range(8):
        for column in range(8):
            vertex = row * 9 + column
            indices += [vertex, vertex + 1, vertex + 9, vertex + 1, vertex + 10, vertex + 9]
    child_transform = np.eye(4)
    child_transform[3, :3] = [0.2, 0.3, 0.4]
    return {
        "vertices": vertices, "normals": normals, "texcoords": texcoords,
        "blend_indices": [[0, 1, 0, 0]] * len(vertices),
        "blend_weights": [[0.6, 0.4, 0, 0]] * len(vertices),
        "bones": [{"name": "Root", "parent": -1, "transform": np.eye(4).reshape(-1).tolist()},
                  {"name": "Child", "parent": 0, "transform": child_transform.reshape(-1).tolist()}],
        "parts": [{"name": "DonJVenusPlate", "indices": indices, "textures": {
            "ColorMetalTexture": "Textures/Models/DonJVenusSuit/Plate_cm.dds",
            "NormalGlossTexture": "Textures/Models/DonJVenusSuit/Plate_ng.dds",
            "AddMapsTexture": "Textures/Models/DonJVenusSuit/Plate_add.dds"}}],
        "lods": [{"distance": 25.0, "model": "Models/Characters/DonJVenusSuit/Suit_LOD1.mwm"},
                 {"distance": 70.0, "model": "Models/Characters/DonJVenusSuit/Suit_LOD2.mwm"}],
        "dummies": {"access_" + "é" * 80: {"transform": np.eye(4).reshape(-1).tolist(),
                                            "custom_data": {"role": "validation"}}},
    }


class VenusSuitMwmTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "Suit.mwm"
        self.geometry = fixture()

    def build(self):
        result = BUILDER.write_mwm(self.path, **self.geometry)
        return result, read_blocks(self.path)

    def test_native_vertex_streams_and_local_bind_pose(self):
        result, blocks = self.build()
        self.assertEqual(result["vertices"], 81)
        self.assertEqual(result["triangles"], 128)
        self.assertEqual(len(blocks), 24)
        positions = stream_array(blocks["Vertices"], "<f2", 4).astype(float)
        unpacked = positions[:, :3] * positions[:, 3:4]
        np.testing.assert_allclose(unpacked, self.geometry["vertices"], atol=0.001)
        np.testing.assert_allclose(stream_array(blocks["BlendWeights"], "<f4", 4).sum(axis=1), 1.0)
        bounds = np.frombuffer(blocks["BoundingBox"], dtype="<f4").reshape(2, 3)
        self.assertTrue(np.all(unpacked >= bounds[0]))
        self.assertTrue(np.all(unpacked <= bounds[1]))
        bones = Cursor(blocks["Bones"])
        self.assertEqual(bones.read("i"), (2,))
        self.assertEqual((bones.string(), bones.read("i")[0]), ("Root", -1))
        np.testing.assert_allclose(np.array(bones.read("16f")).reshape(4, 4), np.eye(4))
        self.assertEqual((bones.string(), bones.read("i")[0]), ("Child", 0))
        np.testing.assert_allclose(np.array(bones.read("16f"))[12:15], [0.2, 0.3, 0.4])
        self.assertEqual(bones.stream.read(), b"")

    def test_skin_materials_lods_and_long_utf8_names(self):
        _, blocks = self.build()
        parts = Cursor(blocks["MeshParts"])
        self.assertEqual(parts.read("i"), (1,))
        parts.read("i")
        length, = parts.read("i")
        self.assertEqual(length, 128 * 3)
        actual_indices = np.array(parts.read(f"{length}i")).reshape(-1, 3)
        expected_indices = np.array(self.geometry["parts"][0]["indices"]).reshape(-1, 3)[:, [0, 2, 1]]
        np.testing.assert_array_equal(actual_indices, expected_indices)
        positions = np.array(self.geometry["vertices"])
        faces = positions[actual_indices]
        face_normals = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
        normal_sums = np.array(self.geometry["normals"])[actual_indices].sum(axis=1)
        self.assertTrue(np.all(np.sum(face_normals * normal_sums, axis=1) < 0))
        self.assertEqual(parts.read("B"), (1,))
        self.assertEqual(parts.string(), "DonJVenusPlate")
        textures = {parts.string(): parts.string() for _ in range(parts.read("i")[0])}
        self.assertEqual(textures, self.geometry["parts"][0]["textures"])
        self.assertEqual(parts.read("i"), (0,))
        self.assertEqual(parts.string(), "SKINNED")
        self.assertEqual(parts.stream.read(), b"")
        lods = Cursor(blocks["LODs"])
        self.assertEqual(lods.read("i"), (2,))
        for expected in self.geometry["lods"]:
            self.assertEqual(lods.read("f")[0], expected["distance"])
            self.assertEqual(lods.string(), expected["model"])
            self.assertEqual(lods.string(), "")
        self.assertEqual(lods.stream.read(), b"")
        dummies = Cursor(blocks["Dummies"])
        self.assertEqual(dummies.read("i"), (1,))
        self.assertEqual(dummies.string(), next(iter(self.geometry["dummies"])))

    def test_bvh_covers_every_triangle_with_valid_escape_offsets(self):
        _, blocks = self.build()
        data = Cursor(blocks["ModelBvh"])
        length, = data.read("i")
        self.assertEqual(length, len(blocks["ModelBvh"]) - 4)
        count, = data.read("i")
        lower = np.array(data.read("3f"))
        upper = np.array(data.read("3f"))
        scale = np.array(data.read("3f"))
        self.assertTrue(np.all(lower < upper))
        self.assertTrue(np.all(scale > 0))
        nodes = []
        for _ in range(count):
            indices = data.read(f"{data.read('i')[0]}i")
            minimum = np.array(data.read("3H")) / scale + lower
            maximum = np.array(data.read("3H")) / scale + lower
            nodes.append((indices, minimum, maximum))
        self.assertEqual(data.stream.read(), b"")
        self.assertEqual(nodes[0][0], (-count,))
        positions = stream_array(blocks["Vertices"], "<f2", 4).astype(float)
        positions = positions[:, :3] * positions[:, 3:4]
        triangles = np.array(self.geometry["parts"][0]["indices"]).reshape(-1, 3)
        leaves = []

        def verify(index):
            indices, minimum, maximum = nodes[index]
            self.assertTrue(np.all(minimum <= maximum))
            if indices[0] >= 0:
                self.assertLessEqual(len(indices), 6)
                leaves.extend(indices)
                vertices = positions[triangles[list(indices)]]
                self.assertTrue(np.all(vertices >= minimum - 1e-6))
                self.assertTrue(np.all(vertices <= maximum + 1e-6))
                return index + 1
            self.assertEqual(len(indices), 1)
            right = verify(index + 1)
            end = verify(right)
            self.assertEqual(end, index - indices[0])
            for child in (index + 1, right):
                self.assertTrue(np.all(nodes[child][1] >= minimum - 1e-6))
                self.assertTrue(np.all(nodes[child][2] <= maximum + 1e-6))
            return end

        self.assertEqual(verify(0), count)
        self.assertEqual(sorted(leaves), list(range(len(triangles))))

    def test_output_is_deterministic(self):
        first, _ = self.build()
        before = self.path.read_bytes()
        second, _ = self.build()
        self.assertEqual(before, self.path.read_bytes())
        self.assertEqual(first, second)

    def test_rejects_broken_skinning_and_unsafe_references_before_writing(self):
        mutations = [
            lambda value: value["blend_weights"].__setitem__(0, [0.1, 0, 0, 0]),
            lambda value: value["blend_indices"].__setitem__(0, [2, 0, 0, 0]),
            lambda value: value["bones"][0].__setitem__("parent", 1),
            lambda value: value["vertices"][0].__setitem__(0, float("nan")),
            lambda value: value["parts"][0]["indices"].__setitem__(0, 999),
            lambda value: value["parts"][0]["textures"].__setitem__("ColorMetalTexture", "../Plate.dds"),
            lambda value: value["lods"][1].__setitem__("distance", 10),
            lambda value: value["normals"].__setitem__(0, [0, 0, 0]),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(case=index):
                geometry = copy.deepcopy(self.geometry)
                mutate(geometry)
                with self.assertRaises(ValueError):
                    BUILDER.write_mwm(self.path, **geometry)
                self.assertFalse(self.path.exists())

    def test_rejects_triangles_collapsed_by_native_position_precision(self):
        self.geometry["vertices"][1] = self.geometry["vertices"][0][:]
        self.geometry["vertices"][1][0] += 1e-7
        with self.assertRaisesRegex(ValueError, "half-precision"):
            self.build()
        self.assertFalse(self.path.exists())

    def test_global_bone_indices_are_preserved_for_renderer_palette_remapping(self):
        self.geometry["bones"] = [
            {"name": f"Bone{index}", "parent": index - 1, "transform": np.eye(4).reshape(-1).tolist()}
            for index in range(80)
        ]
        self.geometry["blend_indices"] = [[79, 0, 0, 0]] * 81
        self.geometry["blend_weights"] = [[1, 0, 0, 0]] * 81
        _, blocks = self.build()
        indices = stream_array(blocks["BlendIndices"], "<i4", 4)
        self.assertTrue(np.all(indices[:, 0] == 79))
        self.geometry["blend_indices"] = [[index % 61, 0, 0, 0] for index in range(81)]
        with self.assertRaisesRegex(ValueError, "60 weighted bones"):
            self.build()

    def test_materials_do_not_share_vertices_during_palette_remapping(self):
        self.geometry["bones"] = [
            {"name": f"Bone{index}", "parent": index - 1, "transform": np.eye(4).reshape(-1).tolist()}
            for index in range(80)
        ]
        self.geometry["parts"].append(copy.deepcopy(self.geometry["parts"][0]))
        self.geometry["parts"][1]["name"] = "OtherMaterial"
        with self.assertRaisesRegex(ValueError, "must not share vertices"):
            self.build()

    def test_native_rig_has_compatible_bind_pose_and_camera(self):
        rig = json.loads((ROOT / "tools/assets/venus_suit_rig.json").read_text())
        self.assertEqual(len(rig["bones"]), 81)
        globals = []
        positions = {}
        for index, bone in enumerate(rig["bones"]):
            self.assertTrue(-1 <= bone["parent"] < index)
            local = np.asarray(bone["transform"]).reshape(4, 4)
            world = local if bone["parent"] == -1 else local @ globals[bone["parent"]]
            globals.append(world)
            positions[bone["name"]] = world[3, :3]
        np.testing.assert_allclose(positions["HeadDummy"], [0, 1.63, -0.2], atol=1e-5)
        np.testing.assert_allclose(positions["SE_RigLPalm"], [-0.571603, 1.058718, 0.050308], atol=1e-5)
        np.testing.assert_allclose(positions["SE_RigRPalm"], [0.571601, 1.058720, 0.050309], atol=1e-5)

    def test_native_ragdoll_is_preserved_in_model(self):
        rig = json.loads((ROOT / "tools/assets/venus_suit_rig.json").read_text())
        data = (ROOT / "tools/assets" / rig["ragdoll"]["file"]).read_bytes()
        self.assertEqual(len(data), 16544)
        self.assertEqual(hashlib.sha256(data).hexdigest(), rig["ragdoll"]["sha256"])
        self.geometry["bones"] = rig["bones"]
        self.geometry["havok_data"] = data
        _, blocks = self.build()
        self.assertEqual(struct.unpack_from("<i", blocks["HavokCollisionGeometry"])[0], len(data))
        self.assertEqual(blocks["HavokCollisionGeometry"][4:], data)


if __name__ == "__main__":
    unittest.main()
