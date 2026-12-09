using System;

namespace DonJThermal.Presentation
{
    internal struct ThermalHudLayout
    {
        private const float SafeLimit = 0.99f;
        private const float DefaultX = 0.02f;
        private const float DefaultY = 0.72f;
        private const float DefaultBottom = 0.62f;
        private const float DefaultLeftMarginRatio = 0.014f;

        private readonly bool _defaultPosition;

        public float X { get; }
        public float Y { get; }
        public float ScaleFactor { get; }

        private ThermalHudLayout(float x, float y, float scaleFactor, bool defaultPosition)
        {
            X = x;
            Y = y;
            ScaleFactor = scaleFactor;
            _defaultPosition = defaultPosition;
        }

        public float GetPixelX(float safeLeft, float safeWidth, float safeHeight)
        {
            // Je garde une marge qui suit la hauteur, même quand la zone sûre est centrée loin du bord.
            return _defaultPosition ? safeHeight * DefaultLeftMarginRatio : safeLeft + X * safeWidth;
        }

        public static ThermalHudLayout Fit(float requestedX, float requestedY, float width, float height)
        {
            // Je réserve le bas du HUD natif quand le panneau utilise la position par défaut.
            bool defaultPosition = requestedX == DefaultX && requestedY == DefaultY;
            float bottom = defaultPosition ? DefaultBottom : SafeLimit;
            float fit = Math.Min(SafeLimit / Math.Max(SafeLimit, width), bottom / Math.Max(bottom, height));
            float x = Math.Max(0f, Math.Min(requestedX, SafeLimit - width * fit));
            float y = Math.Max(0f, Math.Min(requestedY, bottom - height * fit));
            return new ThermalHudLayout(x, y, fit, defaultPosition);
        }
    }
}
