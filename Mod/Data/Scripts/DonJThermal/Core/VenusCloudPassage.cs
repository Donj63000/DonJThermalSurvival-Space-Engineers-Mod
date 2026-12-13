using System;

namespace DonJThermal.Core
{
    public struct VenusCloudPassage
    {
        // Je reprends la météo de secours de DonJVenusReliefsWeather.sbc aux limites du profil.
        private const double PlainsDensity = 0.00340;
        private const double PlainsRed = 240;
        private const double PlainsGreen = 201;
        private const double PlainsBlue = 23;

        public float Density;
        public float Red;
        public float Green;
        public float Blue;
        public float Atmosphere;
        public float Multiplier;

        public static VenusCloudPassage Sample(double mapAltitudeMeters, double phase)
        {
            if (!(mapAltitudeMeters > VenusRelief.FreeAtmosphereMeters && mapAltitudeMeters < 77000.0)
                || double.IsNaN(phase) || double.IsInfinity(phase))
                return default(VenusCloudPassage);

            double coverage = Ramp((mapAltitudeMeters - VenusRelief.FreeAtmosphereMeters) / 11500.0)
                * Ramp((77000.0 - mapAltitudeMeters) / 14000.0);
            double upper = Ramp((mapAltitudeMeters - 48000.0) / 22000.0);
            double opacity = coverage * (0.88 + 0.12 * Math.Sin(phase));
            return new VenusCloudPassage
            {
                Density = (float)(0.0015 + 0.023 * opacity),
                Red = (float)(0.78 + coverage * (0.09 + 0.09 * upper)),
                Green = (float)(0.60 + coverage * (0.15 + 0.16 * upper)),
                Blue = (float)(0.21 + coverage * (0.24 + 0.33 * upper))
            };
        }

        public static VenusCloudPassage SampleReliefs(double mapAltitudeMeters, double x, double y, double z,
            double timeSeconds, double sunDot)
        {
            double lengthSquared = x * x + y * y + z * z;
            if (!(mapAltitudeMeters >= -10000.0 && mapAltitudeMeters < 77000.0)
                || !(lengthSquared >= 0.99999 && lengthSquared <= 1.00001)
                || !(sunDot >= -1.00001 && sunDot <= 1.00001)
                || double.IsNaN(timeSeconds) || double.IsInfinity(timeSeconds))
                return default(VenusCloudPassage);

            // Je travaille sur la sphère pour ne pas couper les nappes aux bords des cartes.
            // Au sol, le voile se déplace lentement et s'éclaircit vers les hauts plateaux.
            double haze = 0.65 * Math.Sin(47 * x + 23 * y - 51 * z + 0.009 * timeSeconds)
                + 0.35 * Math.Sin(84 * z - 58 * y + 0.017 * timeSeconds);
            double lowlands = Ramp(-mapAltitudeMeters / 3000.0);
            double plateau = Ramp(mapAltitudeMeters / 12000.0);
            double altitude = Ramp((mapAltitudeMeters - 12000.0) / (VenusRelief.FreeAtmosphereMeters - 12000.0));
            double density = PlainsDensity + 0.00018 * haze + 0.00060 * lowlands
                - 0.00080 * plateau - 0.00160 * altitude;

            // J'éclaire les basaltes avec la lumière filtrée de Venera. La couleur
            // du voile devient progressivement plus pâle au-dessus des plateaux.
            double red = PlainsRed - 9 * lowlands + 2 * plateau + 2 * altitude;
            double green = PlainsGreen - 14 * lowlands + 6 * plateau + 7 * altitude;
            double blue = PlainsBlue - 7 * lowlands + 23 * plateau + 75 * altitude;
            double daylight = 0.14 + 0.86 * Ramp((sunDot + 0.18) / 0.43);
            double twilight = (1.0 - Ramp(Math.Abs(sunDot) / 0.35)) * (1.0 - altitude);
            green -= 21 * twilight;
            blue *= 1.0 - 0.36 * twilight;

            // Les sphères transparentes du jeu s'effacent près de la caméra. Je garde
            // une brume continue pendant la traversée des trois couches, de plus en plus crème.
            double cloud = Ramp((mapAltitudeMeters - VenusRelief.FreeAtmosphereMeters) / 11500.0);
            double upper = Ramp((mapAltitudeMeters - 48000.0) / 22000.0);
            double eddies = Math.Sin(420 * x - 235 * y + 343 * z + 0.16 * timeSeconds);
            density += cloud * (0.021 + 0.0025 * eddies);
            red += cloud * (2 * upper - 3);
            green += cloud * (5 + 13 * upper);
            blue += cloud * (38 + 46 * upper);

            // Au-dessus de la couche supérieure je rejoins les réglages natifs, y
            // compris leur assombrissement nocturne, avant de rendre la main au jeu.
            double release = Ramp((mapAltitudeMeters - 70000.0) / 7000.0);
            double nativeLight = 1.0 + 0.5 * Math.Min(0.0, sunDot);
            double light = daylight * (1.0 - release);
            density += release * (PlainsDensity - density);
            // Le moteur borne le trajet de la brume à 1 km. J'atténue le halo
            // additif de l'atmosphère sans amplifier le voile sur les roches proches.
            double atmo = (0.980 - 0.015 * cloud) / (1.0 - Math.Exp(-1000.0 * density));
            return new VenusCloudPassage
            {
                Density = (float)density,
                Multiplier = 0.97f,
                Atmosphere = (float)(atmo + release * (1.014 - atmo)),
                Red = (float)((red * light + PlainsRed * nativeLight * release) / 255.0),
                Green = (float)((green * light + PlainsGreen * nativeLight * release) / 255.0),
                Blue = (float)((blue * light + PlainsBlue * nativeLight * release) / 255.0)
            };
        }

        private static double Ramp(double fraction)
        {
            double t = Math.Max(0.0, Math.Min(1.0, fraction));
            return t * t * (3.0 - 2.0 * t);
        }
    }
}
