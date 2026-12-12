using System;

namespace DonJThermal.Core
{
    public struct VenusCloudPassage
    {
        public float Density;
        public float Red;
        public float Green;
        public float Blue;
        public float Atmosphere;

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
            double clear = Ramp(mapAltitudeMeters / 36000.0);
            double density = 0.00175 + 0.00026 * haze - 0.00105 * clear;
            double lowlands = Ramp(-mapAltitudeMeters / 3000.0);
            double altitude = Ramp(mapAltitudeMeters / VenusRelief.FreeAtmosphereMeters);

            // Les couleurs de brume sont en sRGB. Du fond des vallées à la base des
            // nuages je passe du jaune de l'horizon (#D6B801) au doré clair (#E7CD5D).
            double red = 221 - 7 * lowlands + 10 * altitude;
            double green = 191 - 7 * lowlands + 14 * altitude;
            double blue = 18 - 17 * lowlands + 75 * altitude;
            double daylight = 0.14 + 0.86 * Ramp((sunDot + 0.18) / 0.43);

            // Les sphères transparentes du jeu s'effacent près de la caméra. Je garde
            // une brume continue pendant la traversée des trois couches, de plus en plus crème.
            double cloud = Ramp((mapAltitudeMeters - VenusRelief.FreeAtmosphereMeters) / 11500.0);
            double upper = Ramp((mapAltitudeMeters - 48000.0) / 22000.0);
            double eddies = Math.Sin(420 * x - 235 * y + 343 * z + 0.16 * timeSeconds);
            density += cloud * (0.021 + 0.0025 * eddies);
            red += cloud * (4 + 8 * upper);
            green += cloud * (11 + 16 * upper);
            blue += cloud * (61 + 51 * upper);

            // Au-dessus de la couche supérieure je rejoins les réglages natifs, y
            // compris leur assombrissement nocturne, avant de rendre la main au jeu.
            double release = Ramp((mapAltitudeMeters - 70000.0) / 7000.0);
            double nativeLight = 1.0 + 0.5 * Math.Min(0.0, sunDot);
            double light = daylight * (1.0 - release);
            density += release * (0.00175 - density);
            // Le moteur borne le trajet de la brume à 1 km. J'atténue le halo
            // additif de l'atmosphère sans amplifier le voile sur les roches proches.
            double atmo = 0.965 / (1.0 - Math.Exp(-1000.0 * density));
            return new VenusCloudPassage
            {
                Density = (float)density,
                Atmosphere = (float)(atmo + release * (0.90 - atmo)),
                Red = (float)((red * light + 221 * nativeLight * release) / 255.0),
                Green = (float)((green * light + 191 * nativeLight * release) / 255.0),
                Blue = (float)((blue * light + 18 * nativeLight * release) / 255.0)
            };
        }

        private static double Ramp(double fraction)
        {
            double t = Math.Max(0.0, Math.Min(1.0, fraction));
            return t * t * (3.0 - 2.0 * t);
        }
    }
}
