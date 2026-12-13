"""J'interprète les formes repérées par Magellan sans changer l'échelle de la planète."""

import math
from dataclasses import dataclass

import numpy as np
from scipy import ndimage

if __package__:
    from . import build_venus_assets as base
    from .venus_gis import Landform
else:
    import build_venus_assets as base
    from venus_gis import Landform


RADIUS_KM = base.REFERENCE_RADIUS_METERS / 1000
MARGIN = 40
MAX_LOCAL_GAIN = 7.0
# Au sommet décrit par l'ESA, Mouginis-Mark mesure un complexe de 26 × 30 km.
MAAT = Landform(math.radians(0.9), math.radians(-165.4), 30.0, "caldera", "Maat Mons")


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def normalized_sample(values, rows, cols, wrap=False, fallback=0.0):
    """J'ignore le code zéro avant interpolation, y compris aux limites des lacunes."""
    rows, cols = np.broadcast_arrays(rows, cols)
    row = np.clip(rows, 0, values.shape[0] - 1)
    col = np.mod(cols, values.shape[1]) if wrap else np.clip(cols, 0, values.shape[1] - 1)
    y, x = row.astype(np.int32), col.astype(np.int32)
    y1 = np.minimum(y + 1, values.shape[0] - 1)
    x1 = (x + 1) % values.shape[1] if wrap else np.minimum(x + 1, values.shape[1] - 1)
    dy, dx = (row - y).astype(np.float32), (col - x).astype(np.float32)
    total = np.zeros(rows.shape, np.float32)
    weight = np.zeros_like(total)
    for i, j, w in ((y, x, (1-dy)*(1-dx)), (y, x1, (1-dy)*dx),
                    (y1, x, dy*(1-dx)), (y1, x1, dy*dx)):
        sample = values[i, j]
        total += sample * w
        weight += (sample != 0) * w
    return np.divide(total, weight, out=np.full_like(total, fallback), where=weight > 0), weight


def radar_sample(image, lat, lon):
    # Le géoréférencement USGS donne le coin supérieur gauche, en mètres.
    lon = (lon + np.pi) % (2 * np.pi) - np.pi
    row = (9504888.573436 - lat * base.REFERENCE_RADIUS_METERS) / 2025 - 0.5
    col = (19009777.146872 + lon * base.REFERENCE_RADIUS_METERS) / 2025 - 0.5
    return normalized_sample(image, row, col, wrap=True, fallback=126)


def spherical_noise(vectors, scale, seed):
    # Je projette le même volume irrégulier sur toutes les faces, sans couture aux pôles.
    grid = np.random.default_rng(seed).standard_normal((73, 73, 73), dtype=np.float32)
    coords = tuple(v * scale for v in vectors)
    return ndimage.map_coordinates(grid, coords, mode="grid-wrap", order=1)


def guided_folds(backscatter, confidence, fine):
    # Le tenseur de structure du radar donne la direction locale des rides.
    # Les pixels absents et les bordures de bandes n'impriment aucun sillon dans le sol.
    support = ndimage.gaussian_filter(confidence, 2)
    mean = ndimage.gaussian_filter(backscatter * confidence, 2) / np.maximum(support, 0.001)
    valid = smooth((support - 0.76) / 0.23) * confidence
    image = ndimage.gaussian_filter(np.clip(backscatter - mean, -42, 42) * valid, 0.85)
    gy, gx = np.gradient(image)
    xx = ndimage.gaussian_filter(gx * gx - gy * gy, 3.2)
    xy = ndimage.gaussian_filter(2 * gx * gy, 3.2)
    energy = ndimage.gaussian_filter(gx * gx + gy * gy, 3.2)
    angle = 0.5 * np.arctan2(xy, xx)
    strength = np.hypot(xx, xy) / (energy + 0.25)
    del gy, gx, xx, xy, energy
    rows, cols = np.indices(image.shape, dtype=np.float32)
    dy, dx = np.cos(angle), -np.sin(angle)

    def stretch(y, x):
        out = fine.copy()
        for d in (-6.0, -4.0, -2.0, 2.0, 4.0, 6.0):
            out += ndimage.map_coordinates(fine, (rows + d*y, cols + d*x), order=1, mode="nearest")
        return out * 0.26

    along, across = stretch(dy, dx), stretch(-dx, dy)
    folds = fine + smooth(3.2 * strength) * (along - fine)
    return folds, across, smooth((np.abs(image) - 3) / 13) * valid


def tectonic_relief(folds, cross, masks, rugged, medium, broad):
    """Je distingue les arêtes comprimées, les blocs basculés et les fossés."""
    # La trace d'une faille suit une ligne de niveau du champ orienté. Une
    # marche étroite et son revers incliné donnent des versants dissymétriques.
    field = folds + 0.41 * medium - 0.18 * broad
    strike = np.tanh(6.5 * field)
    crest = np.maximum(0, 1 - np.abs(field) * 1.65)
    scarp = strike - 0.78 * np.tanh(1.45 * field)
    # Les tesserae portent une seconde famille de plis qui recoupe la première.
    secondary = cross - 0.29 * medium + 0.21 * folds
    transverse = np.maximum(0, 1 - 2.1 * np.abs(secondary))
    uplift = 0.74 + 0.38 * rugged
    relief = masks["mountain"] * (1450 * crest + 860 * scarp)
    relief += masks["tessera"] * (1160 * crest + 810 * transverse + 700 * scarp)
    # Deux lèvres et un fond plus plat entre les escarpements des grabens.
    trough = smooth((0.39 - np.abs(field)) / 0.23)
    shoulders = np.maximum(0, 1 - 5.2 * np.abs(np.abs(field) - 0.45))
    tilt = 390 * strike * (1 - 0.42 * trough)
    relief += (masks["rift"] + 0.65 * masks["groove"]) * (680 * shoulders - 1260 * trough + tilt)
    # Les rides de compression et vallées suivent les polylignes relevées.
    # Leur largeur effective reste limitée par le pas de la grille de hauteur.
    relief += np.minimum(1, masks["wrinkle"] * 1.95) * (570 + 190 * np.tanh(medium))
    relief -= np.minimum(1, masks["valley"] * 2.25) * (1190 + 300 * np.tanh(broad))
    # Je renforce le dénivelé des structures cartographiées, en gardant
    # l'orientation des familles de plis et la position des fonds de vallée.
    return relief * uplift * 1.36


def local_relief(h, rough, masks, radar, noise):
    broad, medium, fine = noise
    folds, cross, line = guided_folds(*radar, fine)
    tess, mountains = masks["tessera"], masks["mountain"]
    rift, groove = masks["rift"], masks["groove"]
    volcano, flow = masks["volcano"], masks["flow"]
    crown = masks["corona"]
    # Le gain porte sur les contrastes locaux, jamais sur le rayon moyen.
    # Les hautes terres et les rifts réagissent davantage que les plaines.
    strength = np.maximum.reduce((tess, mountains, rift, groove * 0.85, crown * 0.6))
    rugged = smooth((rough - 1.3) / 4.5)
    gain = np.minimum(MAX_LOCAL_GAIN - 1, 0.22 + 1.28 * rugged + 0.50 * flow
                      + strength * (2.78 + 1.86 * rugged))
    residual = h - ndimage.gaussian_filter(h, 7.5)
    relief = gain * 785 * np.tanh(residual / 785)
    relief += tectonic_relief(folds, cross, masks, rugged, medium, broad)
    # Je souligne les bordures des fossés et des coronae en suivant leurs vrais contours.
    for region, amplitude in ((rift, 1430), (crown, 955)):
        belt = ndimage.gaussian_filter(region, 3.4)
        relief += amplitude * (4 * belt * (1 - belt) * (0.72 + 0.3 * folds) - 0.25 * belt)
    # Les coulées forment des langues à bord franc. Je donne de l'épaisseur
    # aux nappes et j'accentue leur front sans bomber tout leur intérieur.
    sheet = smooth((medium + 0.28 * folds + 0.24 * broad + 0.12) / 0.36)
    front = 4 * sheet * (1 - sheet)
    relief += np.maximum(flow, 0.72 * volcano) * (500 * sheet + 260 * front + 150 * line)
    relief += 435 * 4 * flow * (1 - flow)
    # À 120 km de diamètre, une maille du champ moyen mesure environ 337 m.
    # Je prolonge les contreforts le long des accidents existants, sans poser
    # de rangées de collines dans les plaines lisses ni de motifs par face.
    foothills = ndimage.gaussian_filter(np.maximum(strength, masks["wrinkle"]), 3.0)
    belt = np.maximum(foothills, 0.55 * rugged) * (1 - 0.65 * masks["plain"])
    relief += 590 * belt * np.tanh(1.6 * medium + 0.62 * broad + 0.34 * folds)
    # Le basalte rugueux se fracture par plaques. Les grandes plaines lisses
    # gardent de longues étendues peu accidentées entre les rides mesurées.
    blocks = np.tanh(5.5 * (medium + 0.36 * folds + 0.2 * broad))
    relief += (42 + 235 * rugged + 84 * line) * blocks
    relief += (13 + 75 * rugged) * fine
    # Je recentre les détails pour préserver les plateaux et les dépressions régionales.
    relief -= ndimage.gaussian_filter(relief, 8.5)
    # Une ride sur une haute plaine comme Lakshmi reste basse. Je réduis aussi
    # l'influence des chaînes voisines à l'intérieur du plateau, sans effacer
    # leurs contreforts ni les coulées qui le traversent.
    plateau = masks["plain"] * smooth((h - 2100) / 1600)
    relief *= 1 - 0.72 * plateau * (1 - np.maximum.reduce((strength, volcano, flow)))
    # À l'approche des sommets mesurés je réduis le gain des deux versants
    # pour préserver leur altitude sans découper de plateaux artificiels.
    relief *= 1 - 0.65 * smooth((h - 7500) / 2600)
    return relief, line


@dataclass(frozen=True)
class Structure:
    feature: Landform
    center: np.ndarray
    radius: float
    pixels: float
    existing_depth: float


def prepare_structures(gis, sample, size):
    """Je mesure la dépression déjà présente avant de compléter les remparts."""
    items = list(gis.volcanoes) + list(gis.calderas) + list(gis.craters) + [MAAT]
    # Les volcans sont déjà décrits par leurs contours. Un centre de polygone
    # n'est pas forcément le sommet et ne suffit pas à justifier une caldeira.
    lat, lon = (np.array([getattr(f, name) for f in items]) for name in ("lat", "lon"))
    centers = base.unit_vectors(lat, lon)
    east = np.column_stack((np.cos(lon), np.zeros_like(lon), -np.sin(lon)))
    north = np.cross(centers, east)
    radius = np.array([f.diameter_km / (2 * RADIUS_KM) for f in items])
    angles = np.arange(24) * (np.pi / 12)
    radial = east[:, None] * np.cos(angles)[:, None] + north[:, None] * np.sin(angles)[:, None]

    def ring(r):
        arc = radius[:, None, None] * r
        v = centers[:, None] * np.cos(arc) + radial * np.sin(arc)
        return np.median(sample(np.arcsin(v[:, :, 1]), np.arctan2(v[:, :, 0], v[:, :, 2])), axis=1)

    depth = ring(1) - ring(0.33)
    # Je calcule la taille sur la face dominante en tenant compte de la projection du cube.
    pixels = radius * (size - 1) / np.abs(centers).max(axis=1) ** 1.5
    return [Structure(f, c, r, p, d) for f, c, r, p, d in zip(items, centers, radius, pixels, depth)]


def structure_profile(s, r):
    """Les dimensions sont en mètres réels, la distance r en rayons de l'édifice."""
    f = s.feature
    if f == MAAT:
        # Aux cinq pixels disponibles je conserve la dépression centrale et le
        # rempart commun. Les petits puits ne sont pas résolus individuellement.
        rim = np.exp(-((r - 1.03) / 0.30) ** 2)
        floor = smooth((1.01 - r) / 0.48)
        return (0.28 * rim - 0.72 * floor) * max(0, 960 - s.existing_depth)
    if f.kind == "caldera":
        depth = min(1150, f.diameter_km * 14)
        rim = np.exp(-((r - 1.02) / 0.29) ** 2)
        return (0.4 * rim - 0.6 * smooth((1.05 - r) / 0.48)) * max(0, depth - max(0, s.existing_depth))
    # La profondeur des autres impacts est une estimation morphologique.
    target = 2500 if f.name == "Cleopatra" else min(2150, 205 * math.sqrt(f.diameter_km))
    missing = max(0, target - max(0, s.existing_depth))
    width = max(0.095, 1.7 / s.pixels)
    # La lèvre a une face interne raide et un tablier d'éjectas plus long
    # vers l'extérieur. Les gradins disparaissent sur les petits cratères.
    flank = np.where(r < 1, width, width * 1.9)
    rim = np.maximum(0, 1 - np.abs(r - 1) / (1.7 * flank))
    floor = smooth((1.0 - r) / 0.37)
    bench = smooth((s.pixels - 12) / 10) * smooth((r - 0.66) / 0.07) * smooth((0.89 - r) / 0.10)
    profile = missing * (0.42 * rim - 0.58 * floor + 0.14 * bench)
    # Je restitue les structures internes sans redoubler le creux mesuré.
    if "double" in f.kind or "multiring" in f.kind:
        profile += target * 0.32 * np.exp(-((r - 0.51) / width) ** 2)
        if "multi" in f.kind:
            profile += target * 0.15 * np.exp(-((r - 0.75) / width) ** 2)
    elif "peak" in f.kind:
        profile += target * 0.36 * np.maximum(0, 1 - r / 0.36)
    return profile


def apply_structures(face, size, vectors, structures, relief, medium, masks):
    # Je limite le calcul au rectangle projeté de chaque structure, y compris
    # sur la face voisine si le rempart chevauche une arête.
    axes = np.stack(base.face_vectors(face, 3), axis=2)
    normal = axes[1, 1]
    right = (axes[1, 2] - axes[1, 0]) / math.sqrt(2)
    down = (axes[2, 1] - axes[0, 1]) / math.sqrt(2)
    caldera, ejecta = np.zeros_like(relief), np.zeros_like(relief)
    half = (size - 1) / 2
    for s in structures:
        depth = normal @ s.center
        if depth < 0.48:
            continue
        col = half * (1 + right @ s.center / depth) + MARGIN
        row = half * (1 + down @ s.center / depth) + MARGIN
        pad = math.ceil(2.25 * s.radius * half / (depth * depth)) + 2
        if min(row, col) < -pad or max(row, col) >= len(relief) + pad:
            continue
        patch = tuple(slice(max(0, int(x) - pad), int(x) + pad + 1) for x in (row, col))
        radius = np.sqrt(sum((v[patch] - c) ** 2 for v, c in zip(vectors, s.center))) / s.radius
        # Un impact dégradé est plus irrégulier et partiellement comblé.
        f = s.feature
        if f.kind in ("large", "intermediate"):
            if s.pixels < 5:
                continue
            # À l'intérieur des contours observés j'étire les fronts autour
            # du centre de l'édifice. Le radar fournit le relief général.
            east = np.array([math.cos(f.lon), 0, -math.sin(f.lon)])
            north = np.cross(s.center, east)
            def project(axis):
                return sum(v[patch] * a for v, a in zip(vectors, axis))
            azimuth = np.arctan2(project(east), project(north))
            phase = f.lat * 91 + f.lon * 37
            # Le nombre entier de lobes maintient la continuité à ±π.
            lobes = np.sin((5 + int(f.diameter_km) % 8) * azimuth + phase + 1.8 * radius)
            extent = 0.81 + 0.13 * lobes + 0.11 * np.sin(3 * azimuth + phase) + 0.09 * medium[patch]
            cover = smooth((extent - radius) / 0.14) * smooth(radius / 0.32) * masks["volcano"][patch]
            margins = 4 * cover * (1 - cover)
            relief[patch] += (margins - 0.21 * cover) * min(720, 165 + f.diameter_km * 2.4)
            masks["flow"][patch] = np.maximum(masks["flow"][patch], cover)
            continue
        if f == MAAT:
            dy = (vectors[1][patch] - s.center[1]) / s.radius
            r = np.sqrt(radius ** 2 + ((30 / 26) ** 2 - 1) * dy ** 2)
            r *= 1 + 0.05 * np.tanh(medium[patch])
        irregular = f.kind in ("irregular", "multiple") or f.kind == "caldera"
        if f != MAAT:
            r = radius * (1 + (0.12 if irregular else 0.035) * np.tanh(medium[patch]))
        zone = smooth((1.7 - r) / 0.53)
        if f.kind == "caldera":
            caldera[patch] = np.maximum(caldera[patch], smooth((1.19 - r) / 0.55))
        else:
            ejecta[patch] = np.maximum(ejecta[patch], zone * smooth((r - 0.72) / 0.45))
        if s.pixels < 5:
            continue
        faded = f.degradation.lower().startswith(("vh", "f3", "vm"))
        weight = smooth((s.pixels - 4) / 4) * (0.48 if faded or f.uncertain else 1)
        if f == MAAT:
            weight = 1.0
        shape = structure_profile(s, r)
        # Le bord reconstruit est plus marqué, sans redoubler une profondeur
        # déjà présente dans les mesures de Magellan.
        relief[patch] += weight * zone * (1.25 * shape - 0.8 * relief[patch])
    return caldera, ejecta


def valley_relief(vectors, h, relief, masks, noise):
    """Je dessine des versants de plusieurs centaines de mètres entre les reliefs résolus."""
    broad, medium, fine = noise
    province = spherical_noise(vectors, 19, 2093)
    spine = spherical_noise(vectors, 94, 2101)
    # Les plis se ramifient. Une arête étroite domine un versant plus long,
    # les sillons à fond large laissent des passages entre les massifs.
    fold = ndimage.gaussian_filter(spine + 0.49 * broad + 0.24 * medium, 1.15)
    crest = np.exp(-((fold - 0.21) / np.where(fold < 0.21, 0.48, 0.29)) ** 2)
    foot = np.tanh(1.65 * broad + 0.65 * medium)
    profile = (crest - 0.27) * (3200 + 500 * foot) + 1080 * foot
    profile += crest * (275 * medium + 140 * fine)
    # Les provinces calmes, sommets mesurés et dépressions profondes gardent
    # leur profil. Les plis s'effacent aussi dans les massifs déjà accidentés.
    active = smooth((province + 0.02 - 0.21 * masks["plain"]) / 0.40)
    bounds = smooth((h + 2450) / 1150) * smooth((3600 - h) / 1350)
    detail = ndimage.gaussian_filter(np.abs(relief), 7.0)
    available = 1 - smooth((detail - 540) / 840)
    return profile * active * bounds * available


def bounded_elevation(h, relief):
    # La réserve diminue progressivement au voisinage des extrêmes physiques.
    room = np.where(relief >= 0, base.MAX_ELEVATION_METERS - h, h - base.MIN_ELEVATION_METERS)
    return h + room * np.tanh(relief / np.maximum(room, 1e-4))


def soften_steps(surface, size):
    """Je répartis les marches supérieures à 45° sur les pixels qui les bordent."""
    # La distance horizontale réelle d'une cellule diminue au bord du cube.
    # Je garde l'altitude moyenne de chaque paire, sans lisser la plaine voisine.
    step = 2.0 / (size - 1)
    u = (np.arange(len(surface), dtype=np.float32) - (len(surface) - 1) / 2) * step
    cross = 1 + u[:, None] ** 2
    limits = base.REFERENCE_RADIUS_METERS * step * np.sqrt(cross) / (cross + (u[:-1] + step / 2) ** 2)
    for data in (surface, surface.T):
        for _ in range(6):
            height = np.diff(data, axis=1)
            y, x = np.nonzero(np.abs(height) > limits)
            if not len(y):
                break
            delta = height[y, x]
            correction = 0.45 * (delta - np.sign(delta) * limits[y, x])
            data[y, x] += correction
            data[y, x + 1] -= correction
    return surface


def material_ids(h, slope, curvature, rough, masks, noise, line, caldera, ejecta):
    """Je choisis le faciès dominant après mélange des influences géologiques."""
    broad, medium, fine = noise
    steep = smooth((slope - 0.048) / 0.18)
    debris = smooth((curvature - 0.012) / 0.115)
    high = smooth((h - 1850) / 1650)
    roughness = smooth((rough - 1.2) / 3.9)
    smooth_ground = (1 - roughness) * (1 - steep)
    plain, flow = masks["plain"], masks["flow"]
    volcano = masks["volcano"]
    folded = np.maximum(masks["tessera"], masks["groove"] * 0.8)
    # Les motifs de dépôt suivent de grandes nappes perturbées à plusieurs échelles.
    dust = 0.49 * broad + 0.39 * medium + 0.12 * fine
    weathering = 0.14 * medium + 0.07 * fine
    scores = (
        0.56 + 0.17 * plain + 0.13 * roughness - 0.08 * medium,
        0.25 + 0.63 * flow + 0.39 * volcano + 0.18 * smooth_ground + 0.22 * line - 0.31 * dust,
        0.22 + 0.34 * smooth_ground + 0.15 * plain + 0.48 * dust - 0.16 * line,
        0.23 + 0.72 * debris + 0.24 * steep + 0.62 * ejecta + weathering,
        0.26 + 0.47 * high + 0.29 * masks["mountain"] - 0.3 * volcano + weathering,
        0.19 + 0.82 * folded + 0.21 * line - 0.56 * volcano + weathering,
        1.72 * caldera,
        0.21 + 0.87 * steep + 0.24 * masks["rift"] + 0.16 * line - 0.12 * debris,
    )
    best = scores[0].copy()
    ids = np.full(h.shape, 10, np.uint8)
    for index, value in enumerate(scores[1:], 2):
        ids[value > best] = index * 10
        np.maximum(best, value, out=best)
    return ids
