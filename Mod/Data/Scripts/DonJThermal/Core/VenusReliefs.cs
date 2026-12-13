using System;

namespace DonJThermal.Core
{
    public static class VenusReliefs
    {
        public const string SubtypeId = "DonJVenusReliefs";

        internal struct Site
        {
            public readonly string Name, Description;
            public readonly double X, Y, Z;

            public Site(string name, string description, double latitude, double longitude)
            {
                Name = name;
                Description = description;
                // Je garde le même repère planétocentrique que les cartes Magellan, est positif.
                double lat = latitude * Math.PI / 180.0;
                double lon = longitude * Math.PI / 180.0;
                X = Math.Cos(lat) * Math.Sin(lon);
                Y = Math.Sin(lat);
                Z = Math.Cos(lat) * Math.Cos(lon);
            }
        }

        // J'utilise le même sommet pour le GPS, la chaleur au sol et les panaches.
        private static readonly Site Maat = new Site("Maat Mons", "Volcan bouclier et zone de convection", 0.9, 194.6);

        // Je vise les reliefs visibles sur les cartes et les positions estimées des atterrisseurs.
        internal static readonly Site[] Sites =
        {
            new Site("Maxwell Montes", "Chaînes de montagnes d’Ishtar Terra", 65.2, 3.3),
            new Site("Devana Chasma", "Fossé tectonique de Beta Regio", 20.15, 281.58),
            Maat,
            new Site("Ovda Regio", "Plateaux fracturés d’Aphrodite Terra", -2.8, 85.6),
            new Site("Alpha Regio", "Réseaux de crêtes entrecroisées", -25.5, 0.3),
            new Site("Diana Chasma", "Vallée tectonique", -14.8, 154.8),
            new Site("Lakshmi Planum", "Plaine volcanique d’altitude", 68.6, 339.3),
            new Site("Cléopâtre", "Cratère d’impact du massif de Maxwell", 65.815, 7.077),
            new Site("Venera 13", "Zone d’atterrissage estimée, dalles et régolithe", -7.5, 303.0),
            new Site("Venera 14", "Zone d’atterrissage estimée, plaine basaltique", -13.25, 310.0),
            // J'ai retenu des vues dégagées à hauteur d'homme sur les cartes de Brume.
            // Le cap est un angle compté vers l'est depuis le nord géographique.
            new Site("Panorama · Maxwell", "Cap 170° · Crêtes successives au sud", 64.729412, 359.934265),
            new Site("Gorge · Devana", "Cap 140° · Versants du rift au sud-est", 19.73, 281.068706),
            new Site("Dalles · Venera 14", "Cap 230° · Plaine de basalte au sud-ouest", -12.95, 309.93836)
        };

        internal static double HeatFraction(string subtype, double x, double y, double z)
        {
            if (subtype != SubtypeId)
                return VenusRelief.HeatFraction(x, y, z);
            double dx = x - Maat.X, dy = y - Maat.Y, dz = z - Maat.Z;
            return VenusRelief.HeatFromDistanceSquared(dx * dx + dy * dy + dz * dz);
        }

        public static double GroundElevation(string subtype, double elevation, double x, double y, double z)
        {
            // Seule l'ancienne variante a besoin d'inverser une exagération des hauteurs.
            return subtype == VenusRelief.SubtypeId
                ? VenusRelief.SurfaceElevation(elevation, x, y, z)
                : elevation;
        }
    }
}
