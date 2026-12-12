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
    from venus_suit_geometry import VenusSuit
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
        links = result.node_tree.links
        strength = result.node_tree.nodes.new("ShaderNodeMath")
        strength.operation = "MULTIPLY"
        strength.inputs[1].default_value = 3.5
        links.new(emission.outputs["Color"], strength.inputs[0])
        links.new(image.outputs["Color"], shader.inputs["Emission Color"])
        links.new(strength.outputs[0], shader.inputs["Emission Strength"])
        normal = result.node_tree.nodes.new("ShaderNodeTexImage")
        normal.image = bpy.data.images.load(str(render_directory / "Suit_normal.png"), check_existing=True)
        normal.image.colorspace_settings.name = "Non-Color"
        normal_map = result.node_tree.nodes.new("ShaderNodeNormalMap")
        links.new(normal.outputs["Color"], normal_map.inputs["Color"])
        links.new(normal_map.outputs["Normal"], shader.inputs["Normal"])
        material_cache[name] = result
        return result

    def vector(value):
        return value.copy() if isinstance(value, Vector) else Vector(value)

    def activate(object_):
        bpy.ops.object.select_all(action="DESELECT")
        object_.select_set(True)
        bpy.context.view_layer.objects.active = object_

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
            "file": (MODEL_DIRECTORY / filename).as_posix(),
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
        scene.cycles.samples = 12
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 4
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGBA"
        scene.render.film_transparent = True
        scene.world.use_nodes = False
        scene.world.color = (0.115, 0.145, 0.19)
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
        rig_preview()
        key = area_light("Boite_a_lumiere", (-3.2, 5.3, -3.9), 630, 3.8, (1.0, 0.91, 0.82))
        key.data.shape, key.data.size_y = "RECTANGLE", 0.72
        fill = area_light("Reflet_froid", (3.4, 2.8, -1.9), 170, 2.9, (0.58, 0.77, 1.0))
        fill.data.shape, fill.data.size_y = "RECTANGLE", 0.48
        area_light("Contour_ambre", (2.1, 3.6, 3.2), 600, 1.9, (1.0, 0.64, 0.36))
        area_light("Lumiere_dorsale", (-2.0, 2.5, 2.4), 250, 2.0, (0.72, 0.89, 1.0))
        camera((-2.5, 1.72, -5.3), (0, 0.94, 0), 98)
        scene.render.resolution_x = 850
        scene.render.resolution_y = 1400
        scene.render.filepath = str(render_directory / "VenusSuit_front.png")
        bpy.ops.render.render(write_still=True)
        camera((3.0, 1.75, 5.2), (0, 0.94, 0.1), 98)
        scene.render.filepath = str(render_directory / "VenusSuit_back.png")
        bpy.ops.render.render(write_still=True)
        camera((-1.15, 1.88, -2.35), (0, 1.483, -0.02), 98)
        scene.render.resolution_x = 512
        scene.render.resolution_y = 512
        scene.render.filepath = str(render_directory / "VenusSuit_icon.png")
        bpy.ops.render.render(write_still=True)
        if args.save_blend:
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=str(args.save_blend.resolve()))

    reports = []
    for level in (3, 2, 1, 0):
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.object.delete(use_global=False)
        VenusSuit(level, positions, material).build()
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
    command = [blender, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(Path(__file__).resolve()),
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
