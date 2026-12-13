"""Je prépare les points d'émission hors jeu à partir du même catalogue que le terrain."""
import argparse
import hashlib
import math
from pathlib import Path
from zipfile import ZipFile

import numpy as np

if __package__:
    from . import venus_gis as gis
else:
    import venus_gis as gis


ROOT = Path(__file__).resolve().parents[1]
TABLE = Path("Data/Scripts/DonJThermal/Core/VenusVentSites.cs")


def select_sites(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != gis.GIS_SHA256:
        raise ValueError("Empreinte invalide du catalogue Venus GIS.")
    with ZipFile(path) as archive:
        features = [gis._volcano(f, kind) for name, kind in gis.VOLCANOES.items()
                    for f in gis._features(archive, name)]
        features.extend(gis._caldera(f) for f in gis._features(archive, gis.CALDERAS))
    candidates = sorted((f for f in features if not f.uncertain),
                        key=lambda f: (-f.diameter_km, f.lat, f.lon))
    # Maat reste calé sur la caldeira du mod. Pour les autres centres, je
    # privilégie les grands édifices, puis la couverture des zones isolées.
    coords = [(0.9, 194.6)] + [(math.degrees(f.lat), math.degrees(f.lon) % 360) for f in candidates]
    lat, lon = np.radians(coords).T
    unit = np.column_stack((np.cos(lat) * np.sin(lon), np.sin(lat), np.cos(lat) * np.cos(lon)))
    distance = np.full(len(unit), np.inf)
    chosen = []
    index = 0
    size = np.array([0] + [f.diameter_km for f in candidates])
    for rank in range(360):
        chosen.append((*coords[index], 3 if rank < 15 else 2 if rank < 105 else 1))
        distance = np.minimum(distance, np.linalg.norm(unit - unit[index], axis=1) * 60000)
        if rank < 14:
            score = np.minimum(distance / 17500, 1) * size
        else:
            score = distance * (1 + np.minimum(size / 360, 0.65))
        index = int(np.argmax(score))
        if distance[index] < 2100:
            break
    return chosen


def write_table(path, output):
    rows = select_sites(path)
    body = "".join(f"            {lat:.6f}, {lon:.6f}, {tier},\n" for lat, lon, tier in rows)
    text = """// Généré par tools/venus_vents.py. Centres adaptés de Venus GIS v1.1, H. Hargitai.
// DOI 10.5281/zenodo.18943246, CC BY 4.0. Les niveaux d'activité sont fictifs.
namespace DonJThermal.Core
{
    internal static class VenusVentSites
    {
        // Latitude, longitude est en degrés et classe du panache central.
        internal static readonly double[] Data =
        {
""" + body + """        };
    }
}
"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8", newline="\n")
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, default=ROOT / "artifacts/venus-maps")
    parser.add_argument("--output", type=Path, default=ROOT / "Mod")
    args = parser.parse_args()
    print(write_table(args.source_dir / "Geojson.zip", args.output / TABLE), "régions volcaniques")
