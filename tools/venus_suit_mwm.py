import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct

import numpy as np


VERSION = 1157001
MAX_BONES_PER_PART = 60


def _integer(value):
    return struct.pack("<i", int(value))


def _string(value):
    data = str(value).encode("utf-8")
    length = len(data)
    prefix = bytearray()
    while length >= 128:
        prefix.append((length & 127) | 128)
        length >>= 7
    prefix.append(length)
    return bytes(prefix) + data


def _array(values, width, name, dtype="<f4"):
    source = np.asarray(values)
    if source.ndim != 2 or source.shape[1] != width:
        raise ValueError(f"{name} must have shape (n, {width}).")
    if not np.all(np.isfinite(source)):
        raise ValueError(f"{name} contains non-finite values.")
    result = np.asarray(source, dtype=dtype)
    if np.dtype(dtype).kind == "i" and not np.array_equal(source, result):
        raise ValueError(f"{name} contains non-integer values.")
    if not np.all(np.isfinite(result)):
        raise ValueError(f"{name} exceeds the destination range.")
    return np.ascontiguousarray(result)


def _unit(values, name):
    lengths = np.linalg.norm(values, axis=1)
    if np.any(lengths < 1e-8):
        raise ValueError(f"{name} contains a zero-length vector.")
    return values / lengths[:, None]


def _path(value, directory, extension):
    result = str(value).replace("\\", "/")
    path = PurePosixPath(result)
    if (path.is_absolute() or ":" in result or ".." in path.parts
            or not path.parts or path.parts[0] != directory
            or path.suffix.lower() != extension):
        raise ValueError(f"Invalid {directory} path: {value}")
    return str(path)


def _packed_positions(vertices):
    scales = np.maximum(1.0, np.minimum(2048.0, np.floor(np.max(np.abs(vertices), axis=1))))
    packed = np.column_stack((vertices / scales[:, None], scales)).astype("<f2")
    if not np.all(np.isfinite(packed)):
        raise ValueError("Positions exceed the MWM half-precision range.")
    restored = packed[:, :3].astype("<f4") * packed[:, 3:4].astype("<f4")
    return packed, restored


def _packed_normals(normals):
    xy = ((np.clip(normals[:, :2], -1.0, 1.0) + np.float32(1.0))
          * np.float32(0.5) * np.float32(32767.0)).astype("<u4")
    return (xy[:, 0] | ((normals[:, 2] > 0).astype("<u4") << 15)
            | (xy[:, 1] << 16)).astype("<u4")


def _stream(values):
    return _integer(len(values)) + values.tobytes(order="C")


def _tangent_frame(vertices, normals, texcoords, triangles, tangents):
    if tangents is None:
        a, b, c = triangles.T
        edge1 = vertices[b] - vertices[a]
        edge2 = vertices[c] - vertices[a]
        uv1 = texcoords[b] - texcoords[a]
        uv2 = texcoords[c] - texcoords[a]
        determinants = uv1[:, 0] * uv2[:, 1] - uv1[:, 1] * uv2[:, 0]
        valid = np.abs(determinants) > 1e-10
        inverse = np.divide(1.0, determinants, out=np.zeros_like(determinants), where=valid)
        first = (edge1 * uv2[:, 1:2] - edge2 * uv1[:, 1:2]) * inverse[:, None]
        second = (edge2 * uv1[:, 0:1] - edge1 * uv2[:, 0:1]) * inverse[:, None]
        tangent = np.zeros_like(vertices)
        bitangent = np.zeros_like(vertices)
        for indices in (a, b, c):
            np.add.at(tangent, indices, first)
            np.add.at(bitangent, indices, second)
        tangent -= normals * np.sum(normals * tangent, axis=1)[:, None]
        bad = np.linalg.norm(tangent, axis=1) < 1e-8
        axes = np.eye(3, dtype="<f4")[np.argmin(np.abs(normals[bad]), axis=1)]
        tangent[bad] = np.cross(axes, normals[bad])
        tangent = _unit(tangent, "Tangents")
        sign = np.where(np.sum(np.cross(normals, tangent) * bitangent, axis=1) < 0, -1.0, 1.0)
    else:
        supplied = _array(tangents, 4, "Tangents")
        if len(supplied) != len(vertices) or np.any(np.abs(supplied[:, 3]) < 0.5):
            raise ValueError("Tangents must match vertices and contain a handedness sign.")
        tangent = supplied[:, :3].copy()
        tangent -= normals * np.sum(normals * tangent, axis=1)[:, None]
        tangent = _unit(tangent, "Tangents")
        sign = np.where(supplied[:, 3] < 0, -1.0, 1.0)
    return tangent.astype("<f4"), (np.cross(normals, tangent) * sign[:, None]).astype("<f4")


def _bones_payload(bones):
    if not 1 <= len(bones) <= 256:
        raise ValueError("A skinned MWM requires between 1 and 256 bones.")
    names = set()
    payload = bytearray(_integer(len(bones)))
    for index, bone in enumerate(bones):
        name = str(bone["name"])
        parent = bone["parent"]
        if not name or name in names or not isinstance(parent, (int, np.integer)) or not -1 <= parent < index:
            raise ValueError("Bones require unique names and parents preceding their children.")
        names.add(name)
        transform = np.asarray(bone["transform"], dtype="<f4").reshape(4, 4)
        if (not np.all(np.isfinite(transform)) or abs(np.linalg.det(transform)) < 1e-8
                or not np.allclose(transform[:, 3], [0, 0, 0, 1], atol=1e-6)):
            raise ValueError(f"Invalid row-major local bind transform for {name}.")
        payload += _string(name) + _integer(parent) + transform.tobytes(order="C")
    return bytes(payload)


def _material_hash(name):
    value = 2166136261
    for byte in name.encode("utf-8"):
        value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return struct.pack("<I", value)


def _parts_payload(parts, vertex_count):
    if not parts:
        raise ValueError("At least one mesh part is required.")
    payload = bytearray(_integer(len(parts)))
    indices = []
    names = set()
    for part in parts:
        name = str(part["name"])
        if not name or name in names:
            raise ValueError("Mesh parts require unique non-empty material names.")
        names.add(name)
        source = np.asarray(part["indices"])
        if source.ndim != 1 or len(source) == 0 or len(source) % 3:
            raise ValueError(f"{name} indices must contain complete triangles.")
        values = source.astype("<i4")
        if not np.array_equal(source, values) or np.min(values) < 0 or np.max(values) >= vertex_count:
            raise ValueError(f"{name} contains invalid vertex indices.")
        values = values.reshape(-1, 3)[:, [0, 2, 1]].reshape(-1).copy()
        textures = part["textures"]
        required = {"ColorMetalTexture", "NormalGlossTexture", "AddMapsTexture"}
        if not required.issubset(textures):
            raise ValueError(f"{name} requires ColorMetalTexture, NormalGlossTexture and AddMapsTexture.")
        payload += _material_hash(name) + _stream(values) + b"\x01" + _string(name)
        payload += _integer(len(textures))
        for key in sorted(textures):
            payload += _string(key) + _string(_path(textures[key], "Textures", ".dds"))
        user_data = part.get("user_data", {})
        payload += _integer(len(user_data))
        for key in sorted(user_data):
            payload += _string(key) + _string(user_data[key])
        payload += _string("SKINNED")
        indices.append(values)
    return bytes(payload), np.concatenate(indices).reshape(-1, 3)


def _validate_palettes(parts, bone_indices, weights, bone_count):
    claimed = set()
    for part in parts:
        vertices = np.unique(np.asarray(part["indices"], dtype="<i4"))
        used = np.unique(bone_indices[vertices][weights[vertices] > 0])
        if len(used) > MAX_BONES_PER_PART:
            raise ValueError(f"{part['name']} exceeds the native limit of {MAX_BONES_PER_PART} weighted bones per part.")
        if bone_count > MAX_BONES_PER_PART:
            vertex_ids = set(vertices.tolist())
            if claimed.intersection(vertex_ids):
                raise ValueError("Skinned material parts must not share vertices when native palette remapping is required.")
            claimed.update(vertex_ids)


def _bvh_payload(vertices, triangles):
    positions = vertices[triangles]
    minimums = positions.min(axis=1)
    maximums = positions.max(axis=1)
    centers = (minimums + maximums) * 0.5
    lower = minimums.min(axis=0) - np.float32(1.0)
    upper = maximums.max(axis=0) + np.float32(1.0)
    quantization = np.float32(65535.0) / (upper - lower)
    nodes = []

    def append_node(ids):
        index = len(nodes)
        lo = minimums[ids].min(axis=0)
        hi = maximums[ids].max(axis=0)
        qlo = np.clip(np.floor((lo - lower) * quantization), 0, 65535).astype("<u2")
        qhi = np.clip(np.ceil((hi - lower) * quantization), 0, 65535).astype("<u2")
        nodes.append(None)
        if len(ids) <= 6:
            data = ids.astype("<i4")
        else:
            axis = int(np.argmax(np.ptp(centers[ids], axis=0)))
            ordered = ids[np.argsort(centers[ids, axis], kind="stable")]
            middle = len(ordered) // 2
            append_node(ordered[:middle])
            append_node(ordered[middle:])
            data = np.array([index - len(nodes)], dtype="<i4")
        nodes[index] = _stream(data) + qlo.tobytes() + qhi.tobytes()

    append_node(np.arange(len(triangles), dtype="<i4"))
    result = (_integer(len(nodes)) + lower.astype("<f4").tobytes()
              + upper.astype("<f4").tobytes() + quantization.astype("<f4").tobytes()
              + b"".join(nodes))
    return _integer(len(result)) + result


def _dummies_payload(dummies):
    payload = bytearray(_integer(len(dummies)))
    for name in sorted(dummies):
        dummy = dummies[name]
        transform = np.asarray(dummy["transform"], dtype="<f4").reshape(4, 4)
        if not name or not np.all(np.isfinite(transform)):
            raise ValueError("Dummies require a name and a finite transformation.")
        payload += _string(name) + transform.tobytes()
        custom = dummy.get("custom_data", {})
        payload += _integer(len(custom))
        for key in sorted(custom):
            payload += _string(key) + _string(custom[key])
    return bytes(payload)


def _lods_payload(lods):
    payload = bytearray(_integer(len(lods)))
    previous = 0.0
    for lod in lods:
        distance = float(lod["distance"])
        if not np.isfinite(distance) or distance <= previous:
            raise ValueError("LOD distances must be finite, positive and strictly increasing.")
        payload += struct.pack("<f", distance) + _string(_path(lod["model"], "Models", ".mwm"))
        payload += _string(lod.get("render_quality", ""))
        previous = distance
    return bytes(payload)


def write_mwm(path, vertices, normals, texcoords, blend_indices, blend_weights,
              bones, parts, lods=None, tangents=None, dummies=None, havok_data=None):
    vertices = _array(vertices, 3, "Vertices")
    if len(vertices) < 3:
        raise ValueError("A model requires at least three vertices.")
    normals = _unit(_array(normals, 3, "Normals"), "Normals")
    texcoords = _array(texcoords, 2, "TexCoords0")
    bone_indices = _array(blend_indices, 4, "BlendIndices", "<i4")
    weights = _array(blend_weights, 4, "BlendWeights")
    if any(len(values) != len(vertices) for values in (normals, texcoords, bone_indices, weights)):
        raise ValueError("All vertex streams must have the same length.")
    if np.any(weights < 0) or not np.allclose(weights.sum(axis=1), 1.0, atol=1e-5, rtol=0):
        raise ValueError("Every vertex requires non-negative weights summing to one.")
    bone_indices = bone_indices.copy()
    bone_indices[weights == 0] = 0
    if np.any(bone_indices < 0) or np.any(bone_indices >= len(bones)):
        raise ValueError("BlendIndices refers to an absent bone.")
    bones_block = _bones_payload(bones)
    parts_block, triangles = _parts_payload(parts, len(vertices))
    _validate_palettes(parts, bone_indices, weights, len(bones))
    packed, restored = _packed_positions(vertices)
    return _write_model(path, vertices, packed, restored, normals, texcoords, triangles, parts_block,
                        len(parts), tangents, lods, dummies, havok_data, bones_block, len(bones),
                        _stream(bone_indices), _stream(weights))


def write_shield_mwm(path, vertices, texcoords, indices, material):
    """Je fournis au shader de réfraction un maillage statique orienté vers +Z, sans collision."""
    vertices = _array(vertices, 3, "Vertices")
    texcoords = _array(texcoords, 2, "TexCoords0")
    triangles = _array(indices, 3, "Triangles", "<i4")
    if not material or len(vertices) != len(texcoords) or not len(triangles):
        raise ValueError("Invalid refraction mesh.")
    if triangles.min() < 0 or triangles.max() >= len(vertices):
        raise ValueError("Invalid refraction triangle.")
    triangles = triangles[:, [0, 2, 1]].copy()
    normals = np.tile(np.array([0, 0, 1], dtype="<f4"), (len(vertices), 1))
    # Le matériau SHIELD référence son SubtypeId dans le SBC, qui porte les deux chemins DDS.
    parts = (_integer(1) + _material_hash(material) + _stream(triangles.reshape(-1)) + b"\x01"
             + _string(material) + _integer(0) + _integer(0) + _string("SHIELD"))
    packed, restored = _packed_positions(vertices)
    return _write_model(path, vertices, packed, restored, normals, texcoords, triangles, parts, 1)


def _write_model(path, vertices, packed, restored, normals, texcoords, triangles, parts_block,
                 part_count, tangents=None, lods=None, dummies=None, havok_data=None,
                 bones_block=_integer(0), bone_count=0, indices_block=_integer(0), weights_block=_integer(0)):
    with np.errstate(over="ignore"):
        packed_uvs = texcoords.astype("<f2")
    if not np.all(np.isfinite(packed_uvs)):
        raise ValueError("Texture coordinates exceed the MWM half-precision range.")
    edges = restored[triangles[:, 1:]] - restored[triangles[:, 0:1]]
    face_normals = np.cross(edges[:, 0], edges[:, 1])
    collapsed = np.flatnonzero(np.linalg.norm(face_normals, axis=1) < 1e-12)
    if len(collapsed):
        first = int(collapsed[0])
        points = restored[triangles[first]].tolist()
        raise ValueError(f"{len(collapsed)} triangles degenerate at MWM half-precision; "
                         f"first triangle {first}: {points}. Increase their size or remove them.")
    if np.any(np.sum(face_normals * normals[triangles].sum(axis=1), axis=1) >= 0):
        raise ValueError("Input triangle winding must be counter-clockwise with outward vertex normals.")
    tangent, bitangent = _tangent_frame(restored, normals, texcoords, triangles, tangents)
    lower = np.minimum(vertices.min(axis=0), restored.min(axis=0))
    upper = np.maximum(vertices.max(axis=0), restored.max(axis=0))
    center = (lower + upper) * 0.5
    radius = np.nextafter(np.linalg.norm(upper - lower) * np.float32(0.5), np.float32(np.inf))
    if havok_data is None:
        havok_data = b""
    if not isinstance(havok_data, (bytes, bytearray, memoryview)):
        raise ValueError("Havok collision data must be binary.")
    havok_data = bytes(havok_data)
    if havok_data and (len(havok_data) < 16 or havok_data[:8] != bytes.fromhex("1e0db0cacefa11d0")):
        raise ValueError("Havok collision data requires a valid native tag-file header.")
    blocks = {
        "Dummies": _dummies_payload(dummies or {}),
        "Vertices": _stream(packed),
        "Normals": _stream(_packed_normals(normals)),
        "TexCoords0": _stream(packed_uvs),
        "Binormals": _stream(_packed_normals(bitangent)),
        "Tangents": _stream(_packed_normals(tangent)),
        "TexCoords1": _integer(0),
        "RescaleFactor": struct.pack("<f", 1.0),
        "UseChannelTextures": b"\x01",
        "BoundingBox": lower.astype("<f4").tobytes() + upper.astype("<f4").tobytes(),
        "BoundingSphere": center.astype("<f4").tobytes() + struct.pack("<f", radius),
        "SwapWindingOrder": b"\x00",
        "MeshParts": parts_block,
        "Sections": _integer(0),
        "ModelBvh": _bvh_payload(restored, triangles),
        "ModelInfo": struct.pack("<ii", len(triangles), len(vertices)) + (upper - lower).astype("<f4").tobytes(),
        "BlendIndices": indices_block,
        "BlendWeights": weights_block,
        "Animations": struct.pack("<ii", 0, bone_count) + np.arange(bone_count, dtype="<i4").tobytes(),
        "Bones": bones_block,
        "BoneMapping": _integer(0),
        "HavokCollisionGeometry": _integer(len(havok_data)) + havok_data,
        "PatternScale": struct.pack("<f", 1.0),
        "LODs": _lods_payload(lods or []),
    }
    header = _string("Debug") + _integer(1) + _string(f"Version:{VERSION:08d}")
    offset = len(header) + 4 + sum(len(_string(tag)) + 4 for tag in blocks)
    directory = bytearray(_integer(len(blocks)))
    payload = bytearray()
    for tag, block in blocks.items():
        directory += _string(tag) + _integer(offset)
        record = _string(tag) + block
        payload += record
        offset += len(record)
    result = header + directory + payload
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(result)
    return {"bytes": len(result), "sha256": hashlib.sha256(result).hexdigest(),
            "vertices": len(vertices), "triangles": len(triangles), "bones": bone_count,
            "materials": part_count, "lods": len(lods or []),
            "bounds_min": lower.tolist(), "bounds_max": upper.tolist()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    geometry = json.loads(args.input.read_text(encoding="utf-8"))
    print(json.dumps(write_mwm(args.output, **geometry), indent=2))


if __name__ == "__main__":
    main()
