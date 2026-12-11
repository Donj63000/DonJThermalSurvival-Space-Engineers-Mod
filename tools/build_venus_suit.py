import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


MODEL_NAME = "DonJVenusReinforcedSuit"
MODEL_DIRECTORY = Path("Models/Characters") / MODEL_NAME
TEXTURE_DIRECTORY = Path("Textures/DonJVenusSuit")
MATERIALS = (
    "DonJVenusArmor", "DonJVenusJoint", "DonJVenusPack",
    "DonJVenusHelmet", "DonJVenusVisor", "DonJVenusCollar",
    "DonJVenusLightsHead"
)


def parse_arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "Mod")
    parser.add_argument("--preview-directory", type=Path)
    parser.add_argument("--blender", default="blender")
    parser.add_argument("--stage", choices=("all", "geometry"), default="all")
    parser.add_argument("--save-blend", type=Path)
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)


def rig_data():
    path = Path(__file__).resolve().parent / "assets/venus_suit_rig.json"
    return json.loads(path.read_text(encoding="utf-8"))


def build_geometry(args):
    import bpy
    import numpy as np
    from mathutils import Matrix, Vector

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from venus_suit_mwm import write_mwm, _packed_positions

    rig = rig_data()
    bones = rig["bones"]
    bone_indices = {bone["name"]: i for i, bone in enumerate(bones)}
    globals_ = []
    for bone in bones:
        local = np.asarray(bone["transform"], dtype=np.float64).reshape(4, 4)
        globals_.append(local @ globals_[bone["parent"]] if bone["parent"] >= 0 else local)
    positions = {bone["name"]: Vector(globals_[i][3, :3]) for i, bone in enumerate(bones)}
    texture_paths = {
        "ColorMetalTexture": str(TEXTURE_DIRECTORY / "Suit_cm.dds"),
        "NormalGlossTexture": str(TEXTURE_DIRECTORY / "Suit_ng.dds"),
        "AddMapsTexture": str(TEXTURE_DIRECTORY / "Suit_add.dds")
    }
    output = args.output.resolve()
    model_directory = output / MODEL_DIRECTORY
    model_directory.mkdir(parents=True, exist_ok=True)
    render_directory = args.preview_directory.resolve()
    render_directory.mkdir(parents=True, exist_ok=True)
    material_cache = {}
    preview_image = bpy.data.images.load(str(render_directory / "Suit_albedo.png"), check_existing=True)

    def material(name):
        if name in material_cache:
            return material_cache[name]
        result = bpy.data.materials.new(name)
        result.use_nodes = True
        shader = result.node_tree.nodes.get("Principled BSDF")
        image = result.node_tree.nodes.new("ShaderNodeTexImage")
        image.image = preview_image
        result.node_tree.links.new(image.outputs["Color"], shader.inputs["Base Color"])
        for filename, socket in (("Suit_metallic.png", "Metallic"), ("Suit_roughness.png", "Roughness")):
            channel = result.node_tree.nodes.new("ShaderNodeTexImage")
            channel.image = bpy.data.images.load(str(render_directory / filename), check_existing=True)
            channel.image.colorspace_settings.name = "Non-Color"
            result.node_tree.links.new(channel.outputs["Color"], shader.inputs[socket])
        emission = result.node_tree.nodes.new("ShaderNodeTexImage")
        emission.image = bpy.data.images.load(str(render_directory / "Suit_emission.png"), check_existing=True)
        result.node_tree.links.new(emission.outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = 1.5
        material_cache[name] = result
        return result

    def vector(value):
        return value.copy() if isinstance(value, Vector) else Vector(value)

    def position(name):
        if name not in positions:
            raise ValueError("Missing native skeleton bone: " + name)
        return positions[name].copy()

    def assign(object_, bone, part, tile, smooth=False):
        object_.name = object_.name.replace(".", "_")
        object_["suit_bone"] = bone
        object_["suit_part"] = part
        object_["suit_tile"] = tile
        group = object_.vertex_groups.new(name=bone)
        group.add(list(range(len(object_.data.vertices))), 1.0, "REPLACE")
        object_.data.materials.clear()
        object_.data.materials.append(material(part))
        for polygon in object_.data.polygons:
            polygon.use_smooth = smooth
        return object_

    def activate(object_):
        bpy.ops.object.select_all(action="DESELECT")
        object_.select_set(True)
        bpy.context.view_layer.objects.active = object_

    def finish(object_):
        activate(object_)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        triangulate = object_.modifiers.new("Export_ngons", "TRIANGULATE")
        triangulate.min_vertices = 5
        if hasattr(triangulate, "keep_custom_normals"):
            triangulate.keep_custom_normals = True
        for modifier in list(object_.modifiers):
            bpy.ops.object.modifier_apply(modifier=modifier.name)
        mesh = object_.data
        uv = mesh.uv_layers.new(name="UVMap") if not mesh.uv_layers else mesh.uv_layers.active
        vertices = np.asarray([v.co[:] for v in mesh.vertices])
        lower = vertices.min(axis=0)
        extent = np.maximum(vertices.max(axis=0) - lower, 1e-6)
        tile = int(object_["suit_tile"])
        column, row = tile % 4, tile // 4
        for polygon in mesh.polygons:
            normal = polygon.normal
            axis = max(range(3), key=lambda k: abs(normal[k]))
            for loop_index in polygon.loop_indices:
                coordinates = (vertices[mesh.loops[loop_index].vertex_index] - lower) / extent
                if axis == 2:
                    u = coordinates[0] if normal.z > 0 else 1.0 - coordinates[0]
                    v = coordinates[1]
                elif axis == 0:
                    u = coordinates[2] if normal.x > 0 else 1.0 - coordinates[2]
                    v = coordinates[1]
                else:
                    u = coordinates[0]
                    v = coordinates[2]
                uv.data[loop_index].uv = ((column + 0.04 + 0.92 * u) / 4.0,
                                          (3 - row + 0.04 + 0.92 * v) / 4.0)
        return object_

    def box(name, center, size, bone, part="DonJVenusArmor", tile=0, radius=0.015, basis=None):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=vector(center))
        object_ = bpy.context.object
        object_.name = name
        object_.scale = vector(size)
        if basis is not None:
            object_.rotation_mode = "QUATERNION"
            object_.rotation_quaternion = basis.to_quaternion()
        activate(object_)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if radius > 0:
            bevel = object_.modifiers.new("Machined_edges", "BEVEL")
            bevel.width = min(radius, min(size) * 0.45)
            bevel.segments = (3, 2, 1, 1)[level] if bevel.width >= 0.006 else 1
            bevel.affect = "EDGES"
            normals = object_.modifiers.new("Weighted_normals", "WEIGHTED_NORMAL")
            normals.keep_sharp = True
        assign(object_, bone, part, tile)
        return finish(object_)

    def ellipsoid(name, center, size, bone, part="DonJVenusJoint", tile=4, basis=None):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=(20, 14, 10, 8)[level], ring_count=(12, 9, 6, 4)[level],
            radius=1.0, location=vector(center))
        object_ = bpy.context.object
        object_.name = name
        object_.scale = vector(size) * 0.5
        if basis is not None:
            object_.rotation_mode = "QUATERNION"
            object_.rotation_quaternion = basis.to_quaternion()
        assign(object_, bone, part, tile, True)
        return finish(object_)

    def cylinder(name, start, end, radius, bone, part="DonJVenusArmor", tile=0, radius2=None):
        start, end = vector(start), vector(end)
        direction = end - start
        if direction.length < 0.003:
            raise ValueError("Cylinder is too short: " + name)
        bpy.ops.mesh.primitive_cone_add(
            vertices=(16, 12, 8, 6)[level], radius1=radius,
            radius2=radius if radius2 is None else radius2,
            depth=direction.length, end_fill_type="NGON", location=(start + end) * 0.5)
        object_ = bpy.context.object
        object_.name = name
        object_.rotation_mode = "QUATERNION"
        object_.rotation_quaternion = direction.to_track_quat("Z", "Y")
        bevel = object_.modifiers.new("Pressure_seal_edges", "BEVEL")
        bevel.width = min(0.008, radius * 0.15, direction.length * 0.08)
        bevel.segments = 2 if level == 0 and bevel.width >= 0.004 else 1
        assign(object_, bone, part, tile, True)
        return finish(object_)

    def torus(name, center, axis, radius, thickness, bone, part="DonJVenusArmor", tile=5):
        bpy.ops.mesh.primitive_torus_add(
            major_segments=(24, 16, 10, 8)[level], minor_segments=(8, 6, 4, 3)[level],
            major_radius=radius, minor_radius=thickness, location=vector(center))
        object_ = bpy.context.object
        object_.name = name
        object_.rotation_mode = "QUATERNION"
        object_.rotation_quaternion = vector(axis).to_track_quat("Z", "Y")
        assign(object_, bone, part, tile, True)
        return finish(object_)

    def hose(name, points, radius, bone, tile=4):
        curve = bpy.data.curves.new(name, "CURVE")
        curve.dimensions = "3D"
        curve.resolution_u = 2
        curve.bevel_depth = radius
        curve.bevel_resolution = (2, 1, 0, 0)[level]
        curve.resolution_u = 8 if level == 0 else 4
        spline = curve.splines.new("BEZIER")
        spline.bezier_points.add(len(points) - 1)
        for point, coordinate in zip(spline.bezier_points, points):
            point.co = coordinate
            point.handle_left_type = "AUTO"
            point.handle_right_type = "AUTO"
        object_ = bpy.data.objects.new(name, curve)
        bpy.context.collection.objects.link(object_)
        activate(object_)
        bpy.ops.object.convert(target="MESH")
        object_ = bpy.context.object
        assign(object_, bone, "DonJVenusPack", tile, True)
        return finish(object_)

    def front_panel(name, center, width, height, bone, tile, part="DonJVenusArmor"):
        return box(name, center, (width, height, 0.007), bone, part, tile, 0.002)

    def limb(prefix, first, last, radius, armor_radius):
        start, end = position(first), position(last)
        axis = end - start
        unit = axis.normalized()
        cylinder(prefix + "_pressure_underlayer", start, end, radius, first,
                 "DonJVenusJoint", 4, radius * 0.88)
        ellipsoid(prefix + "_articulated_seal", start, (radius * 2.15,) * 3, first)
        cylinder(prefix + "_ceramic_shell", start + axis * 0.20, start + axis * 0.83,
                 armor_radius, first, radius2=armor_radius * 0.86)
        if level < 3:
            torus(prefix + "_upper_seal", start + axis * 0.23, unit,
                  armor_radius * 0.99, 0.009, first, tile=1)
            torus(prefix + "_lower_seal", start + axis * 0.79, unit,
                  armor_radius * 0.88, 0.008, first, tile=2)
        if level == 0:
            for fraction in (0.08, 0.13, 0.90, 0.95):
                torus(prefix + "_bellows", start + axis * fraction, unit,
                      radius * (1.0 - 0.12 * fraction), 0.005, first, "DonJVenusJoint", 1)
        return start, end

    def create_suit():
        pelvis = position("SE_RigPelvis")
        head = position("SE_RigHead")
        shoulder_y = (position("SE_RigLUpperarm").y + position("SE_RigRUpperarm").y) * 0.5
        chest_y = shoulder_y - 0.115
        box("Pressure_torso", (0, chest_y - 0.025, 0.025), (0.43, 0.37, 0.30),
            "SE_RigRibcage", "DonJVenusJoint", 1, 0.055)
        box("Ceramic_breastplate", (0, chest_y + 0.02, -0.105), (0.50, 0.325, 0.15),
            "SE_RigRibcage", radius=0.047)
        box("Upper_chest_ridge", (0, chest_y + 0.166, -0.115), (0.40, 0.055, 0.11),
            "SE_RigRibcage", tile=2, radius=0.014)
        front_panel("Identification_plate", (0, chest_y + 0.09, -0.188),
                    0.22, 0.075, "SE_RigRibcage", 8)
        box("Thermal_control_housing", (-0.08, chest_y - 0.044, -0.192),
            (0.175, 0.115, 0.037), "SE_RigRibcage", tile=1, radius=0.014)
        front_panel("Thermal_control_panel", (-0.08, chest_y - 0.044, -0.214),
                    0.145, 0.09, "SE_RigRibcage", 9)
        box("Emergency_service_cover", (0.128, chest_y - 0.04, -0.193),
            (0.112, 0.105, 0.035), "SE_RigRibcage", tile=2, radius=0.014)
        if level == 0:
            for sign in (-1, 1):
                for dy in (-0.105, 0.105):
                    cylinder("Chest_captive_fastener", (sign * 0.201, chest_y + dy, -0.173),
                             (sign * 0.201, chest_y + dy, -0.189), 0.010,
                             "SE_RigRibcage", tile=5)
        for i, bone in enumerate(("SE_RigSpine2", "SE_RigSpine3")):
            y = pelvis.y + 0.092 + i * 0.102
            box("Abdominal_flexible_ring", (0, y, -0.004), (0.37, 0.115, 0.29),
                bone, "DonJVenusJoint", 4, 0.025)
            box("Abdominal_overlapping_plate", (0, y + 0.013, -0.148),
                (0.36, 0.080, 0.045), bone, tile=0 if i else 2, radius=0.014)
        box("Pelvis_pressure_frame", pelvis + Vector((0, -0.005, 0.012)),
            (0.37, 0.205, 0.30), "SE_RigPelvis", tile=1, radius=0.044)
        box("Pelvis_ceramic_guard", pelvis + Vector((0, -0.047, -0.134)),
            (0.29, 0.19, 0.067), "SE_RigPelvis", radius=0.026)
        box("Equipment_belt", pelvis + Vector((0, 0.049, 0)),
            (0.425, 0.077, 0.31), "SE_RigPelvis", tile=2, radius=0.023)
        front_panel("Belt_latch", pelvis + Vector((0, 0.049, -0.163)),
                    0.082, 0.050, "SE_RigPelvis", 5)
        collar_y = head.y - 0.128
        cylinder("Neck_pressure_seal", (0, collar_y - 0.045, 0.008),
                 (0, collar_y + 0.052, 0.008), 0.13, "SE_RigRibcage",
                 "DonJVenusCollar", 1)
        torus("Reinforced_collar", (0, collar_y + 0.02, 0.008), (0, 1, 0),
              0.145, 0.027, "SE_RigRibcage", "DonJVenusCollar", 0)
        helmet = head + Vector((0, 0.035, -0.005))
        ellipsoid("Ceramic_pressure_helmet", helmet, (0.385, 0.385, 0.365),
                  "SE_RigHead", "DonJVenusHelmet", 0)
        box("Visor_armored_frame", helmet + Vector((0, 0.0, -0.164)),
            (0.335, 0.213, 0.080), "SE_RigHead", "DonJVenusHelmet", 1, 0.039)
        box("Gold_metalized_visor", helmet + Vector((0, 0.006, -0.197)),
            (0.278, 0.157, 0.042), "SE_RigHelmetGlassBone", "DonJVenusVisor", 13, 0.033)
        box("Lower_visor_impact_guard", helmet + Vector((0, -0.128, -0.115)),
            (0.30, 0.065, 0.105), "SE_RigHead", "DonJVenusHelmet", 2, 0.025)
        box("Helmet_crown_strip", helmet + Vector((0, 0.179, 0)),
            (0.065, 0.035, 0.225), "SE_RigHead", "DonJVenusHelmet", 2, 0.012)
        for sign in (-1, 1):
            cylinder("Helmet_hinge", helmet + Vector((sign * 0.161, 0, 0)),
                     helmet + Vector((sign * 0.206, 0, 0)), 0.063,
                     "SE_RigHead", "DonJVenusHelmet", 1)
            cylinder("Helmet_hinge_cap", helmet + Vector((sign * 0.203, 0, 0)),
                     helmet + Vector((sign * 0.214, 0, 0)), 0.043,
                     "SE_RigHead", "DonJVenusHelmet", 5)
            box("Helmet_light_housing", helmet + Vector((sign * 0.118, 0.117, -0.124)),
                (0.075, 0.043, 0.067), "SE_RigHead", "DonJVenusHelmet", 1, 0.012)
            front_panel("Helmet_work_light", helmet + Vector((sign * 0.118, 0.118, -0.161)),
                        0.048, 0.021, "SE_RigHead", 7, "DonJVenusLightsHead")
        box("Thermal_pack_cradle", (0, chest_y, 0.192), (0.40, 0.47, 0.11),
            "SE_RigRibcage", "DonJVenusPack", 1, 0.025)
        box("Insulated_refrigeration_pack", (0, chest_y + 0.025, 0.282),
            (0.355, 0.42, 0.185), "SE_RigRibcage", "DonJVenusPack", 0, 0.033)
        box("External_heat_exchanger", (0, chest_y + 0.023, 0.387),
            (0.25, 0.32, 0.043), "SE_RigRibcage", "DonJVenusPack", 1, 0.011)
        for i in range((16, 11, 6, 4)[level]):
            fraction = i / max(1, (16, 11, 6, 4)[level] - 1)
            box("Heat_exchanger_fin", (0, chest_y - 0.12 + fraction * 0.28, 0.417),
                (0.265, 0.009 if level == 0 else 0.014, 0.039),
                "SE_RigRibcage", "DonJVenusPack", 5, 0.002)
        box("Heat_exchanger_warning", (0, chest_y - 0.171, 0.382),
            (0.18, 0.045, 0.009), "SE_RigRibcage", "DonJVenusPack", 10, 0.002)
        box("Thermally_isolated_battery_cassette", (0, chest_y - 0.272, 0.259),
            (0.315, 0.103, 0.18), "SE_RigRibcage", "DonJVenusPack", 1, 0.013)
        for sign in (-1, 1):
            box("Battery_cassette_latch", (sign * 0.118, chest_y - 0.272, 0.352),
                (0.046, 0.079, 0.021), "SE_RigRibcage", "DonJVenusPack", 2, 0.006)
        for sign in (-1, 1):
            cylinder("Life_support_reservoir", (sign * 0.23, chest_y - 0.19, 0.232),
                     (sign * 0.23, chest_y + 0.19, 0.232), 0.065,
                     "SE_RigRibcage", "DonJVenusPack", 2)
            for y in (chest_y - 0.10, chest_y + 0.10):
                torus("Reservoir_retaining_strap", (sign * 0.23, y, 0.232),
                      (0, 1, 0), 0.066, 0.010, "SE_RigRibcage", "DonJVenusPack", 1)
            if level < 3:
                hose("Closed_cooling_loop", [
                    (sign * 0.23, chest_y + 0.17, 0.23),
                    (sign * 0.27, chest_y + 0.21, 0.09),
                    (sign * 0.27, chest_y + 0.10, -0.10),
                    (sign * 0.21, chest_y - 0.07, -0.17)], 0.015, "SE_RigRibcage")
                cylinder("Cooling_service_coupling", (sign * 0.21, chest_y - 0.07, -0.14),
                         (sign * 0.21, chest_y - 0.07, -0.188), 0.026,
                         "SE_RigRibcage", "DonJVenusPack", 5)
        for side in ("L", "R"):
            upper = "SE_Rig" + side + "Upperarm"
            forearm = "SE_Rig" + side + "Forearm1"
            palm = "SE_Rig" + side + "Palm"
            thigh = "SE_Rig" + side + "Thigh"
            calf = "SE_Rig" + side + "Calf"
            foot = "SE_Rig" + side + "Foot"
            sign = -1 if position(upper).x < 0 else 1
            limb(side + "_upper_arm", upper, forearm, 0.069, 0.092)
            limb(side + "_forearm", forearm, palm, 0.064, 0.084)
            shoulder = position(upper)
            ellipsoid(side + "_shoulder_armor", shoulder + Vector((sign * 0.025, 0.012, 0)),
                      (0.225, 0.235, 0.245), upper, "DonJVenusArmor", 0)
            box(side + "_shoulder_ochre_mark", shoulder + Vector((sign * 0.045, 0.060, -0.109)),
                (0.127, 0.075, 0.027), upper, tile=2, radius=0.011)
            elbow = position(forearm)
            cylinder(side + "_elbow_pivot", elbow + Vector((0, 0, -0.082)),
                     elbow + Vector((0, 0, -0.104)), 0.055, forearm, tile=5)
            hand = position(palm)
            knuckles = [position("SE_Rig" + side + "_" + finger + "_1")
                        for finger in ("Index", "Middle", "Ring", "Little")]
            hand_axis = sum(knuckles, Vector()) * 0.25 - hand
            basis = hand_axis.to_track_quat("Y", "Z").to_matrix()
            ellipsoid(side + "_glove_pressure_body", hand + hand_axis * 0.58,
                      (0.096, hand_axis.length * 1.32, 0.060), palm, basis=basis)
            box(side + "_glove_back_plate", hand + hand_axis * 0.56 + Vector((0, 0, -0.035)),
                (0.083, hand_axis.length * 0.93, 0.025), palm,
                tile=0, radius=0.010, basis=basis)
            for finger in ("Thumb", "Index", "Middle", "Ring", "Little"):
                joints = ["SE_Rig" + side + "_" + finger + "_" + str(i) for i in range(1, 4)]
                for i, bone in enumerate(joints):
                    start = position(bone)
                    if i < 2:
                        end = position(joints[i + 1])
                    else:
                        end = start + (start - position(joints[i - 1])) * 0.72
                    radius = 0.012 if finger in ("Thumb", "Middle") else 0.0105
                    cylinder(side + "_" + finger + "_" + str(i), start, end, radius,
                             bone, "DonJVenusJoint", 4, radius * 0.85)
                    if level == 0:
                        ellipsoid(side + "_" + finger + "_knuckle", start,
                                  (radius * 2.1,) * 3, bone, "DonJVenusArmor", 5)
            limb(side + "_thigh", thigh, calf, 0.091, 0.120)
            limb(side + "_shin", calf, foot, 0.077, 0.105)
            hip = position(thigh)
            box(side + "_hip_guard", hip + Vector((sign * 0.080, -0.045, 0)),
                (0.103, 0.22, 0.245), thigh, tile=2, radius=0.024)
            knee = position(calf)
            box(side + "_knee_impact_plate", knee + Vector((0, 0.005, -0.100)),
                (0.185, 0.165, 0.069), calf, radius=0.029)
            front_panel(side + "_knee_marker", knee + Vector((0, 0.005, -0.138)),
                        0.10, 0.043, calf, 15)
            ankle = position(foot)
            boot = ankle + Vector((0, -0.001, -0.055))
            box(side + "_boot_pressure_casing", boot, (0.172, 0.177, 0.30),
                foot, tile=1, radius=0.027)
            box(side + "_boot_toe_armor", boot + Vector((0, -0.018, -0.085)),
                (0.18, 0.115, 0.17), foot, radius=0.025)
            box(side + "_insulated_boot_sole", boot + Vector((0, -0.068, 0)),
                (0.185, 0.048, 0.32), foot, tile=14, radius=0.008)
            if level == 0:
                for z in (-0.115, -0.061, -0.007, 0.047, 0.101):
                    box(side + "_boot_traction_lug", boot + Vector((0, -0.093, z)),
                        (0.187, 0.014, 0.019), foot, tile=1, radius=0.003)

    def export_model(lod):
        vertices, normals, texcoords, indices, weights, tangents = [], [], [], [], [], []
        part_indices = {name: [] for name in MATERIALS}
        collapsed = {}
        objects = sorted((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: o.name)
        object_names = []
        for object_ in objects:
            mesh = object_.data
            mesh.calc_loop_triangles()
            mesh.calc_tangents()
            matrix = object_.matrix_world
            normal_matrix = matrix.to_3x3().inverted().transposed()
            uv = mesh.uv_layers.active.data
            bone = bone_indices[object_["suit_bone"]]
            part = object_["suit_part"]
            used = {}
            for triangle in mesh.loop_triangles:
                coordinates = np.asarray([
                    (matrix @ mesh.vertices[mesh.loops[index].vertex_index].co)[:]
                    for index in triangle.loops])
                restored = _packed_positions(coordinates)[1]
                area = np.linalg.norm(np.cross(restored[1] - restored[0], restored[2] - restored[0]))
                if area < 1e-12:
                    collapsed[object_.name] = collapsed.get(object_.name, 0) + 1
                    continue
                for loop_index in triangle.loops:
                    if loop_index not in used:
                        loop = mesh.loops[loop_index]
                        point = matrix @ mesh.vertices[loop.vertex_index].co
                        normal = (normal_matrix @ loop.normal).normalized()
                        tangent = (matrix.to_3x3() @ loop.tangent).normalized()
                        used[loop_index] = len(vertices)
                        vertices.append(point[:])
                        normals.append(normal[:])
                        texcoords.append((uv[loop_index].uv.x, 1.0 - uv[loop_index].uv.y))
                        indices.append((bone, 0, 0, 0))
                        weights.append((1.0, 0.0, 0.0, 0.0))
                        tangents.append((*tangent, -loop.bitangent_sign))
                    part_indices[part].append(used[loop_index])
            object_names.append(object_.name)
        parts = [{"name": name, "indices": values, "textures": texture_paths}
                 for name, values in part_indices.items() if values]
        filename = MODEL_NAME + ("" if lod == 0 else "_LOD" + str(lod)) + ".mwm"
        lods = [{"distance": distance, "model": str(MODEL_DIRECTORY / (MODEL_NAME + "_LOD" + str(i) + ".mwm"))}
                for i, distance in ((1, 25.0), (2, 65.0), (3, 140.0))] if lod == 0 else []
        data = Path(__file__).resolve().parent / "assets/venus_suit_ragdoll.hkt"
        write_mwm(model_directory / filename, np.asarray(vertices), np.asarray(normals),
                  np.asarray(texcoords), np.asarray(indices), np.asarray(weights),
                  bones, parts, lods=lods, tangents=np.asarray(tangents),
                  havok_data=data.read_bytes())
        return {
            "file": str(MODEL_DIRECTORY / filename),
            "vertices": len(vertices), "triangles": sum(len(part["indices"]) for part in parts) // 3,
            "bones": len(bones), "weighted_bones": len(set(row[0] for row in indices)),
            "parts": len(parts), "components": len(object_names),
            "zero_area_triangles_removed": sum(collapsed.values()),
            "bounds": [np.min(vertices, axis=0).tolist(), np.max(vertices, axis=0).tolist()]
        }

    def rig_preview():
        armature = bpy.data.armatures.new("Native_animation_skeleton")
        object_ = bpy.data.objects.new("DonJVenusRig", armature)
        bpy.context.collection.objects.link(object_)
        activate(object_)
        bpy.ops.object.mode_set(mode="EDIT")
        edit_bones = []
        for i, bone in enumerate(bones):
            edit = armature.edit_bones.new(bone["name"])
            edit.head = Vector(globals_[i][3, :3])
            edit.tail = edit.head + Vector((0, 0.05, 0))
            edit.matrix = Matrix(globals_[i].T)
            edit.length = 0.05
            if bone["parent"] >= 0:
                edit.parent = edit_bones[bone["parent"]]
            edit_bones.append(edit)
        bpy.ops.object.mode_set(mode="OBJECT")
        for mesh_object in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
            modifier = mesh_object.modifiers.new("Native_suit_skin", "ARMATURE")
            modifier.object = object_
            modifier.use_deform_preserve_volume = True
        for side, angle in (("L", 31.0), ("R", -31.0)):
            name = "SE_Rig" + side + "Upperarm"
            bind = Matrix(globals_[bone_indices[name]].T).to_3x3()
            delta = Matrix.Rotation(math.radians(angle), 3, "Z")
            object_.pose.bones[name].matrix_basis = (bind.inverted() @ delta @ bind).to_4x4()
        bpy.context.view_layer.update()
        return object_

    def camera(location, target, focal_length=68):
        data = bpy.data.cameras.new("Presentation_camera")
        object_ = bpy.data.objects.new("Presentation_camera", data)
        bpy.context.collection.objects.link(object_)
        object_.location = location
        backward = (vector(location) - vector(target)).normalized()
        right = Vector((0, 1, 0)).cross(backward).normalized()
        upward = backward.cross(right).normalized()
        object_.rotation_euler = Matrix((right, upward, backward)).transposed().to_euler()
        data.lens = focal_length
        bpy.context.scene.camera = object_
        return object_

    def area_light(name, location, energy, size, color):
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.shape, data.size, data.color = energy, "DISK", size, color
        object_ = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(object_)
        object_.location = location
        object_.rotation_euler = (Vector((0, 1.0, 0)) - vector(location)).to_track_quat("-Z", "Y").to_euler()
        return object_

    def render_previews():
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 64
        scene.cycles.use_denoising = False
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.film_transparent = True
        scene.world.color = (0.14, 0.14, 0.14)
        scene.view_settings.view_transform = "AgX"
        rig_preview()
        area_light("Large_softbox", (-3.2, 4.0, -4.2), 650, 3.2, (1.0, 0.87, 0.70))
        area_light("Cool_fill", (3.4, 2.3, -1.5), 400, 2.5, (0.66, 0.80, 1.0))
        area_light("Edge_light", (0.0, 3.4, 3.2), 850, 2.0, (1.0, 0.77, 0.40))
        camera((-2.5, 1.95, -4.5), (0, 0.98, 0), 65)
        scene.render.resolution_x = 900
        scene.render.resolution_y = 1200
        scene.render.filepath = str(render_directory / "VenusSuit_front.png")
        bpy.ops.render.render(write_still=True)
        camera((2.5, 1.95, 4.5), (0, 0.98, 0), 65)
        scene.render.filepath = str(render_directory / "VenusSuit_back.png")
        bpy.ops.render.render(write_still=True)
        camera((-2.3, 1.95, -4.4), (0, 1.0, 0), 58)
        scene.render.resolution_x = 512
        scene.render.resolution_y = 512
        scene.render.filepath = str(render_directory / "VenusSuit_icon.png")
        bpy.ops.render.render(write_still=True)
        if args.save_blend:
            bpy.ops.wm.save_as_mainfile(filepath=str(args.save_blend.resolve()))

    reports = []
    for level in (3, 2, 1, 0):
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete(use_global=False)
        create_suit()
        report = export_model(level)
        reports.append(report)
        print(json.dumps(report), flush=True)
        if level == 0:
            render_previews()
    (render_directory / "geometry_report.json").write_text(
        json.dumps(sorted(reports, key=lambda report: report["triangles"], reverse=True), indent=2) + "\n",
        encoding="utf-8")


def main():
    args = parse_arguments()
    if args.stage == "geometry":
        if not args.preview_directory:
            raise ValueError("--preview-directory is required for the geometry stage.")
        build_geometry(args)
        return
    from build_venus_suit_textures import build_textures
    from build_venus_assets import save_dds_mipmaps
    from PIL import Image

    blender = shutil.which(args.blender)
    if not blender:
        raise FileNotFoundError("Blender 4.3 or later is required.")
    temporary = None
    if args.preview_directory is None:
        temporary = tempfile.TemporaryDirectory(prefix="donj-venus-suit-")
        args.preview_directory = Path(temporary.name)
    args.preview_directory.mkdir(parents=True, exist_ok=True)
    build_textures(args.output, args.preview_directory)
    command = [blender, "--background", "--factory-startup", "--python", str(Path(__file__).resolve()),
               "--", "--stage", "geometry", "--output", str(args.output.resolve()),
               "--preview-directory", str(args.preview_directory.resolve())]
    if args.save_blend:
        command.extend(("--save-blend", str(args.save_blend.resolve())))
    subprocess.run(command, check=True)
    icon_directory = args.output / "Textures/GUI/Icons"
    icon_directory.mkdir(parents=True, exist_ok=True)
    with Image.open(args.preview_directory / "VenusSuit_icon.png") as icon:
        save_dds_mipmaps(icon, icon_directory / (MODEL_NAME + ".dds"))
    report = json.loads((args.preview_directory / "geometry_report.json").read_text(encoding="utf-8"))
    paths = list((args.output / MODEL_DIRECTORY).glob("*.mwm"))
    paths += list((args.output / TEXTURE_DIRECTORY).glob("*.dds"))
    paths.append(icon_directory / (MODEL_NAME + ".dds"))
    manifest = {
        "character_subtype": MODEL_NAME,
        "rig_source_sha256": rig_data()["source"]["sha256"],
        "models": report,
        "files": {path.relative_to(args.output).as_posix(): {
            "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()
        } for path in sorted(paths)}
    }
    (args.output / MODEL_DIRECTORY / "assets.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if temporary:
        temporary.cleanup()


if __name__ == "__main__":
    main()
