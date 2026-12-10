using System;

namespace DonJThermal.Core
{
    public struct VenusCloudPassage
    {
        public float Density;
        public float Red;
        public float Green;
        public float Blue;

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

        private static double Ramp(double fraction)
        {
            double t = Math.Max(0.0, Math.Min(1.0, fraction));
            return t * t * (3.0 - 2.0 * t);
        }
    }
}
