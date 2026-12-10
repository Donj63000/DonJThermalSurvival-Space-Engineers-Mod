using System;
using System.Collections.Generic;
using DonJThermal.Core;
using DonJThermal.Integration;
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
            public double Phase;
        }

        private const int HalfGrid = 2;
        private const int GridWidth = 2 * HalfGrid + 1;
        private const double Spacing = 16.0;
        private const double MaxDistance = 34.0;
        private static readonly Vector3D Summit = new Vector3D(VenusRelief.VentX, VenusRelief.VentY, VenusRelief.VentZ);
        private static readonly Vector3D East = Vector3D.Normalize(Vector3D.Cross(Vector3D.UnitY, Summit));
        private static readonly Vector3D North = Vector3D.Cross(Summit, East);

        private readonly List<MyPlanet> _planets = new List<MyPlanet>();
        private readonly Vent[] _vents = new Vent[GridWidth * GridWidth];
        private IMyEntities _entities;
        private IMyUtilities _utilities;
        private IMyWeatherEffects _weather;
        private bool _contested;
        private float _density;
        private Vector3 _color;
        private MyStringId _material;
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
            if (!string.Equals(text, "/djvenus", StringComparison.OrdinalIgnoreCase))
                return;
            var session = MyAPIGateway.Session;
            if (session == null || session.Player == null || (sender != 0 && sender != session.Player.SteamUserId))
                return;

            sendToOthers = false;
            try
            {
                var camera = session.Camera;
                MyPlanet planet = camera == null ? null : FindVenus(camera.Position, true);
                if (planet == null || session.GPS == null)
                {
                    _utilities.ShowMessage("DonJ", "Approchez-vous de la planète Vénus — Relief.");
                    return;
                }
                var entries = session.GPS.GetGpsList(session.Player.IdentityId);
                MarkSite(session.GPS, entries, planet, VenusRelief.Maat, "Maat Mons", "Caldeira et zone de convection");
                MarkSite(session.GPS, entries, planet, VenusRelief.Devana, "Devana Chasma", "Fossé tectonique");
                MarkSite(session.GPS, entries, planet, VenusRelief.Maxwell, "Maxwell Montes", "Crêtes du massif");
                MarkSite(session.GPS, entries, planet, VenusRelief.Ovda, "Ovda Regio", "Plateaux fracturés");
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
            Vector3D up = new Vector3D(region.X, region.Y, region.Z);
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
                double phase = offset.X * 0.021 + offset.Y * 0.013 + offset.Z * 0.019 + time * 0.34;
                UpdateFog(session.WeatherEffects, VenusCloudPassage.Sample(height, phase));
                UpdateVents(planet, offset, radius);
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
                    || planet.Generator.Id.SubtypeName != VenusRelief.SubtypeId || !(planet.AverageRadius > 1.0))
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
            if (_weather != null && (_weather.FogDensityOverride != _density || _weather.FogColorOverride != _color))
            {
                _contested = true;
                ReleaseFog();
                return;
            }
            if (_weather == null && (weather.FogDensityOverride.HasValue || weather.FogColorOverride.HasValue))
                return;

            _weather = weather;
            var color = new Vector3(profile.Red, profile.Green, profile.Blue);
            _weather.FogDensityOverride = profile.Density;
            _density = profile.Density;
            _weather.FogColorOverride = color;
            _color = color;
        }

        private void ReleaseFog()
        {
            if (_weather == null)
                return;
            if (_weather.FogDensityOverride == _density)
                _weather.FogDensityOverride = null;
            if (_weather.FogColorOverride == _color)
                _weather.FogColorOverride = null;
            _weather = null;
        }

        private void ClearVents()
        {
            _ventPlanet = null;
            _count = 0;
        }

        private void UpdateVents(MyPlanet planet, Vector3D offset, double radius)
        {
            double range = VenusRelief.VentRadius * radius + MaxDistance;
            double distance = offset.Length();
            if ((offset - Summit * distance).LengthSquared() > range * range
                || distance > planet.MaximumRadius + MaxDistance || distance < planet.MinimumRadius - MaxDistance)
            {
                ClearVents();
                return;
            }

            int x = (int)Math.Round(Vector3D.Dot(offset, East) / Spacing);
            int y = (int)Math.Round(Vector3D.Dot(offset, North) / Spacing);
            if (planet == _ventPlanet && x == _cellX && y == _cellY)
                return;
            _cellX = x;
            _cellY = y;
            _ventPlanet = planet;
            _count = 0;
            Vector3D center = planet.WorldMatrix.Translation;
            for (int i = x - HalfGrid; i <= x + HalfGrid; i++)
            {
                for (int j = y - HalfGrid; j <= y + HalfGrid; j++)
                {
                    double seed = Math.Sin(i * 35.39 + j * 3.73) * 11.1;
                    Vector3D direction = Vector3D.Normalize(Summit * radius
                        + East * (Spacing * i + 3.0 * Math.Sin(seed))
                        + North * (Spacing * j + 3.0 * Math.Cos(seed)));
                    double heat = VenusRelief.HeatFraction(direction.X, direction.Y, direction.Z);
                    if (heat <= 0.015)
                        continue;

                    Vector3D surface = planet.GetClosestSurfacePointGlobal(center + direction * radius);
                    _vents[_count++] = new Vent
                    {
                        Position = surface,
                        Up = direction,
                        Intensity = heat,
                        Phase = seed
                    };
                }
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

        private void Disable(Exception exception)
        {
            ThermalSession.Log("Effets visuels de Vénus suspendus. " + exception);
            Stop();
        }

        private void Stop()
        {
            ClearVents();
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
