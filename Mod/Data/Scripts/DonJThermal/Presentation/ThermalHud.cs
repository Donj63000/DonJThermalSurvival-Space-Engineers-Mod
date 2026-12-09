using System;
using System.Collections.Generic;
using Sandbox.ModAPI;
using VRage.Game.ModAPI;
using VRage.Utils;
using VRageMath;

namespace DonJThermal.Presentation
{
    internal sealed class ThermalHud
    {
        private const string Font = "White";
        private const double RefreshHudStateSeconds = 0.15;
        private const MyScreenSpaceLayer Layer = MyScreenSpaceLayer.AboveHud;
        private const MyGuiDrawAlignEnum Alignment = MyGuiDrawAlignEnum.HORISONTAL_LEFT_AND_VERTICAL_TOP;
        private static readonly MyStringId SolidMaterial = MyStringId.GetOrCompute("SquareSimple");
        private static readonly Color PanelColor = new Color(10, 18, 25, 158);
        private static readonly Color AlertPanelColor = new Color(11, 23, 33, 218);
        private static readonly Color TextColor = new Color(238, 246, 251);
        private static readonly Color SecondaryColor = new Color(188, 208, 221);
        private static readonly Color NormalColor = new Color(131, 220, 255);
        private static readonly Color WarningColor = new Color(255, 213, 135);
        private static readonly Color DangerColor = new Color(255, 133, 129);
        private static readonly Color NormalBandColor = new Color(54, 111, 130);
        private static readonly Color WarningBandColor = new Color(126, 91, 56);
        private static readonly Color DangerBandColor = new Color(113, 62, 66);
        private static readonly Color DividerColor = new Color(61, 90, 106, 175);

        private struct TextRun
        {
            public string Text;
            public Vector2 Position;
            public float Scale;
            public Color Color;
        }

        private readonly List<TextRun> _text = new List<TextRun>(12);
        private long _snapshotCharacterId;
        private double _snapshotAge;
        private double _hudStateAge = RefreshHudStateSeconds;
        private bool _hudEnabled;
        private bool? _hasSolidMaterial;
        private ThermalHudView _snapshot;
        private Vector2 _position = new Vector2(0.02f, 0.72f);
        private float _scale = 0.8f;
        private ThermalHudView _measuredView;
        private Vector2 _measuredGuiSize;
        private float _measuredScale;
        private float _measuredLineHeight;
        private Vector2 _panelSize;
        private Vector2 _lineUnit;
        private Vector2 _gaugePosition;
        private Vector2 _gaugeSize;
        private float _dividerY;

        public void SetSnapshot(long characterId, ThermalHudData data)
        {
            _snapshotCharacterId = characterId;
            _snapshotAge = 0.0;
            _snapshot = ThermalHudFormatter.Format(data);
        }

        public void Update(long localCharacterId, double hudX, double hudY, double hudScale,
            double elapsedSeconds)
        {
            if (_snapshotCharacterId != localCharacterId)
            {
                _snapshotCharacterId = 0;
                _snapshot = null;
            }

            _snapshotAge += elapsedSeconds;
            _position = new Vector2((float)hudX, (float)hudY);
            _scale = (float)hudScale;

            _hudStateAge += elapsedSeconds;
            if (_hudStateAge < RefreshHudStateSeconds)
                return;

            _hudStateAge = 0.0;
            var session = MyAPIGateway.Session;
            var config = session == null ? null : session.Config;
            _hudEnabled = config != null && config.HudState != 0;
        }

        public void Draw(long localCharacterId)
        {
            if (!_hudEnabled || !CanDraw(localCharacterId))
                return;

            RectangleF safeArea = MyScreenSpace.GetSafeGuiArea();
            Vector2 guiSize = safeArea.Size;
            if (guiSize.X <= 0 || guiSize.Y <= 0)
                return;

            if (!_hasSolidMaterial.HasValue)
                _hasSolidMaterial = MyScreenSpaceSprite.IsMaterialAvailable(SolidMaterial);

            ThermalHudView view = ThermalHudFormatter.GetVisibleView(_snapshot, _snapshotAge,
                _snapshotCharacterId, localCharacterId);
            Color accent = GetAccent(view.Severity);
            float lineHeight = MyScreenSpaceText.GetLineHeight(Font, _scale);
            if (view != _measuredView || _scale != _measuredScale || guiSize != _measuredGuiSize
                || lineHeight != _measuredLineHeight)
            {
                MeasurePanel(view, accent, guiSize, lineHeight, _hasSolidMaterial.Value);
                _measuredView = view;
                _measuredGuiSize = guiSize;
                _measuredScale = _scale;
                _measuredLineHeight = lineHeight;
            }

            ThermalHudLayout layout = ThermalHudLayout.Fit(_position.X, _position.Y, _panelSize.X, _panelSize.Y);
            float fit = layout.ScaleFactor;
            // J'ancre la position par défaut au bord de la fenêtre, à gauche de la zone sûre centrée.
            Vector2 origin = new Vector2(layout.GetPixelX(safeArea.X, safeArea.Width, safeArea.Height),
                safeArea.Y + layout.Y * safeArea.Height);
            Vector2 pixelsPerUnit = guiSize * fit;

            // Je dessine le fond avant le texte pour que chaque libellé reste lisible sur une scène claire.
            if (_hasSolidMaterial.Value)
            {
                bool alert = view.Severity == ThermalHudSeverity.Warning || view.Severity == ThermalHudSeverity.Danger;
                DrawRectangle(origin, _panelSize * pixelsPerUnit, alert ? AlertPanelColor : PanelColor);
                if (alert)
                    DrawRectangle(origin, new Vector2(_lineUnit.X * 0.14f, _panelSize.Y) * pixelsPerUnit, accent);
                if (view.HasMeasurements)
                {
                    Vector2 gaugeOrigin = origin + _gaugePosition * pixelsPerUnit;
                    DrawGauge(gaugeOrigin, _gaugeSize * pixelsPerUnit,
                        _lineUnit.X * 0.14f * pixelsPerUnit.X, view.GaugePosition, accent);
                    float insetX = _lineUnit.X * 0.5f;
                    Vector2 dividerOrigin = origin + new Vector2(insetX, _dividerY) * pixelsPerUnit;
                    Vector2 dividerSize = new Vector2(_panelSize.X - 2 * insetX, _lineUnit.Y * 0.045f);
                    DrawRectangle(dividerOrigin, dividerSize * pixelsPerUnit, DividerColor);
                }
            }

            foreach (TextRun run in _text)
            {
                Vector2 position = origin + run.Position * pixelsPerUnit;
                float maxWidth = (_panelSize.X - run.Position.X) * pixelsPerUnit.X;
                MyScreenSpaceText.DrawPixels(Font, run.Text, position, run.Scale * fit, run.Color, Alignment,
                    maxWidth, Layer);
            }
        }

        private void MeasurePanel(ThermalHudView view, Color accent, Vector2 guiSize, float lineHeight,
            bool drawGauge)
        {
            _text.Clear();
            _lineUnit = new Vector2(lineHeight * guiSize.Y / guiSize.X, lineHeight);
            float insetX = _lineUnit.X * 0.5f;
            float insetY = _lineUnit.Y * 0.35f;
            float gap = _lineUnit.X * 0.5f;

            if (!view.HasMeasurements)
            {
                AddText(view.Status, insetX, insetY, _scale, accent);
                _panelSize = new Vector2(Width(view.Status, _scale) + 2 * insetX, lineHeight + 2 * insetY);
                return;
            }

            float bodyScale = _scale * 0.91f;
            float bodyHeight = MyScreenSpaceText.GetLineHeight(Font, bodyScale);
            float coreScale = _scale * 1.35f;
            float headerHeight = MyScreenSpaceText.GetLineHeight(Font, coreScale);
            float coreX = insetX + Width("Corps", bodyScale) + gap * 0.6f;
            float coreRight = coreX + Width(view.Core, coreScale);
            float trendWidth = Width(view.Trend, bodyScale);

            float lightWidth = Width(view.Environment, bodyScale);
            float contentWidth = Math.Max(Width("Équilibre passif : −270 °C", bodyScale),
                coreRight - insetX + gap + trendWidth);
            contentWidth = Math.Max(contentWidth, Width(view.Medium, bodyScale) + gap + lightWidth);
            contentWidth = Math.Max(contentWidth, Width(view.Suit, bodyScale));
            contentWidth = Math.Max(contentWidth, Width(view.Surface, bodyScale));
            contentWidth = Math.Max(contentWidth, Width(view.Exposure, bodyScale));
            contentWidth = Math.Max(contentWidth, Width(view.ProfileNote, bodyScale));
            contentWidth = Math.Max(contentWidth, Width(view.ShelterNote, bodyScale));
            contentWidth = Math.Max(contentWidth, Width(view.Regulation, bodyScale));
            contentWidth = Math.Max(contentWidth, Width(view.Warning, bodyScale));

            float headerTextY = insetY + (headerHeight - bodyHeight) * 0.5f;
            AddText("Corps", insetX, headerTextY, bodyScale, SecondaryColor);
            AddText(view.Core, coreX, insetY, coreScale, accent);
            AddText(view.Trend, insetX + contentWidth - trendWidth, headerTextY, bodyScale, SecondaryColor);

            float y = insetY + headerHeight;
            if (drawGauge)
            {
                float tickScale = _scale * 0.75f;
                float tickHeight = MyScreenSpaceText.GetLineHeight(Font, tickScale);
                float leftTickWidth = Width("34°", tickScale);
                float rightTickX = insetX + contentWidth - Width("40°", tickScale);
                float trackX = insetX + leftTickWidth + gap;
                _gaugeSize = new Vector2(rightTickX - gap - trackX, lineHeight * 0.16f);
                _gaugePosition = new Vector2(trackX, y + (tickHeight - _gaugeSize.Y) * 0.5f);
                AddText("34°", insetX, y, tickScale, SecondaryColor);
                AddText("40°", rightTickX, y, tickScale, SecondaryColor);
                y += tickHeight;
            }
            y += lineHeight * 0.13f;

            AddText(view.Medium, insetX, y, bodyScale, TextColor);
            AddText(view.Environment, insetX + contentWidth - lightWidth, y, bodyScale, SecondaryColor);
            y += bodyHeight;
            AddRow(view.Suit, insetX, ref y, bodyScale, bodyHeight, TextColor);
            AddRow(view.Surface, insetX, ref y, bodyScale, bodyHeight, TextColor);
            AddRow(view.Exposure, insetX, ref y, bodyScale, bodyHeight, TextColor);
            AddRow(view.ProfileNote, insetX, ref y, bodyScale, bodyHeight, SecondaryColor);
            AddRow(view.ShelterNote, insetX, ref y, bodyScale, bodyHeight, SecondaryColor);

            _dividerY = y + lineHeight * 0.06f;
            y += lineHeight * 0.2f;
            AddRow(view.Regulation, insetX, ref y, bodyScale, bodyHeight, SecondaryColor);
            AddRow(view.Warning, insetX, ref y, bodyScale, bodyHeight, accent);
            _panelSize = new Vector2(contentWidth + 2 * insetX, y + insetY);
        }

        private void AddRow(string text, float x, ref float y, float scale, float height, Color color)
        {
            if (string.IsNullOrEmpty(text))
                return;

            AddText(text, x, y, scale, color);
            y += height;
        }

        private void AddText(string text, float x, float y, float scale, Color color)
        {
            if (!string.IsNullOrEmpty(text))
                _text.Add(new TextRun { Text = text, Position = new Vector2(x, y), Scale = scale, Color = color });
        }

        private static float Width(string text, float scale)
        {
            return string.IsNullOrEmpty(text) ? 0.0f : MyScreenSpaceText.Measure(Font, text, scale).X;
        }

        private static void DrawGauge(Vector2 origin, Vector2 size, float markerWidth, float position, Color accent)
        {
            // Les segments suivent les seuils de 35, 36, 38 et 39 °C sur la plage de 34 à 40 °C.
            DrawGaugeSegment(origin, size, 0.0f, 1.0f / 6, DangerBandColor);
            DrawGaugeSegment(origin, size, 1.0f / 6, 2.0f / 6, WarningBandColor);
            DrawGaugeSegment(origin, size, 2.0f / 6, 4.0f / 6, NormalBandColor);
            DrawGaugeSegment(origin, size, 4.0f / 6, 5.0f / 6, WarningBandColor);
            DrawGaugeSegment(origin, size, 5.0f / 6, 1.0f, DangerBandColor);

            float markerX = Math.Max(0.0f, Math.Min(size.X - markerWidth, size.X * position - markerWidth * 0.5f));
            DrawRectangle(origin + new Vector2(markerX, -0.5f * size.Y),
                new Vector2(markerWidth, 2.0f * size.Y), accent);
        }

        private static void DrawGaugeSegment(Vector2 origin, Vector2 size, float start, float end, Color color)
        {
            DrawRectangle(origin + new Vector2(size.X * start, 0), new Vector2(size.X * (end - start), size.Y),
                color);
        }

        private static void DrawRectangle(Vector2 position, Vector2 size, Color color)
        {
            int x = (int)Math.Round(position.X);
            int y = (int)Math.Round(position.Y);
            int width = (int)Math.Round(position.X + size.X) - x;
            int height = (int)Math.Round(position.Y + size.Y) - y;
            if (width > 0 && height > 0)
                MyScreenSpaceSprite.DrawPixels(SolidMaterial, new Rectangle(x, y, width, height), null,
                    color, 0.0f, Layer);
        }

        private static Color GetAccent(ThermalHudSeverity severity)
        {
            switch (severity)
            {
                case ThermalHudSeverity.Danger: return DangerColor;
                case ThermalHudSeverity.Warning: return WarningColor;
                case ThermalHudSeverity.Unavailable: return SecondaryColor;
                default: return NormalColor;
            }
        }

        private static bool CanDraw(long localCharacterId)
        {
            var utilities = MyAPIGateway.Utilities;
            var session = MyAPIGateway.Session;
            if (localCharacterId == 0 || utilities == null || utilities.IsDedicated
                || session == null || session.ControlledObject == null || session.IsCameraUserControlledSpectator)
                return false;

            var gui = MyAPIGateway.Gui;
            return gui != null && gui.GetCurrentScreen == MyTerminalPageEnum.None
                && !gui.IsCursorVisible && !gui.ChatEntryVisible
                && string.IsNullOrEmpty(gui.ActiveGamePlayScreen);
        }
    }
}
