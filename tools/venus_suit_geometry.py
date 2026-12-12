"""Je construis les coques de la tenue en millimètres dans le repère du squelette du jeu."""

from math import copysign, cos, pi, radians, sin

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.geometry import interpolate_bezier


ARMOR, JOINT, PACK = "DonJVenusArmor", "DonJVenusJoint", "DonJVenusPack"
HELMET, COLLAR = "DonJVenusHelmet", "DonJVenusCollar"
GLASS, LIGHTS = "DonJVenusVisor", "DonJVenusLightsHead"
CHEST, HEAD, PELVIS = "SE_RigRibcage", "SE_RigHead", "SE_RigPelvis"
WHITE, DARK, ORANGE, COPPER, FABRIC, TITANIUM, AMBER, SLATE = range(8)
BADGE, SCREEN, HOT, GRILLE, ICE, GOLD, RUBBER, STRIPES = range(8, 16)
LABELS = {BADGE, SCREEN, HOT, GRILLE, ICE, AMBER, STRIPES}
SIDES = (-1, 1)


def along(direction):
    # L'axe Y remonte le membre. Sa face avant reste orientée vers le -Z du personnage.
    y = direction.normalized()
    x = y.cross(Vector((0, 0, 1))).normalized()
    return Matrix((x, y, x.cross(y))).transposed()


def tile_uv(tile, u, v):
    return ((tile % 4 + 0.07 + 0.86 * u) / 4, (3 - tile // 4 + 0.07 + 0.86 * v) / 4)


class Frame:
    """Je garde les UV dans le repère local de la pièce quand j'oriente celle-ci sur l'os."""

    def __init__(self, build, bone, origin, part=ARMOR, basis=None):
        self.build = build
        self.level = build.level
        self.bone, self.part = bone, part
        self.origin = Vector(origin)
        self.basis = basis if basis is not None else Matrix.Identity(3)

    def at(self, x=0, y=0, z=0, rx=0, ry=0, rz=0, part=None, bone=None):
        basis = self.basis @ Euler(tuple(map(radians, (rx, ry, rz)))).to_matrix()
        return Frame(self.build, bone or self.bone, self.origin + self.basis @ Vector((x, y, z)),
                     part or self.part, basis)

    def mesh(self, name, points, faces, tile, smooth=False, uv=None, bevel=0):
        data = bpy.data.meshes.new(name)
        data.from_pydata(points, [], faces)
        if bevel and self.level == 0:
            bm = bmesh.new()
            bm.from_mesh(data)
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1,
                            affect="EDGES", clamp_overlap=True)
            bm.to_mesh(data)
            bm.free()
        data.update()
        coords = [v.co.copy() for v in data.vertices]
        layer = data.uv_layers.new(name="UVMap")
        if uv is None:
            low = [min(v[i] for v in coords) for i in range(3)]
            size = [max(0.001, max(v[i] for v in coords) - low[i]) for i in range(3)]
            normalized = [tuple((v[i] - low[i]) / size[i] for i in range(3)) for v in coords]
        for face in data.polygons:
            face.use_smooth = smooth if isinstance(smooth, bool) else smooth[face.index]
            patch = tile if isinstance(tile, int) else tile[face.index]
            normal = face.normal
            axis = max(range(3), key=lambda k: abs(normal[k]))
            # Seule la face utile porte la sérigraphie. Le chant reste en métal sombre.
            if patch in LABELS and normal.z > -0.999:
                patch = DARK
            for loop in face.loop_indices:
                idx = data.loops[loop].vertex_index
                if uv is not None:
                    u, v = uv[idx]
                else:
                    x, y, z = normalized[idx]
                    if axis == 2:
                        u, v = (x if normal.z > 0 else 1 - x), y
                    elif axis == 0:
                        u, v = z, y
                    else:
                        u, v = x, z
                layer.data[loop].uv = tile_uv(patch, u, v)
        # Blender calcule les tangentes des triangles et quadrilatères uniquement.
        # Je découpe les couvercles après la pose des UV pour en garder le motif intact.
        if any(len(face.vertices) > 4 for face in data.polygons):
            bm = bmesh.new()
            bm.from_mesh(data)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
            bm.to_mesh(data)
            bm.free()
        transform = self.basis.to_4x4()
        transform.translation = self.origin
        data.transform(Matrix.Scale(0.001, 4) @ transform)
        data.update()
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj["suit_bone"], obj["suit_part"] = self.bone, self.part
        group = obj.vertex_groups.new(name=self.bone)
        group.add(list(range(len(data.vertices))), 1.0, "REPLACE")
        data.materials.append(self.build.material(self.part))

    def shell(self, name, sections, tile, shape=2, steps=None):
        # Chaque coupe donne la hauteur, les deux demi-axes et le décalage en profondeur.
        # Une cinquième valeur habille la bande qui rejoint la coupe suivante.
        n = (steps or (24, 14, 10, 8))[self.level]
        points, faces, tiles = [], [], []

        def profile(t):
            return copysign(abs(t) ** (2 / shape), t)

        for j, section in enumerate(sections):
            y, w, d, z = section[:4]
            for i in range(n):
                theta = 2 * pi * i / n
                points.append((w * profile(sin(theta)), y, z - d * profile(cos(theta))))
                if j:
                    a, b = (j - 1) * n + i, (j - 1) * n + (i + 1) % n
                    faces.append((a, a + n, b + n, b))
                    prev = sections[j - 1]
                    tiles.append(prev[4] if len(prev) == 5 else tile)
        # Je triangule les fonds depuis leur centre. Sur une petite vis, trois points
        # consécutifs du bord peuvent devenir alignés après le passage au format MWM.
        smooth = [True] * len(faces)
        ends = ((0, 0, tiles[0]), (-1, len(points) - n, tiles[-1]))
        for j, offset, finish in ends:
            center = len(points)
            points.append((0, sections[j][0], sections[j][3]))
            for i in range(n):
                a, b = offset + i, offset + (i + 1) % n
                faces.append((center, a, b) if j == 0 else (center, b, a))
                tiles.append(finish)
                smooth.append(False)
        self.mesh(name, points, faces, tiles, smooth)

    def plate(self, name, outline, depth, tile, bevel=3):
        # Je rétablis l'ordre des sommets après la symétrie gauche/droite.
        n = len(outline)
        winding = sum(x * outline[(i + 1) % n][1] - y * outline[(i + 1) % n][0]
                      for i, (x, y) in enumerate(outline))
        if winding < 0:
            outline = outline[::-1]
        points = [(x, y, z) for z in (-depth / 2, depth / 2) for x, y in outline]
        faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
        edge = min(bevel, depth * 0.38)
        self.mesh(name, points, faces, tile, bevel=edge)

    def box(self, name, size, tile, bevel=3, cut=0):
        w, h, d = size[0] / 2, size[1] / 2, size[2]
        if cut and self.level < 3:
            k = min(cut, w * 0.8, h * 0.8)
            corners = [(-w + k, -h), (w - k, -h), (w, -h + k), (w, h - k),
                       (w - k, h), (-w + k, h), (-w, h - k), (-w, -h + k)]
        else:
            corners = [(-w, -h), (w, -h), (w, h), (-w, h)]
        self.plate(name, corners, d, tile, bevel)

    def disc(self, name, radius, depth, tile, lip=0):
        r, h = radius, depth / 2
        profile = [(-h, r, r, 0), (h, r, r, 0)]
        if lip and self.level == 0:
            profile = [(-h, r, r, 0), (h - lip, r, r, 0), (h, r - lip, r - lip, 0)]
        steps = (16, 10, 8, 6) if r > 10 else (8, 6, 6, 5)
        self.at(rx=-90).shell(name, profile, tile, steps=steps)

    def tube(self, name, controls, radius, tile):
        # Courbe de Bézier cubique avec un repère transporté le long du flexible.
        path = interpolate_bezier(*(Vector(p) for p in controls), (15, 9, 6, 4)[self.level])
        n = (10, 8, 6, 5)[self.level]
        points, faces = [], []
        axis = (path[1] - path[0]).orthogonal().normalized()
        for j, center in enumerate(path):
            tangent = (path[min(len(path) - 1, j + 1)] - path[max(0, j - 1)]).normalized()
            other = tangent.cross(axis).normalized()
            axis = other.cross(tangent)
            for i in range(n):
                angle = 2 * pi * i / n
                points.append(center + radius * (cos(angle) * axis + sin(angle) * other))
                if j:
                    a, b = (j - 1) * n + i, (j - 1) * n + (i + 1) % n
                    faces.append((a, b, b + n, a + n))
        self.mesh(name, points, faces, tile, True)


class VenusSuit:
    def __init__(self, level, positions, material):
        self.level, self.material = level, material
        self.pos = {name: v * 1000 for name, v in positions.items()}

    def frame(self, bone, part=ARMOR, toward=None):
        origin = self.pos[bone]
        basis = along(origin - self.pos[toward]) if toward else None
        return Frame(self, bone, origin, part, basis)

    def build(self):
        self.helmet()
        self.torso()
        self.pack()
        for side, sign in (("L", -1), ("R", 1)):
            self.arm("SE_Rig" + side, sign)
            self.leg("SE_Rig" + side, sign)

    def visor(self, helmet):
        # Une seule nappe d'or bombée, sans rupture des reflets aux tempes.
        # Je relie son contour au casque par des lèvres concentriques indépendantes du verre.
        cols, rows = (32, 24, 16, 10)[self.level], (16, 12, 8, 6)[self.level]
        points, faces, uv = [], [], []
        for j in range(rows + 1):
            t = 2 * j / rows - 1
            arc = 1.12 - 0.075 * t * t - 0.14 * t ** 8 + 0.035 * t
            for i in range(cols + 1):
                u = 2 * i / cols - 1
                angle = u * arc
                x = 168 * sin(angle)
                y = 5 + t * (76 - 10 * u ** 4) + 10 * u * u
                z = -201 * cos(angle) + 0.0031 * (y - 5) ** 2
                points.append((x, y, z))
                uv.append((0.5 - u * 0.5, (t + 1) / 2))
                if i < cols and j < rows:
                    a = j * (cols + 1) + i
                    faces.append((a, a + cols + 1, a + cols + 2, a + 1))
        helmet.at(part=GLASS, bone="SE_RigHelmetGlassBone").mesh(
            "Visiere_or", points, faces, GOLD, True, uv)

        edge = list(range(cols)) + [j * (cols + 1) + cols for j in range(rows)]
        edge += [rows * (cols + 1) + i for i in range(cols, 0, -1)]
        edge += [j * (cols + 1) for j in range(rows, 0, -1)]
        lip, faces, tiles = [], [], []
        rings = [(0.986, 0.97, 6, DARK), (1.0, 1.0, -4, DARK), (1.015, 1.04, -5, COPPER),
                 (1.032, 1.09, -3, DARK), (1.053, 1.17, 7, DARK),
                 (1.054, 1.19, 17, WHITE), (0.885, 1.18, 88, WHITE)]
        n = len(edge)
        for j, (sx, sy, inset, tile) in enumerate(rings):
            for i, index in enumerate(edge):
                x, y, z = points[index]
                lip.append((x * sx, 5 + (y - 5) * sy, z + inset))
                if j:
                    a, b = (j - 1) * n + i, (j - 1) * n + (i + 1) % n
                    faces.append((a, b, b + n, a + n))
                    tiles.append(rings[j - 1][3])
        helmet.mesh("Sertissage_visiere", lip, faces, tiles, True)

    def helmet(self):
        collar = self.frame(CHEST, COLLAR).at(0, 82, -16)
        collar.shell("Verrou_de_col", [
            (-46, 135, 135, 0), (-22, 160, 159, 0, SLATE), (-14, 165, 162, 0, DARK),
            (1, 165, 162, 0, ORANGE), (8, 162, 160, 0, TITANIUM),
            (17, 153, 152, 0), (19, 132, 138, 0), (48, 119, 124, 0)], DARK)
        h = self.frame(HEAD, HELMET).at(0, 16, 0)
        h.shell("Casque_composite", [
            (-152, 112, 121, -5, DARK), (-134, 129, 141, -7, DARK),
            (-123, 133, 149, -9, TITANIUM), (-117, 137, 154, -10),
            (-95, 144, 162, -11), (-62, 152, 165, -2, DARK),
            (-30, 157, 165, 3, DARK), (18, 158, 163, 5, DARK), (50, 155, 159, 7),
            (86, 145, 147, 5), (118, 127, 131, 6), (145, 98, 102, 8),
            (163, 63, 65, 9), (171, 25, 30, 9), (172, 8, 10, 9)], WHITE, 2.15, (40, 28, 20, 12))
        self.visor(h)
        h.at(0, -103, -170, rx=16).plate("Mentonniere",
            [(-84, 15), (-62, -17), (-39, -25), (39, -25), (62, -17), (84, 15)],
            31, WHITE, 5)
        h.at(0, -106, -187, rx=16).box("Filtre", (87, 25, 8), DARK, 2, 9)
        if self.level < 2:
            for x in range(-30, 31, 10):
                h.at(x, -106, -192, rx=16, rz=-12).box("Lamelle_filtre", (3, 15, 3), SLATE, 0)
        rear = h.at(0, -4, 161, ry=180)
        rear.box("Nucale", (148, 87, 24), DARK, 5, 23)
        rear.at(0, 11, -13).box("Bande_nucale", (127, 23, 6), ORANGE, 1, 7)
        rear.at(0, -14, -13).box("Feu_nucal", (75, 12, 5), ICE, 1)
        for s in SIDES:
            ear = h.at(150 * s, 9, 0, ry=-90 * s)
            ear.disc("Charniere", 68, 23, DARK, 4)
            ear.at(z=-14).disc("Cerclage", 57, 14, ORANGE, 4)
            ear.at(z=-21).disc("Pivot", 43, 9, TITANIUM, 3)
            ear.at(z=-26).disc("Entretoise", 34, 8, DARK, 3)
            ear.at(z=-35).box("Verrou", (30, 8, 5), DARK, 0, 2)
            lamp = h.at(149 * s, 65, -65, ry=-28 * s)
            lamp.box("Optique", (48, 44, 58), DARK, 5, 10)
            lamp.at(z=-30, part=LIGHTS).box("Phare", (38, 27, 6), ICE, 1, 5)
            ear.at(z=-31).disc("Chapeau_pivot", 20, 6, TITANIUM, 1)
            if self.level == 0:
                h.at(s * 134, -73, -89, ry=-55 * s, rz=s * 18).box(
                    "Ecope_du_casque", (77, 32, 17), DARK, 3, 9)
                h.at(s * 142, -73, -94, ry=-55 * s, rz=s * 18).box(
                    "Ecope_insert", (57, 12, 5), ORANGE, 1, 4)
                for angle in range(0, 360, 60):
                    ear.at(rz=angle).at(0, 49, -22).disc("Vis_charniere", 4, 4, DARK)
        # Je reprends les coupes de la calotte avec un léger relief continu jusque dans la nuque.
        path = [(85, -146), (119, -129), (148, -98), (167, -57), (175, -21),
                (176, 9), (175, 39), (167, 75), (148, 114), (119, 141), (86, 156),
                (44, 170)]
        points, faces, tiles = [], [], []
        for j, (y, z) in enumerate(path):
            for i, x in enumerate((-34, -28, -24, -10, 10, 24, 28, 34)):
                depth = 14 if i in (0, 7) or j in (0, len(path)-1) else 0
                points.append((x, y*(1-depth/160), z*(1-depth/160)))
                if j and i:
                    a = 8*(j-1)+i-1
                    faces.append((a, a+8, a+9, a+1))
                    tiles.append((WHITE, DARK, ORANGE, WHITE, ORANGE, DARK, WHITE)[i-1])
        h.mesh("Filets_de_casque", points, faces, tiles, True)

    def torso(self):
        chest = self.frame(CHEST).at(0, -100, -22)
        chest.at(part=JOINT).shell("Plastron_souple", [
            (-181, 139, 111, 6), (-112, 172, 137, 8), (14, 199, 144, 9),
            (93, 214, 143, 13), (143, 182, 134, 10), (171, 126, 116, 10)], FABRIC, 2.5)
        chest.shell("Cuirasse", [
            (-126, 160, 139, 9, DARK), (-108, 181, 151, 6, SLATE),
            (-86, 190, 156, 3), (6, 215, 169, 5), (85, 220, 164, 9),
            (132, 197, 149, 9, ORANGE), (152, 177, 139, 6, DARK),
            (163, 137, 129, 6)], WHITE, 2.65)
        chest.at(0, 0, -163).plate("Chassis_ventral", [
            (-83, 42), (-71, 83), (71, 83), (83, 42), (95, -66),
            (50, -113), (-50, -113), (-95, -66)], 27, DARK, 6)
        chest.at(0, 22, -178).box("Cadre_ecusson", (93, 94, 13), TITANIUM, 3, 10)
        chest.at(0, 22, -186).box("Ecusson_Venus", (86, 86, 7), BADGE, 1, 7)
        chest.at(0, -58, -180).box("Temoin_frontal", (93, 18, 8), ICE, 1, 6)
        for s in SIDES:
            # Deux ailes de céramique suivent le volume du torse et encadrent l'écusson.
            wing = chest.at(125 * s, 0, -152, ry=-s * 24)
            wing.plate("Aile_pectorale", [(s * x, y) for x, y in (
                (-64, 78), (-21, 124), (63, 117), (90, 71), (79, 10),
                (36, -36), (-15, -45), (-64, 0))], 46, WHITE, 6)
            wing.at(z=-24).plate("Chevron", [(s * x, y) for x, y in (
                (-61, 58), (41, 104), (60, 98), (74, 74), (-61, 17))], 6, ORANGE, 1)
            wing.at(-s * 9, 12, -24, rz=s * 23).box("Fente_pectorale", (76, 8, 5), DARK, 1)
            if self.level == 0:
                for x, y in ((-39, 77), (53, 12)):
                    wing.at(s * x, y, -25).disc("Ecrou", 6, 5, SLATE, 1)
            port = chest.at(122 * s, -62, -149, ry=-s * 23)
            port.disc("Boitier_raccord", 46, 49, DARK, 5)
            port.at(z=-25).disc("Bague_raccord", 35, 18, TITANIUM, 3)
            port.at(z=-34).disc("Joint_raccord", 27, 11, ORANGE, 2)
            port.at(z=-41).disc("Raccord", 20, 13, DARK, 2)
            if self.level < 3:
                # Le flexible et ses deux raccords restent sur le même os pendant la marche.
                chest.tube("Retour_froid", [(138*s, -62, -187), (165*s, -62, -240),
                           (220*s, -191, -136), (201*s, -177, 21)], 16, DARK)
                chest.tube("Depart_froid", [(201*s, -177, 21), (192*s, -168, 130),
                           (191*s, -202, 195), (180*s, -179, 253)], 16, DARK)
                chest.at(202*s, -177, 17).disc("Bride_flexible", 19, 34, TITANIUM, 2)
        for i, bone in enumerate(("SE_RigSpine2", "SE_RigSpine3")):
            abdomen = self.frame(bone)
            abdomen.at(part=JOINT).shell("Ceinture_souple", [
                (-106, 142, 114, 0), (-77, 165, 132, 0), (12, 163, 131, 0),
                (78, 167, 134, 0), (100, 146, 122, 0)], FABRIC, 2.5)
            for k in range(2):
                segment = abdomen.at(0, -49 + 58*k, -2)
                segment.shell("Lamelle_abdominale", [
                    (-29, 158, 133, 0), (-16, 171, 141, 0),
                    (17, 177, 142, 0), (24, 166, 136, 0)], DARK, 2.65)
                segment.at(0, 0, -139, rx=8).plate("Ecaille_abdominale", [
                    (-115, 24), (-98, -7), (-37, -23), (37, -23), (98, -7), (115, 24)],
                    21, SLATE if k == 0 else WHITE, 4)
        hip = self.frame(PELVIS)
        hip.at(part=JOINT).shell("Harnais_pelvien", [
            (-138, 82, 81, 11), (-105, 150, 100, 10), (-50, 193, 139, 6),
            (22, 185, 143, 0), (87, 155, 132, 0)], FABRIC, 2.35)
        hip.at(0, -35, -125, rx=16).plate("Garde_bassin", [
            (-111, 51), (111, 51), (59, -35), (37, -62), (-37, -62), (-59, -35)],
            39, SLATE, 6)
        hip.shell("Baudrier", [(2, 184, 142, 0), (10, 200, 156, 0),
                  (27, 201, 157, 0, ORANGE), (53, 201, 157, 0), (71, 199, 156, 0),
                  (80, 182, 146, 0)], DARK, 2.6)
        hip.at(0, 40, -158).box("Boucle", (120, 71, 32), TITANIUM, 4, 12)
        hip.at(0, 40, -175).box("Verrou_boucle", (90, 48, 12), DARK, 2, 8)
        hip.at(0, 40, -183).box("Detrompeur", (48, 26, 7), ORANGE, 1, 6)
        back = hip.at(0, 0, 142, ry=180)
        back.at(y=35).box("Ancrage_lombaire", (194, 80, 45), SLATE, 6, 14)
        back.at(y=36, z=-24).box("Rail_lombaire", (145, 41, 12), DARK, 2, 8)
        back.at(y=36, z=-31).box("Rail_insert", (83, 15, 5), TITANIUM, 1)
        for s in SIDES:
            back.at(90*s, -36, 16, rx=12, ry=-s*23).plate("Renfort_hanche",
                [(x*s, y) for x, y in ((-78, 20), (56, 20), (70, -5),
                  (26, -48), (-43, -53), (-67, -27))], 25, DARK, 4)
            pocket = hip.at(151*s, 20, -107, ry=-s*41)
            pocket.box("Poche_de_ceinture", (88, 104, 55), DARK, 6, 12)
            pocket.at(0, 22, -27).box("Rabat", (84, 49, 16), SLATE, 3, 8)
            pocket.at(0, -3, -34).box("Attache", (29, 35, 8), TITANIUM, 1, 3)

    def pack(self):
        # Dans ce repère le -Z local pointe vers le dos, les marquages restent à l'endroit.
        pack = self.frame(CHEST, PACK).at(0, -117, 230, ry=180)
        pack.at(z=90).box("Cadre_dorsal", (370, 466, 107), DARK, 12, 51)
        pack.shell("Centrale_thermique", [
            (-251, 118, 71, -1), (-225, 148, 106, -3), (-164, 151, 110, -4),
            (130, 159, 108, -5), (196, 146, 97, 1), (228, 109, 78, 4)], SLATE, 3.6)
        pack.at(0, 0, -103).box("Radiateur", (271, 354, 53), DARK, 8, 39)
        pack.at(0, 144, -129).plate("Capot_superieur", [
            (-145, 24), (-106, 73), (106, 73), (145, 24), (132, -20),
            (53, -47), (-53, -47), (-132, -20)], 53, WHITE, 7)
        pack.at(0, 133, -158).plate("Traverse_orange", [
            (-133, 16), (-43, 0), (43, 0), (133, 16),
            (125, -5), (52, -29), (-52, -29), (-125, -5)], 7, ORANGE, 1)
        pack.at(0, 152, -164).box("Identite_dorsale", (94, 94, 18), BADGE, 2, 10)
        pack.at(0, -12, -136).box("Nervure_centrale", (40, 245, 23), SLATE, 4, 9)
        pack.at(0, -6, -149).box("Niveau_batterie", (22, 185, 7), ICE, 1, 4)
        if self.level < 2:
            for y in range(-73, 82, 25):
                pack.at(0, y, -154).box("Segment", (24, 4, 4), DARK, 0)
        pack.at(0, -176, -105).box("Batterie", (272, 111, 73), WHITE, 9, 28)
        pack.at(0, -177, -145).box("Loquet_batterie", (172, 87, 21), DARK, 4, 19)
        pack.at(0, -177, -157).box("Danger_thermique", (70, 70, 7), HOT, 1, 5)
        for s in SIDES:
            pack.at(s*80, -12, -130).box("Ailettes_fines", (96, 213, 11), GRILLE, 2, 8)
            count = (10, 7, 4, 0)[self.level]
            for i in range(count):
                y = -104 + i * 184 / (count - 1)
                pack.at(80*s, y, -144, rx=-21, rz=7*s).box(
                    "Deflecteur", (99, 7, 27), TITANIUM, 1 if self.level == 0 else 0)
            tank = pack.at(187*s, 4, 5)
            tank.shell("Accumulateur", [
                (-207, 27, 38, 0), (-184, 54, 68, 0, TITANIUM), (-153, 59, 73, 0),
                (-119, 59, 76, 0, ORANGE), (110, 59, 76, 0), (140, 59, 74, 0, TITANIUM),
                (163, 56, 71, 0), (186, 47, 60, 0), (202, 25, 30, 0)], DARK, 2.45)
            tank.at(0, 5, -63).plate("Longeron", [(s*x, y) for x, y in (
                (-40, -110), (-35, 155), (2, 187), (44, 142),
                (44, -111), (12, -165), (-8, -165))], 59, WHITE, 8)
            tank.at(1*s, 57, -94).box("Marque_reservoir", (70, 79, 10), ORANGE, 2, 7)
            if self.level < 2:
                for j in range(3):
                    tank.at(0, 40+16*j, -100, rz=12*s).box("Ouie_reservoir", (42, 6, 4), DARK, 1)
                side = tank.at(s*57, -3, 0, ry=-s*90)
                side.box("Rail_reservoir", (54, 285, 14), DARK, 3, 11)
                side.at(z=-8).box("Rail_isolant", (34, 244, 7), TITANIUM, 1, 6)
            tank.at(0, -38, -94).box("Feu_lateral", (31, 82, 12), DARK, 2, 7)
            tank.at(0, -38, -101).box("Balise", (19, 62, 6), AMBER, 1)
            if self.level < 2:
                for y in (-168, 152):
                    tank.at(0, y, 0).shell("Bride", [
                        (-7, 61, 77, 0), (7, 61, 77, 0)], DARK, 2.4, (16, 12, 8, 6))
                tank.tube("Collecteur", [(0, 160, 4), (0, 250, 4),
                          (-s*67, 254, -13), (-s*76, 177, -21)], 15, DARK)
                tank.at(0, 196, 4, rx=90).disc("Ecrou_haut", 21, 21, COPPER, 3)
                for y in (-143, 125):
                    tank.at(0, y, -96).disc("Goujon", 8, 5, TITANIUM, 1)
                pack.at(58*s, -177, -157).box("Prise_batterie", (21, 39, 12), ORANGE, 2)

    def padding(self, frame, name, length, radius, folds):
        # Une enveloppe continue couvre les extrémités sous les coques, y compris au pli du membre.
        r = radius
        profile = [(-length - r*0.52, r*0.46, r*0.48, 0),
                   (-length - r*0.34, r*0.70, r*0.72, 0), (-length, r*0.81, r*0.84, 0)]
        if self.level == 0:
            for y in folds:
                w = r * (1 + y / length * 0.16)
                profile.extend([(y-7, w, w, 0), (y, w+5, w+5, 0), (y+7, w, w, 0)])
        profile.extend([(0, r, r*1.04, 0), (r*0.47, r*0.88, r*0.92, 0),
                        (r*0.85, r*0.53, r*0.57, 0), (r*0.99, r*0.15, r*0.15, 0)])
        frame.at(part=JOINT).shell(name, profile, FABRIC, 2.1, (16, 10, 8, 6))

    def arm(self, prefix, s):
        upper, fore, palm = (prefix + bone for bone in ("Upperarm", "Forearm1", "Palm"))
        arm = self.frame(upper, toward=fore)
        self.padding(arm, "Manche", 273, 73, (-249, -228, -209, -187))
        arm.shell("Brassard", [
            (-194, 66, 70, 0), (-184, 76, 78, 0, SLATE), (-158, 80, 83, 0),
            (-132, 82, 85, 0, DARK), (-119, 83, 86, 0), (-62, 87, 90, 0)], WHITE, 2.4)
        shoulder = arm.at(s*14, -19, 0)
        shoulder.shell("Epauliere", [
            (-97, 87, 96, 0, DARK), (-87, 101, 109, 0, TITANIUM), (-81, 103, 111, 0),
            (-58, 105, 113, 0), (-52, 104, 113, 0, ORANGE), (13, 105, 111, 0, ORANGE),
            (40, 100, 103, 1), (74, 81, 82, 2), (99, 48, 51, 2), (105, 18, 19, 2)],
            WHITE, 2.3)
        pauldron = shoulder.at(99*s, -13, 0, ry=-s*90)
        pauldron.box("Support_insigne", (103, 93, 23), DARK, 4, 18)
        pauldron.at(z=-12).box("Insigne", (81, 81, 6), BADGE, 1, 8)
        f = self.frame(fore, toward=palm)
        self.padding(f, "Coude", 253, 66, (-71, -51, -31, -11))
        f.shell("Manchette", [
            (-249, 52, 52, 0, DARK), (-244, 59, 61, 0, TITANIUM), (-233, 61, 63, 0, DARK),
            (-210, 62, 64, 0, ORANGE), (-191, 64, 68, 0, SLATE), (-183, 65, 69, 0),
            (-114, 76, 79, 0), (-87, 75, 79, 0, DARK), (-77, 70, 72, 0)], WHITE, 2.45)
        guard = f.at(s*67, -141, 0, ry=-90*s, rz=0)
        guard.box("Protection_avant_bras", (97, 116, 35), DARK, 5, 18)
        if s == -1:
            guard.at(z=-19, rz=90*s).box("Ordinateur_poignet", (106, 78, 9), SCREEN, 1, 5)
        else:
            guard.at(z=-18).box("Capot_poignet", (77, 101, 12), WHITE, 3, 10)
            guard.at(z=-25).box("Verrou_poignet", (52, 21, 6), ORANGE, 1)
        elbow = f.at(59*s, 2, 0, ry=-90*s)
        elbow.disc("Coudiere", 52, 30, DARK, 5)
        elbow.at(z=-15).disc("Pivot_coude", 37, 13, SLATE, 4)
        if self.level < 2:
            elbow.at(z=-22).disc("Vis_coude", 19, 9, TITANIUM, 2)
            f.at(0, -138, -76, rx=7).box("Indicateur_poignet", (30, 65, 8), DARK, 2, 7)
            f.at(0, -138, -81, rx=7).box("Voyant_poignet", (16, 48, 5), ICE, 1)
        hand = self.frame(palm, JOINT, prefix + "_Middle_1")
        hand.shell("Gant", [
            (-132, 20, 42, 0), (-109, 28, 54, 0), (-70, 34, 52, -3),
            (-36, 36, 46, -3), (-12, 42, 44, 0, DARK), (18, 41, 43, 0)], FABRIC, 2.5,
            (16, 12, 8, 6))
        hand.at(29*s, -72, 0, ry=-90*s, part=ARMOR).box("Dos_du_gant", (84, 71, 20), SLATE, 4, 14)
        if self.level == 0:
            for z in (-29, -7, 15, 37):
                hand.at(25*s, -115, z, ry=-90*s).box("Protege_articulation", (17, 26, 12), DARK, 3)
            for offset in (-167, -152, -137):
                arm.at(0, offset, -83).box("Couture_biceps", (53, 6, 6), DARK, 1)
        for finger in ("Thumb", "Index", "Middle", "Ring", "Little"):
            joints = [prefix + "_" + finger + "_" + str(i) for i in range(1, 4)]
            for i, bone in enumerate(joints):
                start = self.pos[bone]
                direction = start - self.pos[joints[i+1]] if i < 2 else (self.pos[joints[i-1]] - start)*0.72
                length = direction.length
                r = 14 if finger == "Thumb" else (11.5 if finger == "Little" else 12.5)
                phalanx = Frame(self, bone, start, JOINT, along(direction))
                if self.level >= 2:
                    # De loin je conserve chaque phalange, sans les reliefs de ses coutures.
                    phalanx.shell("Doigt_" + finger, [(-length-3, r, r, 0), (3, r, r, 0)],
                                  FABRIC, steps=(10, 8, 5, 4))
                    continue
                phalanx.shell("Doigt_" + finger, [
                    (-length-5, r*0.66, r*0.66, 0), (-length+2, r*0.95, r*0.95, 0),
                    (-9, r, r, 0, SLATE if i == 0 else DARK), (2, r, r, 0),
                    (7, 0.72*r, 0.72*r, 0)], FABRIC, 2.3, (10, 8, 6, 5))

    def leg(self, prefix, s):
        thigh, calf, foot = (prefix + bone for bone in ("Thigh", "Calf", "Foot"))
        upper = self.frame(thigh, toward=calf)
        self.padding(upper, "Cuissard", 364, 94, (-335, -315, -295, -274, -253))
        upper.shell("Cuisse", [
            (-259, 81, 87, 0), (-251, 89, 98, 0, SLATE), (-217, 92, 102, 1),
            (-206, 93, 103, 1, FABRIC), (-99, 100, 110, 0, DARK),
            (-84, 100, 110, 0, SLATE), (-52, 98, 107, 0)], DARK, 2.4)
        guard = upper.at(0, -149, -102, rx=-3)
        guard.plate("Coque_femorale", [(s*x, y) for x, y in (
            (-63, -51), (-52, 68), (-32, 99), (43, 74),
            (73, 33), (59, -73), (3, -95), (-37, -88))], 34, WHITE, 6)
        guard.at(1*s, 51, -18, rz=-s*17).box("Repere_cuisse", (80, 16, 5), ORANGE, 1)
        if self.level == 0:
            guard.at(1*s, 34, -18, rz=-s*17).box("Filet_cuisse", (80, 4, 4), DARK, 0)
            for y in (-37, -49, -61):
                guard.at(7*s, y, -18).box("Ouie_cuisse", (49, 6, 4), DARK, 1)
            for x in SIDES:
                guard.at(43*x, -13, -17).disc("Rivet_cuisse", 4, 4, TITANIUM, 1)
        pouch = upper.at(98*s, -139, 4, ry=-s*90)
        pouch.box("Etui", (148, 185, 59), DARK, 8, 24)
        pouch.at(z=-29).box("Capot_etui", (128, 163, 28), SLATE, 5, 17)
        pouch.at(0, 40, -44).box("Rabat_etui", (124, 69, 17), ORANGE, 3, 10)
        pouch.at(0, 3, -54).box("Boucle_etui", (32, 57, 8), DARK, 2, 4)
        lower = self.frame(calf, toward=foot)
        self.padding(lower, "Mollet", 413, 82, (-120, -99, -78, -57))
        lower.shell("Jambiere", [
            (-356, 69, 74, 0, DARK), (-344, 76, 80, 0, TITANIUM),
            (-326, 77, 82, 0, ORANGE), (-297, 78, 85, 0, DARK), (-285, 79, 87, 0),
            (-219, 88, 98, 8), (-169, 91, 103, 12, SLATE),
            (-136, 88, 100, 10, DARK), (-128, 83, 91, 7)], WHITE, 2.5)
        lower.at(0, -200, -88).plate("Crete_tibiale", [
            (-67, 75), (-45, 99), (45, 99), (67, 75),
            (44, -68), (24, -98), (-24, -98), (-44, -68)], 32, SLATE, 5)
        lower.at(0, -201, -105).plate("Carene_tibiale", [
            (-48, 71), (48, 71), (25, -73), (0, -88), (-25, -73)], 16, WHITE, 4)
        if self.level == 0:
            lower.at(0, -164, -114).box("Prise_tibiale", (58, 27, 6), DARK, 1, 5)
            lower.at(0, -164, -118).box("Renfort_prise", (31, 7, 3), TITANIUM, 0)
            for j in range(2):
                lower.at(0, -213 - 14*j, -114).plate("Fleche_tibiale",
                    [(-27, 8), (0, 1), (27, 8), (27, 0), (0, -7), (-27, 0)], 3, ORANGE, 0)
        lower.at(0, -179, 105, ry=180).box("Insert_mollet", (77, 84, 19), DARK, 3, 12)
        lower.at(0, -179, 116, ry=180).box("Grille_mollet", (58, 60, 6), GRILLE, 1)
        knee = lower.at(0, 0, -84)
        knee.box("Genouillere_souple", (172, 170, 61), DARK, 9, 43)
        knee.at(0, 6, -29).plate("Bouclier_genou", [
            (-77, 27), (-47, 68), (47, 68), (77, 27), (54, -44),
            (24, -76), (-24, -76), (-54, -44)], 35, WHITE, 7)
        knee.at(0, 12, -48).plate("Renfort_genou", [
            (-56, 22), (56, 22), (43, -9), (0, -32), (-43, -9)], 14, SLATE, 3)
        knee.at(0, 19, -56).box("Repere_genou", (79, 13, 5), ORANGE, 1, 3)
        hinge = lower.at(79*s, 0, -6, ry=-s*90)
        hinge.disc("Axe_genou", 58, 32, DARK, 4)
        hinge.at(z=-17).disc("Cache_genou", 42, 17, SLATE, 4)
        if self.level < 2:
            hinge.at(z=-26).disc("Clavette", 22, 7, ORANGE, 2)
            for x in SIDES:
                knee.at(x*51, 41, -48).disc("Vis_genou", 6, 6, TITANIUM, 1)
        # Je conserve la hauteur de la semelle par rapport au pivot de la cheville à tous les LOD.
        boot = self.frame(foot).at(0, 0, -51, ry=-s*4)
        boot.shell("Semelle_isolante", [
            (-100, 85, 154, -7), (-91, 91, 161, -7), (-73, 91, 161, -7, SLATE),
            (-64, 88, 158, -7)], RUBBER, 3.8)
        boot.shell("Bottine", [
            (-67, 87, 155, -7), (-28, 85, 153, -7), (-9, 82, 141, 0),
            (10, 78, 114, 19), (31, 74, 84, 40), (49, 74, 79, 46, SLATE),
            (56, 66, 71, 48, DARK), (87, 60, 67, 51)], DARK, 3)
        boot.at(0, -24, -105, rx=10).box("Pointe", (169, 69, 130), WHITE, 10, 22)
        boot.at(0, -45, -169, rx=10).box("Pare_chocs", (149, 26, 19), DARK, 3, 9)
        boot.at(0, 5, -63, rx=34).box("Cou_de_pied", (131, 77, 38), SLATE, 6, 15)
        boot.at(0, -14, 127, ry=180).box("Talon", (156, 87, 65), SLATE, 6, 19)
        boot.at(0, -9, 160, ry=180).box("Repere_talon", (107, 27, 8), STRIPES, 1)
        if self.level == 0:
            for z in range(-127, 125, 44):
                boot.at(0, -83, z).box("Crampon", (185, 32, 21), RUBBER, 3)
