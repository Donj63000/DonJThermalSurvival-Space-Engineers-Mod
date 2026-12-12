using System;
using System.Collections.Generic;
using DonJThermal.Core;
using DonJThermal.Integration;
using Sandbox.Game;
using Sandbox.Game.Entities;
using Sandbox.ModAPI;
using VRage.Game;
using VRage.Game.Components;
using VRage.Game.ModAPI;
using VRage.ModAPI;
using VRage.Utils;
using VRageMath;

namespace DonJThermal.Presentation
{
    [MySessionComponentDescriptor(MyUpdateOrder.AfterSimulation)]
    public sealed class VenusVisualEnvironment : MySessionComponentBase
    {
        private struct Vent
        {
            public Vector3D Position;
            public Vector3D Up;
            public double Intensity;
            public double Plume;
            public double Phase;
        }

        private const int HalfGrid = 2;
        private const int GridWidth = 2 * HalfGrid + 1;
        private const double Spacing = 16.0;
        private const double MaxDistance = VenusConvection.Range;
        private static readonly Vector3D Summit = new Vector3D(VenusRelief.VentX, VenusRelief.VentY, VenusRelief.VentZ);
        private static readonly Vector3D East = Vector3D.Normalize(Vector3D.Cross(Vector3D.UnitY, Summit));
        private static readonly Vector3D North = Vector3D.Cross(Summit, East);

        private readonly List<MyPlanet> _planets = new List<MyPlanet>();
        private readonly Vent[] _vents = new Vent[GridWidth * GridWidth];
        private readonly VenusRefraction _refraction = new VenusRefraction();
        private bool _refract;
        private bool _enhanced;
        private Vector3D _anchor;
        private Vector3D _east;
        private Vector3D _north;
        private double _groundFade;
        private double _sunDot;
        private Vector3 _haze;
        private IMyEntities _entities;
        private IMyUtilities _utilities;
        private IMyWeatherEffects _weather;
        private bool _contested;
        private float _density;
        private float? _atmosphere;
        private Vector3 _color;
        private MyStringId _material;
        private MyStringId _ripples;
        private MyStringId _plume;
        private MyPlanet _ventPlanet;
        private int _cellX;
        private int _cellY;
        private int _count;
        private int _refresh;

        public override void BeforeStart()
        {
            if (MyAPIGateway.Utilities == null || MyAPIGateway.Utilities.IsDedicated || MyAPIGateway.Entities == null)
                return;

            try
            {
                _material = MyStringId.GetOrCompute("DonJVenusThermalVeil");
                _ripples = MyStringId.GetOrCompute("DonJVenusRipples");
                _plume = MyStringId.GetOrCompute("DonJVenusMineralPlume");
                _utilities = MyAPIGateway.Utilities;
                _utilities.MessageEnteredSender += OnMessage;
                _entities = MyAPIGateway.Entities;
                _entities.OnEntityAdd += AddPlanet;
                _entities.OnEntityRemove += RemovePlanet;
                var planets = new HashSet<IMyEntity>();
                _entities.GetEntities(planets, entity => entity is MyPlanet);
                foreach (IMyEntity planet in planets)
                    AddPlanet(planet);
            }
            catch (Exception exception)
            {
                Disable(exception);
            }
        }

        private void OnMessage(ulong sender, string text, ref bool sendToOthers)
        {
            bool refraction = string.Equals(text, "/djvenus refraction", StringComparison.OrdinalIgnoreCase);
            if (!refraction && !string.Equals(text, "/djvenus", StringComparison.OrdinalIgnoreCase))
                return;
            var session = MyAPIGateway.Session;
            if (session == null || session.Player == null || (sender != 0 && sender != session.Player.SteamUserId))
                return;

            sendToOthers = false;
            try
            {
                var camera = session.Camera;
                MyPlanet planet = camera == null ? null : FindVenus(camera.Position, true);
                if (refraction)
                {
                    if (!_refract && (planet == null || planet.Generator.Id.SubtypeName != VenusReliefs.SubtypeId))
                    {
                        _utilities.ShowMessage("DonJ", "Approchez-vous de Venus pour tester la réfraction.");
                        return;
                    }
                    _refract = !_refract;
                    if (!_refract)
                        _refraction.Clear();
                    _utilities.ShowMessage("DonJ", _refract
                        ? "Réfraction expérimentale locale activée. /djvenus refraction pour la désactiver."
                        : "Réfraction expérimentale désactivée.");
                    return;
                }
                if (planet == null || session.GPS == null)
                {
                    _utilities.ShowMessage("DonJ", "Approchez-vous de Venus ou de Vénus — Relief.");
                    return;
                }
                var entries = session.GPS.GetGpsList(session.Player.IdentityId);
                if (planet.Generator.Id.SubtypeName == VenusReliefs.SubtypeId)
                {
                    foreach (var site in VenusReliefs.Sites)
                        MarkSite(session.GPS, entries, planet, new Vector3D(site.X, site.Y, site.Z), site.Name, site.Description);
                }
                else
                {
                    MarkSite(session.GPS, entries, planet, VenusRelief.Maat, "Maat Mons", "Caldeira et zone de convection");
                    MarkSite(session.GPS, entries, planet, VenusRelief.Devana, "Devana Chasma", "Fossé tectonique");
                    MarkSite(session.GPS, entries, planet, VenusRelief.Maxwell, "Maxwell Montes", "Crêtes du massif");
                    MarkSite(session.GPS, entries, planet, VenusRelief.Ovda, "Ovda Regio", "Plateaux fracturés");
                }
                _utilities.ShowMessage("DonJ", "Repères temporaires de Vénus disponibles dans le GPS local.");
            }
            catch (Exception exception)
            {
                ThermalSession.Log("Repérage de Vénus indisponible. " + exception);
            }
        }

        private static void MarkSite(IMyGpsCollection gps, List<IMyGps> entries, MyPlanet planet,
            VenusRelief.Region region, string name, string description)
        {
            MarkSite(gps, entries, planet, new Vector3D(region.X, region.Y, region.Z), name, description);
        }

        private static void MarkSite(IMyGpsCollection gps, List<IMyGps> entries, MyPlanet planet,
            Vector3D up, string name, string description)
        {
            Vector3D surface = planet.GetClosestSurfacePointGlobal(planet.WorldMatrix.Translation + up * planet.AverageRadius);
            IMyGps marker = gps.Create("DonJ · " + name, description, surface + up * 3.0, true, true);
            foreach (IMyGps entry in entries)
                if (entry.Hash == marker.Hash)
                    return;
            gps.AddLocalGps(marker);
        }

        private void AddPlanet(IMyEntity entity)
        {
            var planet = entity as MyPlanet;
            if (planet != null && !_planets.Contains(planet))
                _planets.Add(planet);
        }

        private void RemovePlanet(IMyEntity entity)
        {
            var planet = entity as MyPlanet;
            if (planet != null && _planets.Remove(planet))
            {
                if (planet == _ventPlanet)
                    ClearVents();
                _refresh = 0;
            }
        }

        public override void UpdateAfterSimulation()
        {
            if (_entities == null || _refresh-- > 0)
                return;
            _refresh = 5;
            try
            {
                var session = MyAPIGateway.Session;
                var camera = session == null ? null : session.Camera;
                MyPlanet planet = camera == null ? null : FindVenus(camera.Position);
                if (planet == null)
                {
                    ClearVents();
                    UpdateFog(null, default(VenusCloudPassage));
                    return;
                }

                Vector3D offset = camera.Position - planet.WorldMatrix.Translation;
                double radius = planet.AverageRadius;
                double height = VenusAtmosphere.ScaleAltitudeMeters(offset.Length() - radius, radius);
                double time = (double)session.GameplayFrameCounter / MyEngineConstants.UPDATE_STEPS_PER_SECOND;
                bool enhanced = planet.Generator.Id.SubtypeName == VenusReliefs.SubtypeId;
                if (enhanced)
                {
                    Vector3D normal = Vector3D.Normalize(offset);
                    Vector3D sun = MyVisualScriptLogicProvider.GetSunDirection();
                    double sunLength = sun.Length();
                    _sunDot = sunLength > 0.0 && !double.IsInfinity(sunLength)
                        ? Math.Max(-1.0, Math.Min(1.0, Vector3D.Dot(normal, sun) / sunLength)) : 0.0;
                    var profile = VenusCloudPassage.SampleReliefs(height, normal.X, normal.Y, normal.Z, time, _sunDot);
                    UpdateFog(session.WeatherEffects, profile);
                    _haze = new Vector3(profile.Red, profile.Green, profile.Blue);
                }
                else
                {
                    double phase = offset.X * 0.021 + offset.Y * 0.013 + offset.Z * 0.019 + time * 0.34;
                    UpdateFog(session.WeatherEffects, VenusCloudPassage.Sample(height, phase));
                }
                UpdateVents(planet, offset, radius, enhanced);
                if (_refract && _enhanced && _count > 0)
                    UpdateRefraction(camera.Position, camera.WorldMatrix.Forward);
            }
            catch (Exception exception)
            {
                Disable(exception);
            }
        }

        private MyPlanet FindVenus(Vector3D position, bool includeOrbit = false)
        {
            MyPlanet nearest = null;
            double gap = double.MaxValue;
            foreach (MyPlanet planet in _planets)
            {
                if (planet.MarkedForClose || planet.Closed || planet.Generator == null
                    || (planet.Generator.Id.SubtypeName != VenusRelief.SubtypeId
                        && planet.Generator.Id.SubtypeName != VenusReliefs.SubtypeId) || !(planet.AverageRadius > 1.0))
                    continue;
                double distanceSquared = (planet.WorldMatrix.Translation - position).LengthSquared();
                double radius = planet.AverageRadius;
                if (distanceSquared <= 0.96 * radius * radius || distanceSquared >= (includeOrbit ? 4.0 : 1.04) * radius * radius)
                    continue;
                double separation = Math.Abs(Math.Sqrt(distanceSquared) - radius);
                if (separation < gap)
                {
                    nearest = planet;
                    gap = separation;
                }
            }
            return nearest;
        }

        private void UpdateFog(IMyWeatherEffects weather, VenusCloudPassage profile)
        {
            if (weather == null || profile.Density <= 0f)
            {
                ReleaseFog();
                _contested = false;
                return;
            }
            if (_contested)
                return;
            if (_weather != null && _weather != weather)
                ReleaseFog();
            bool useSky = profile.Atmosphere > 0;
            if (_weather != null && (_weather.FogDensityOverride != _density || _weather.FogColorOverride != _color
                || (_atmosphere.HasValue && (_weather.FogAtmoOverride != _atmosphere || _weather.FogSkyboxOverride != 1f))))
            {
                _contested = true;
                ReleaseFog();
                return;
            }
            if (_weather == null && (weather.FogDensityOverride.HasValue || weather.FogColorOverride.HasValue))
                return;
            if (useSky && !_atmosphere.HasValue && (weather.FogAtmoOverride.HasValue || weather.FogSkyboxOverride.HasValue))
            {
                ReleaseFog();
                return;
            }

            _weather = weather;
            if (useSky)
            {
                _atmosphere = profile.Atmosphere;
                weather.FogAtmoOverride = _atmosphere;
                weather.FogSkyboxOverride = 1f;
            }
            else
                ReleaseSky();
            var color = new Vector3(profile.Red, profile.Green, profile.Blue);
            _weather.FogDensityOverride = profile.Density;
            _density = profile.Density;
            _weather.FogColorOverride = color;
            _color = color;
        }

        private void ReleaseSky()
        {
            if (_weather == null || !_atmosphere.HasValue)
                return;
            if (_weather.FogAtmoOverride == _atmosphere)
                _weather.FogAtmoOverride = null;
            if (_weather.FogSkyboxOverride == 1f)
                _weather.FogSkyboxOverride = null;
            _atmosphere = null;
        }

        private void ReleaseFog()
        {
            if (_weather == null)
                return;
            ReleaseSky();
            if (_weather.FogDensityOverride == _density)
                _weather.FogDensityOverride = null;
            if (_weather.FogColorOverride == _color)
                _weather.FogColorOverride = null;
            _weather = null;
        }

        private void ClearVents()
        {
            if (_ventPlanet != null)
                _refraction.Clear();
            _ventPlanet = null;
            _enhanced = false;
            _count = 0;
        }

        private bool InsideGrid(Vector3D camera)
        {
            var player = MyAPIGateway.Session.Player;
            if (player != null && player.Character != null && player.Character.Parent is IMyCockpit)
                return true;

            var area = new BoundingSphereD(camera, 0.5);
            foreach (IMyEntity nearby in _entities.GetTopMostEntitiesInSphere(ref area))
            {
                var grid = nearby as IMyCubeGrid;
                if (grid == null || grid.MarkedForClose || grid.Closed)
                    continue;
                // Pendant une reconstruction des pièces, je masque l'effet plutôt que de traverser le vitrage.
                var gas = grid.GasSystem;
                if (gas == null || gas.IsProcessingData)
                    return true;
                var cell = gas.GetOxygenBlock(camera);
                var room = cell == null ? null : cell.Room;
                if (room != null && (room.IsDirty || room.IsAirtight))
                    return true;
            }
            return false;
        }

        private void UpdateVents(MyPlanet planet, Vector3D offset, double radius, bool enhanced)
        {
            double range = VenusRelief.VentRadius * radius + MaxDistance;
            double distance = offset.Length();
            if ((!enhanced && (offset - Summit * distance).LengthSquared() > range * range)
                || distance > planet.MaximumRadius + MaxDistance || distance < planet.MinimumRadius - MaxDistance)
            {
                ClearVents();
                return;
            }

            Vector3D center = planet.WorldMatrix.Translation;
            Vector3D normal = offset / distance;
            if (enhanced)
            {
                Vector3D camera = center + offset;
                Vector3D ground = planet.GetClosestSurfacePointGlobal(camera);
                _groundFade = VenusConvection.GroundFade(Vector3D.Dot(camera - ground, normal));
                if (_groundFade <= 0.0 || InsideGrid(camera))
                {
                    ClearVents();
                    return;
                }
            }

            // Je garde une grille tangentielle ancrée au sol entre deux déplacements de la caméra.
            // Aux pôles, l'axe Z remplace l'axe Y pour éviter un produit vectoriel nul.
            bool recenter = planet != _ventPlanet || (enhanced && (normal - _anchor).LengthSquared() > 0.000625);
            if (recenter)
            {
                if (planet != _ventPlanet)
                    ClearVents();
                _anchor = enhanced ? normal : Summit;
                _east = enhanced ? Vector3D.Normalize(Vector3D.Cross(
                    Math.Abs(normal.Y) < 0.98 ? Vector3D.UnitY : Vector3D.UnitZ, normal)) : East;
                _north = enhanced ? Vector3D.Cross(normal, _east) : North;
            }
            Vector3D projection = enhanced ? normal * (radius / Vector3D.Dot(normal, _anchor)) : offset;
            int x = (int)Math.Round(Vector3D.Dot(projection, _east) / Spacing);
            int y = (int)Math.Round(Vector3D.Dot(projection, _north) / Spacing);
            if (!recenter && x == _cellX && y == _cellY)
                return;
            _cellX = x;
            _cellY = y;
            _ventPlanet = planet;
            _enhanced = enhanced;
            _count = 0;
            string subtype = planet.Generator.Id.SubtypeName;
            double region = enhanced ? _anchor.X * 428.0 + _anchor.Y * 307.0 + _anchor.Z * 193.0 : 0.0;
            for (int i = x - HalfGrid; i <= x + HalfGrid; i++)
            {
                for (int j = y - HalfGrid; j <= y + HalfGrid; j++)
                {
                    double seed = Math.Sin(i * 35.39 + j * 3.73 + region) * 11.1;
                    Vector3D direction = Vector3D.Normalize(_anchor * radius
                        + _east * (Spacing * i + 3.0 * Math.Sin(seed))
                        + _north * (Spacing * j + 3.0 * Math.Cos(seed)));
                    double heat = VenusReliefs.HeatFraction(subtype, direction.X, direction.Y, direction.Z);
                    if (!enhanced && heat <= 0.015)
                        continue;

                    Vector3D surface = planet.GetClosestSurfacePointGlobal(center + direction * radius);
                    _vents[_count++] = new Vent
                    {
                        Position = surface,
                        Up = direction,
                        Intensity = heat,
                        Plume = enhanced ? VenusConvection.Plume(seed, heat) : 0.0,
                        Phase = seed
                    };
                }
            }
        }

        private void UpdateRefraction(Vector3D camera, Vector3D forward)
        {
            try
            {
                _refraction.Begin();
                for (int i = 0; i < _count; i++)
                {
                    Vent vent = _vents[i];
                    double strength = VenusConvection.Amplitude(vent.Phase, vent.Intensity, _sunDot);
                    _refraction.Consider(vent.Position, vent.Up, camera, forward, strength * _groundFade);
                }
                _refraction.Present(ModContext.ModPath);
            }
            catch (Exception exception)
            {
                _refract = false;
                _refraction.Clear();
                ThermalSession.Log("Réfraction expérimentale indisponible. " + exception);
                _utilities.ShowMessage("DonJ", "Réfraction indisponible, ondulations ordinaires conservées.");
            }
        }

        public override void Draw()
        {
            if (_count == 0)
                return;
            try
            {
                var session = MyAPIGateway.Session;
                var camera = session == null ? null : session.Camera;
                if (camera == null)
                    return;

                Vector3D position = camera.Position;
                Vector3D forward = camera.WorldMatrix.Forward;
                double time = (double)session.GameplayFrameCounter / MyEngineConstants.UPDATE_STEPS_PER_SECOND;
                for (int i = 0; i < _count; i++)
                {
                    Vent vent = _vents[i];
                    Vector3D ray = position - vent.Position;
                    double squared = ray.LengthSquared();
                    if (squared > MaxDistance * MaxDistance || squared < 1.0 || Vector3D.Dot(ray, forward) > 3.0)
                        continue;
                    double distance = Math.Sqrt(squared);
                    ray /= distance;
                    Vector3D left = Vector3D.Cross(ray, vent.Up);
                    double grazing = left.Length();
                    if (grazing < 0.05)
                        continue;
                    left /= grazing;
                    Vector3D up = Vector3D.Cross(left, ray);
                    if (_enhanced)
                    {
                        double visible = _groundFade * VenusConvection.Visibility(distance, Math.Min(1.0, grazing));
                        if (visible > 0)
                            DrawConvection(vent, left, up, time, visible);
                        continue;
                    }
                    double fade = Math.Min(1.0, Math.Min((MaxDistance - distance) / 13.0, (distance - 1.0) / 4.0));
                    double magnitude = vent.Intensity * grazing * grazing * fade;
                    for (int layer = 0; layer < 2; layer++)
                    {
                        double cycle = time * (0.54 + 0.09 * Math.Cos(vent.Phase)) + vent.Phase + layer * 0.5;
                        double age = cycle - Math.Floor(cycle);
                        double wave = Math.Sin(vent.Phase + age * 5.0 + layer * Math.PI);
                        float alpha = (float)(0.14 * magnitude * Math.Sin(age * Math.PI));
                        Vector3D origin = vent.Position + vent.Up * (0.28 + age * 1.6) + East * (wave * 0.38);
                        Vector4 color = new Vector4(alpha * 0.96f, alpha * 0.72f, alpha * 0.39f, alpha);
                        MyTransparentGeometry.AddBillboardOriented(_material, color, origin, (Vector3)left,
                            (Vector3)up, (float)(1.7 + age * 0.65), (float)(0.62 + wave * 0.12));
                    }
                }
            }
            catch (Exception exception)
            {
                Disable(exception);
            }
        }

        private void DrawConvection(Vent vent, Vector3D left, Vector3D up, double time, double visible)
        {
            double amplitude = VenusConvection.Amplitude(vent.Phase, vent.Intensity, _sunDot);
            double rate = 0.54 + 0.12 * Math.Sin(vent.Phase) + 0.20 * vent.Intensity;
            // Je superpose une bande claire et une ombre très fine, sans éclairer le sol de nuit.
            Vector3 tint = _haze * _haze;
            for (int layer = 0; layer < 2; layer++)
            {
                double age = VenusConvection.Age(time, rate, vent.Phase + layer * 0.5);
                double wave = Math.Sin(vent.Phase + age * 5.0 + layer * Math.PI);
                float alpha = (float)(0.18 * amplitude * visible * Math.Sin(age * Math.PI));
                Vector3D center = vent.Position + vent.Up * (0.25 + age * (0.65 + 0.45 * vent.Intensity))
                    + _east * (0.18 * wave + age * 0.35);
                Vector4 color = new Vector4(tint * (alpha * (layer == 0 ? 0.85f : 0.06f)), alpha);
                MyTransparentGeometry.AddBillboardOriented(_ripples, color, center, (Vector3)left, (Vector3)up,
                    (float)(2.4 + age * 1.15), (float)(0.47 + wave * 0.08 + 0.18 * vent.Intensity));
            }

            if (vent.Plume <= 0.0)
                return;
            // Le panache s'élargit, dérive et se dissipe. Le vent n'entraîne aucun changement de gameplay.
            double progress = VenusConvection.Age(time, 0.14 + 0.02 * Math.Cos(vent.Phase), vent.Phase);
            double drift = 2.4 * progress + 0.17 * Math.Sin(vent.Phase + progress * 7.0);
            Vector3D plume = vent.Position + vent.Up * (0.8 + 3.4 * progress) + _east * drift;
            float opacity = (float)(0.21 * visible * vent.Plume * Math.Sin(progress * Math.PI) * (1.0 - 0.55 * progress));
            MyTransparentGeometry.AddBillboardOriented(_plume, new Vector4(tint * (opacity * 0.65f), opacity),
                plume, (Vector3)left, (Vector3)up, (float)(1.15 + 2.5 * progress), (float)(1.55 + 1.8 * progress));
        }

        private void Disable(Exception exception)
        {
            ThermalSession.Log("Effets visuels de Vénus suspendus. " + exception);
            Stop();
        }

        private void Stop()
        {
            ClearVents();
            _refract = false;
            if (_utilities != null)
            {
                _utilities.MessageEnteredSender -= OnMessage;
                _utilities = null;
            }
            if (_entities != null)
            {
                _entities.OnEntityAdd -= AddPlanet;
                _entities.OnEntityRemove -= RemovePlanet;
                _entities = null;
            }
            _planets.Clear();
            try
            {
                ReleaseFog();
            }
            catch (Exception exception)
            {
                ThermalSession.Log("Impossible de rétablir la brume. " + exception);
            }
        }

        protected override void UnloadData()
        {
            Stop();
        }
    }
}
