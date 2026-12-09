using System;

namespace DonJThermal.Integration
{
    internal static class EnvironmentGeometry
    {
        public static bool IntersectSolarRay(
            double distanceSquared, double forwardProjection, double radius,
            out double entry, out double exit)
        {
            entry = 0.0;
            exit = 0.0;
            if (radius <= 0.0)
                return false;

            double perpendicularSquared = Math.Max(0.0,
                distanceSquared - forwardProjection * forwardProjection);
            double halfChordSquared = radius * radius - perpendicularSquared;
            if (halfChordSquared <= 0.0)
                return false;

            double halfChord = Math.Sqrt(halfChordSquared);
            entry = forwardProjection - halfChord;
            exit = forwardProjection + halfChord;
            return exit > 0.0;
        }

        public static double SurfaceView(double radius, double distance)
        {
            if (distance <= radius)
                return 0.5;

            double ratio = radius / distance;
            double ratioSquared = ratio * ratio;
            return 0.5 * ratioSquared / (1.0 + Math.Sqrt(1.0 - ratioSquared));
        }

        public static bool IsDiskFullyOccluded(
            double nearRadius, double nearDistance,
            double farRadius, double farDistance, double directionCosine)
        {
            if (nearDistance >= farDistance || nearDistance - nearRadius >= farDistance - farRadius)
                return false;

            double nearAngle = Math.Asin(Math.Min(1.0, nearRadius / nearDistance));
            double farAngle = Math.Asin(Math.Min(1.0, farRadius / farDistance));
            return nearAngle >= farAngle && directionCosine >= Math.Cos(nearAngle - farAngle);
        }

        public static double Influence(double altitude, double falloff)
        {
            double t = Math.Max(0.0, Math.Min(1.0, altitude / falloff));
            return 1.0 - t * t * (3.0 - 2.0 * t);
        }
    }
}
