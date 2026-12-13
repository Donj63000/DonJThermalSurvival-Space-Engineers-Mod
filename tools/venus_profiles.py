"""Je compare huit coupes de terrain sur deux éditions de Venus de 120 km."""

import argparse
import json
import math
import os
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
from PIL import Image
from scipy import ndimage

if __package__:
    from . import build_venus_assets as base
else:
    import build_venus_assets as base


ROOT = Path(__file__).resolve().parents[1]
FOLDER = Path("Data/PlanetDataFiles/DonJVenusReliefs")
RADIUS = 60000.0
DISTANCES = np.arange(-800, 801, 5)
# Je centre le cratère sur les coordonnées du catalogue Schaber. Pour les autres
# coupes, je reprends les repères locaux proposés par /djvenus.
SITES = (
    ("Maxwell Montes", "Chaîne de montagnes", 65.2, 3.3),
    ("Diana Chasma", "Fossé tectonique", -14.8, 154.8),
    ("Maat Mons", "Volcan bouclier", 0.9, 194.6),
    ("Cléopâtre", "Cratère à double anneau", 65.815, 7.077),
    ("Ovda Regio", "Plateau fracturé", -2.8, 85.6),
    ("Alpha Regio", "Crêtes entrecroisées", -25.5, 0.3),
    ("Lakshmi Planum", "Plaine volcanique d’altitude", 68.6, 339.3),
    ("Venera 14", "Plaine basaltique", -13.25, 310.0),
)


def load_heights(folder, *, revised):
    manifest = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    # Je peux comparer Brume aux deux éditions précédentes, Magellan et Venera.
    previous_magellan = manifest.get("relief", {}).get("max_local_gain") in (2.5, 5.0)
    if (revised and not manifest.get("geology")) or (not revised and manifest.get("geology") and not previous_magellan):
        raise ValueError(f"Édition de Venus incorrecte pour {'la nouvelle' if revised else 'l’ancienne'} carte.")
    if (manifest["planet_subtype"] != FOLDER.name or manifest["heightmap_resolution"] != 2048
            or manifest["heightmap_bits"] != 16 or manifest["vertical_exaggeration"] != 1
            or manifest["reference_radius_m"] != base.REFERENCE_RADIUS_METERS
            or manifest["height_range_m"] != [base.MIN_ELEVATION_METERS, base.MAX_ELEVATION_METERS]):
        raise ValueError("Échelle ou format de terrain incompatible.")
    heights = {}
    for face in base.FACE_NAMES:
        path = folder / (face + ".png")
        if base.sha256_file(path) != manifest["files"][path.name]:
            raise ValueError("Carte incohérente avec son manifeste : " + path.name)
        with Image.open(path) as image:
            if image.mode != "I;16" or image.size != (2048, 2048):
                raise ValueError("Format de carte incompatible : " + path.name)
            heights[face] = np.asarray(image)
    return heights


def transect(lat_deg, lon_deg, distances=DISTANCES):
    """Je suis un grand cercle tangent à l'est au centre de la coupe."""
    lat, lon = np.deg2rad([lat_deg, lon_deg])
    center = np.array([np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)])
    east = np.array([np.cos(lon), 0.0, -np.sin(lon)])
    angle = np.asarray(distances)[:, None] / RADIUS
    return center * np.cos(angle) + east * np.sin(angle)


def altitudes(heights, directions):
    # J'inverse la projection de face_vectors à partir des axes de chaque face.
    # Les points qui traversent une arête basculent sur la face voisine.
    normalized = directions / np.max(np.abs(directions), axis=1, keepdims=True)
    values = np.empty(len(directions), dtype=np.float64)
    for face in base.FACE_NAMES:
        axes = np.stack(base.face_vectors(face, 3), axis=2)
        mask = normalized @ axes[1, 1] == 1
        if not mask.any():
            continue
        right = (axes[1, 2] - axes[1, 0]) / math.sqrt(2)
        down = (axes[2, 1] - axes[0, 1]) / math.sqrt(2)
        pixels = heights[face]
        coords = (np.stack((down, right)) @ normalized[mask].T + 1) * (len(pixels) - 1) / 2
        values[mask] = ndimage.map_coordinates(pixels, coords, order=1, mode="nearest", output=np.float64)
    metres = base.MIN_ELEVATION_METERS + values * ((base.MAX_ELEVATION_METERS - base.MIN_ELEVATION_METERS) / 65535)
    return metres * (RADIUS / base.REFERENCE_RADIUS_METERS)


def number(x):
    return f"{x:.1f}".replace(".", ",").replace("-", "−")


def compare(before, after):
    new = load_heights(after, revised=True)
    old = load_heights(before, revised=False)
    if all(np.array_equal(new[face], old[face]) for face in base.FACE_NAMES):
        raise ValueError("Les deux éditions ont les mêmes cartes de hauteur.")
    profiles = []
    for name, kind, lat, lon in SITES:
        points = transect(lat, lon)
        previous, current = altitudes(old, points), altitudes(new, points)
        profiles.append((name, kind, previous, current))
    return profiles


def diagram(profiles):
    # Même amplitude verticale sur chaque graphique. Le zéro d'altitude est le
    # rayon de référence, tandis que le zéro horizontal désigne le site.
    span = max(np.ptp([old, new]) for _, _, old, new in profiles)
    step = math.ceil((span + 6) / 20) * 5
    width, height = 1480, 305 + 334 * math.ceil(len(profiles) / 2)
    ink, muted, accent, blue = "#fbf6ed", "#b2c1ca", "#ffae6c", "#8ed9eb"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="titre description">',
        '<title id="titre">Vénus · Comparaison des profils du relief</title>',
        '<desc id="description">Altitude des cartes avant et après refonte, en mètres pour une planète '
        'de 120 km de diamètre. Chaque coupe mesure 1 600 mètres et va de l’ouest à l’est.</desc>',
        f'<rect width="{width}" height="{height}" fill="#101b25"/>',
        '<g font-family="Segoe UI, Arial, sans-serif">',
    ]

    def label(x, y, text, size, color=ink, weight=400, anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
                     f'font-weight="{weight}" fill="{color}">{escape(text)}</text>')

    def line(x, y, end_x, end_y, color, thickness=1, dash="none"):
        parts.append(f'<path d="M{x} {y}L{end_x} {end_y}" stroke="{color}" stroke-width="{thickness}" '
                     f'stroke-dasharray="{dash}"/>')

    label(44, 44, "SPACE ENGINEERS    /    VENUS    /    Ø 120 KM", 18, accent, 700)
    label(42, 105, "Vénus, le relief en coupe", 50, ink, 700)
    label(44, 148, "Chaque tracé parcourt 1 600 m d’ouest en est. Le centre de la coupe marque le site étudié.", 22, muted)
    for y, color, dash, name in [(64, accent, "none", "Nouvelle surface"), (104, blue, "8 5", "Surface précédente")]:
        line(1110, y, 1172, y, color, 4, dash)
        label(1188, y + 7, name, 22, color, 600)

    for i, (name, kind, old, new) in enumerate(profiles):
        x, y = 42 + (i % 2) * 710, 181 + (i // 2) * 334
        parts.append(f'<g transform="translate({x} {y})"><rect width="686" height="312" rx="14" fill="#192a38"/>')
        label(26, 40, name, 28, ink, 700)
        label(26, 69, kind, 18, muted)
        label(657, 37, "Écart entre le point bas et le point haut", 16, muted, anchor="end")
        label(657, 69, f"{number(np.ptp(old))}  →  {number(np.ptp(new))} m", 23, accent, 600, "end")
        # J'aligne les graduations sur des multiples de cinq mètres.
        bottom = 5 * round((np.min([old, new]) + np.max([old, new])) / 10) - 2 * step
        for j in range(5):
            pos = 254 - j * 40
            val = bottom + step * j
            label(57, pos + 6, str(val).replace("-", "−"), 16, muted, anchor="end")
            line(70, pos, 646, pos, "#556b77" if val == 0 else "#334955")
            col = 70 + 144 * j
            line(col, 94, col, 254, "#81909a" if j == 2 else "#334955", 1, "4 4" if j == 2 else "none")
            label(col, 283, ("−800", "−400", "0", "+400", "+800")[j], 17, muted, anchor="middle")
        for values, color, dash, thickness in ((new, accent, "none", 3.5), (old, blue, "7 5", 2.5)):
            px = 70 + (DISTANCES + 800) * (576 / 1600)
            py = 254 - (values - bottom) * (40 / step)
            coords = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(px, py))
            parts.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="{thickness}" '
                         f'stroke-dasharray="{dash}" stroke-linejoin="round"/>')
        parts.append('</g>')

    factor = number((40 / step) / (576 / 1600))
    label(44, height - 79, "Distance horizontale depuis le site et altitude par rapport au rayon moyen, en mètres.", 20, ink, 600)
    label(44, height - 45, f"Cartes de hauteur 16 bits, interpolées tous les 5 m. L’échelle verticale est amplifiée × {factor} sur les huit graphiques.", 18, muted)
    label(44, height - 18, "Données Magellan et Venus GIS interprétées pour le mod. Les détails ajoutés par le moteur sont exclus.", 18, muted)
    return "\n".join(parts + ["</g>", "</svg>", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, help="Dossier contenant les six anciennes cartes et leur manifeste.")
    parser.add_argument("--after", type=Path, default=ROOT / "Mod" / FOLDER)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/images/venus-magellan-profils.svg")
    args = parser.parse_args()
    before = args.before
    if before is None:
        if "APPDATA" not in os.environ:
            parser.error("Indiquez le dossier des anciennes cartes avec --before.")
        before = Path(os.environ["APPDATA"]) / "SpaceEngineers/Mods/DonJThermalSurvival" / FOLDER
    profiles = compare(before, args.after)
    args.output.write_text(diagram(profiles), encoding="utf-8", newline="\n")
    for name, _, old, new in profiles:
        print(f"{name} | amplitude avant {number(np.ptp(old))} m | après {number(np.ptp(new))} m")


if __name__ == "__main__":
    main()
