using System;
using System.Collections.Generic;
using DonJThermal.Configuration;
using DonJThermal.Core;
using Sandbox.Game;
using Sandbox.Game.Entities;
using Sandbox.ModAPI;
using VRage.Game.ModAPI;
using VRage.ModAPI;
using VRageMath;

namespace DonJThermal.Integration
{
    internal sealed class EnvironmentSampler
    {
        private struct PlanetDisk
        {
            public MyPlanet Planet;
            public ClimateProfile Profile;
            public Vector3D Direction;
            public double Distance;
            public double Radius;
            public double ViewFraction;
        }

        private struct Context
        {
            public long Atmosphere;
            public long Ground;
            public long Radiation;
            public ShelterStatus Shelter;

            public bool Matches(Context other)
            {
                return Atmosphere == other.Atmosphere && Ground == other.Ground
                    && Radiation == other.Radiation && Shelter == other.Shelter;
            }
        }

        private const double ShortRayMeters = 50.0;
        private const double WallRayMeters = 12.0;
        private const double ChestHeightMeters = 1.25;
        private const double ContactWPerK = 3.0;
        private const double RestMetabolicW = 100.0;

        private readonly VenusVentField _volcanoes = new VenusVentField();
        private readonly ThermalConfiguration _configuration;
        private readonly ShelterDetector _shelter;
        private readonly Vector3D _climateAxis;
        private readonly List<MyPlanet> _planets = new List<MyPlanet>();
        private readonly List<IHitInfo> _hits = new List<IHitInfo>();
        private readonly List<PlanetDisk> _disks = new List<PlanetDisk>();
        private readonly List<RadiativeContribution> _radiation = new List<RadiativeContribution>();
        private readonly Dictionary<long, Context> _contexts = new Dictionary<long, Context>();
        private IMyEntities _entities;

        public EnvironmentSampler(ThermalConfiguration configuration)
        {
            _configuration = configuration;
            _shelter = new ShelterDetector(configuration);
            _climateAxis = Vector3D.Normalize(new Vector3D(configuration.ClimateAxisX,
                configuration.ClimateAxisY, configuration.ClimateAxisZ));
        }

        public void Start()
        {
            if (_entities != null)
                return;

            _entities = MyAPIGateway.Entities;
            if (_entities == null)
                throw new InvalidOperationException("Les entités du monde sont indisponibles.");

            _entities.OnEntityAdd += AddPlanet;
            _entities.OnEntityRemove += RemovePlanet;

            var initial = new HashSet<IMyEntity>();
            _entities.GetEntities(initial, entity => entity is MyPlanet);
            foreach (IMyEntity planet in initial)
                AddPlanet(planet);
        }

        public void Stop()
        {
            if (_entities != null)
            {
                _entities.OnEntityAdd -= AddPlanet;
                _entities.OnEntityRemove -= RemovePlanet;
                _entities = null;
            }

            _planets.Clear();
            _hits.Clear();
            _disks.Clear();
            _radiation.Clear();
            _contexts.Clear();
            _shelter.Stop();
        }

        public void Forget(long characterEntityId)
        {
            _shelter.Forget(characterEntityId);
            _contexts.Remove(characterEntityId);
        }

        public ClimateResult Sample(IMyCharacter character, double simulationSeconds)
        {
            Vector3D position = character.GetPosition();
            MatrixD orientation = character.WorldMatrix;
            Vector3D chest = position + orientation.Up * ChestHeightMeters;
            if (!IsFinite(chest.LengthSquared()))
                throw new InvalidOperationException("La position du personnage est invalide.");

            bool maintainedShelterVerified;
            var input = new ClimateInputs
            {
                MetabolicW = RestMetabolicW,
                WindFactor = 1.0,
                WeatherSolarTransmission = 1.0,
                ShelterStatus = _shelter.Detect(character, chest, simulationSeconds, out maintainedShelterVerified)
            };

            Vector3D sun = MyVisualScriptLogicProvider.GetSunDirection();
            double sunLength = sun.Length();
            if (sunLength <= 0.0 || double.IsNaN(sunLength) || double.IsInfinity(sunLength))
                throw new InvalidOperationException("La direction du Soleil est invalide.");
            sun /= sunLength;

            MyPlanet atmosphere;
            MyPlanet ground;
            Vector3D groundPoint;
            ObservePlanets(chest, ref input, out atmosphere, out ground, out groundPoint);

            double temperatureIndex = SampleAtmosphere(atmosphere, chest, sun, ref input);
            if (input.ShelterStatus == ShelterStatus.Exterior && !(character.Parent is IMyCockpit)
                && input.AtmosphereSubtypeId == VenusReliefs.SubtypeId && input.AtmosphericDensity > 0)
                input.VentHeat = VolcanicHeat(atmosphere, chest);
            if (ground != null)
            {
                input.HasGroundReference = true;
                input.GroundSubtypeId = ground.Generator.Id.SubtypeName;
                input.GroundK = TerrainTemperature(ground, groundPoint, sun,
                    ground == atmosphere ? temperatureIndex : 1.0, ground == atmosphere ? input.VentHeat : 0);
            }

            MyPlanet dominantDisk = ComposePlanetRadiation(atmosphere, sun, temperatureIndex, ref input);
            // Une cabine entretenue conserve son bilan intérieur, même près d'une surface froide.
            if (input.ShelterStatus != ShelterStatus.Maintained)
            {
                input.SunVisible = !IsSolarOccluded(chest, sun);
                input.WallViewFraction = SampleWallView(chest, orientation);
                IHitInfo contact = FirstObstacle(position + orientation.Up * 0.20,
                    position - orientation.Up * 0.25);
                if (input.WallViewFraction > 0.0 || contact != null)
                {
                    input.WallK = input.AtmosphericDensity > 0.0
                        ? ClimateModel.AirTemperatureK(_configuration, input)
                        : input.HasGroundReference ? input.GroundK : _configuration.UnconditionedSpaceWallK;
                    ApplyContact(contact, atmosphere, sun, temperatureIndex, ref input);
                }
            }

            ClimateResult result = ClimateModel.Evaluate(_configuration, input);
            result.ShelterVerified = maintainedShelterVerified;
            LogContext(character.EntityId, chest, atmosphere, ground, dominantDisk, result);
            return result;
        }

        private void AddPlanet(IMyEntity entity)
        {
            var planet = entity as MyPlanet;
            if (planet != null && !_planets.Contains(planet))
            {
                _planets.Add(planet);
                if (planet.Generator != null)
                    LogPlanet("planète enregistrée", planet, null);
            }
        }

        private void RemovePlanet(IMyEntity entity)
        {
            var planet = entity as MyPlanet;
            if (planet != null)
                _planets.Remove(planet);

            var grid = entity as IMyCubeGrid;
            if (grid != null)
                _shelter.RemoveGrid(grid.EntityId);
        }

        private void ObservePlanets(Vector3D position, ref ClimateInputs input,
            out MyPlanet atmosphere, out MyPlanet ground, out Vector3D groundPoint)
        {
            _disks.Clear();
            atmosphere = null;
            ground = null;
            groundPoint = Vector3D.Zero;
            double nearestGround = _configuration.RaycastDistanceMeters;
            double bestDensity = 0.0;
            double weightedFlux = 0.0;
            double totalWeight = 0.0;

            foreach (MyPlanet planet in _planets)
            {
                if (planet.MarkedForClose || planet.Generator == null)
                    continue;

                Vector3D offset = planet.WorldMatrix.Translation - position;
                double distance = offset.Length();
                if (!IsFinite(distance) || distance < 1.0 || !(planet.AverageRadius > 0.0))
                    continue;

                ClimateProfile profile = _configuration.GetProfile(planet.Generator.Id.SubtypeName);
                double radius = planet.AverageRadius;
                double surfaceRadius = radius;
                double falloff = PlanetFalloff(planet);
                if (distance <= planet.MaximumRadius + Math.Max(falloff, _configuration.RaycastDistanceMeters))
                {
                    Vector3D surface = planet.GetClosestSurfacePointGlobal(position);
                    surfaceRadius = (surface - planet.WorldMatrix.Translation).Length();
                    if (!IsFinite(surfaceRadius) || surfaceRadius <= 0.0)
                        throw new InvalidOperationException("Le rayon local du terrain est invalide.");
                    double gap = Vector3D.Distance(position, surface);
                    if (gap <= nearestGround && (ground == null || gap < nearestGround || planet.EntityId < ground.EntityId))
                    {
                        nearestGround = gap;
                        ground = planet;
                        groundPoint = surface;
                    }

                    if (_configuration.UseProfileSolarFlux)
                    {
                        double weight = EnvironmentGeometry.Influence(distance - surfaceRadius, falloff);
                        weightedFlux += weight * profile.SolarFluxWm2;
                        totalWeight += weight;
                        if (weight > 0.0 && profile == _configuration.GenericProfile)
                            input.HasGenericPlanetCalibration = true;
                    }
                }

                double density = 0.0;
                double altitude = Math.Max(0.0, distance - radius);
                if (planet.HasAtmosphere)
                {
                    if (profile.UseVenusAtmosphere)
                    {
                        altitude = VenusAtmosphere.ScaleAltitudeMeters(distance - radius, radius);
                        if (planet.Generator.Id.SubtypeName == VenusRelief.SubtypeId && altitude < VenusRelief.FreeAtmosphereMeters)
                        {
                            Vector3D normal = -offset / distance;
                            double surfaceAltitude = VenusAtmosphere.ScaleAltitudeMeters(surfaceRadius - radius, radius);
                            altitude = VenusRelief.AtmosphereElevation(altitude, surfaceAltitude, normal.X, normal.Y, normal.Z);
                        }
                        density = VenusAtmosphere.Evaluate(altitude).DensityKgM3 / VenusAtmosphere.StandardAirDensityKgM3;
                    }
                    else
                        density = planet.GetAirDensity(position);
                }
                if (!IsFinite(density) || density < 0.0)
                    throw new InvalidOperationException("La densité atmosphérique du moteur est invalide.");
                if (density > 0.0 && (atmosphere == null || density > bestDensity
                    || (density == bestDensity && planet.EntityId < atmosphere.EntityId)))
                {
                    bestDensity = density;
                    input.AltitudeMeters = altitude;
                    atmosphere = planet;
                }

                _disks.Add(new PlanetDisk
                {
                    Planet = planet,
                    Profile = profile,
                    Distance = distance,
                    Direction = offset / distance,
                    Radius = radius,
                    ViewFraction = EnvironmentGeometry.SurfaceView(radius, distance)
                });
            }

            input.AtmosphericDensity = bestDensity;
            input.IncidentSolarWm2 = ClimateModel.BlendSolarFluxWm2(weightedFlux, totalWeight);
        }

        private double PlanetFalloff(MyPlanet planet)
        {
            // Je prolonge au besoin l'influence pour que la transition couvre toute l'atmosphère du jeu.
            return planet.HasAtmosphere
                ? Math.Max(_configuration.PlanetInfluenceFalloffMeters,
                    planet.AverageRadius + planet.AtmosphereAltitude - planet.MinimumRadius)
                : _configuration.PlanetInfluenceFalloffMeters;
        }

        private double SampleAtmosphere(
            MyPlanet planet, Vector3D position, Vector3D sun, ref ClimateInputs input)
        {
            if (planet == null)
                return 1.0;

            Vector3D radial = position - planet.WorldMatrix.Translation;
            double distance = radial.Length();
            Vector3D normal = radial / distance;
            input.AtmosphereSubtypeId = planet.Generator.Id.SubtypeName;
            input.SunRadialDot = Clamp(Vector3D.Dot(normal, sun), -1.0, 1.0);
            input.LatitudeAxisDot = Clamp(Vector3D.Dot(normal, _climateAxis), -1.0, 1.0);

            IMyWeatherEffects weather = MyAPIGateway.Session.WeatherEffects;
            if (weather == null)
                return 1.0;

            // La météo fournit un indice relatif. J'en fais un écart en kelvins propre au profil.
            double temperatureIndex = weather.GetTemperatureMultiplier(position);
            input.WeatherTemperatureDeltaK = WeatherDelta(
                ClimateModel.AtmosphereProfile(_configuration, input.AtmosphereSubtypeId), temperatureIndex);
            input.WeatherSolarTransmission = Clamp(weather.GetSolarMultiplier(position), 0.0, 1.0);
            input.WindFactor = Clamp(weather.GetWindMultiplier(position), 0.0, 4.0);
            return temperatureIndex;
        }

        private MyPlanet ComposePlanetRadiation(
            MyPlanet atmosphere, Vector3D sun, double temperatureIndex, ref ClimateInputs input)
        {
            _radiation.Clear();
            MyPlanet dominant = null;
            double largestView = 0.0;
            for (int i = 0; i < _disks.Count; i++)
            {
                PlanetDisk disk = _disks[i];
                if (disk.ViewFraction <= 0.0 || IsPlanetDiskHidden(i))
                    continue;

                double localWeather = disk.Planet == atmosphere ? temperatureIndex : 1.0;
                _radiation.Add(new RadiativeContribution
                {
                    ViewFraction = disk.ViewFraction,
                    // J'utilise le niveau de référence pour le disque entier, indépendamment du terrain affiché.
                    TemperatureK = disk.Profile.UseVenusAtmosphere
                        ? VenusAtmosphere.DiskRadiationTemperatureK
                        : SurfaceTemperature(disk.Profile, -disk.Direction, sun, 0.0, localWeather)
                });
                if (disk.Profile == _configuration.GenericProfile)
                    input.HasGenericPlanetCalibration = true;
                if (disk.ViewFraction > largestView)
                {
                    largestView = disk.ViewFraction;
                    dominant = disk.Planet;
                }
            }
            input.PlanetRadiation = _radiation;
            return dominant;
        }

        private bool IsPlanetDiskHidden(int index)
        {
            PlanetDisk disk = _disks[index];
            for (int i = 0; i < _disks.Count; i++)
            {
                PlanetDisk other = _disks[i];
                if (EnvironmentGeometry.IsDiskFullyOccluded(other.Radius, other.Distance,
                    disk.Radius, disk.Distance, Vector3D.Dot(other.Direction, disk.Direction)))
                    return true;
            }
            return false;
        }

        private double VolcanicHeat(MyPlanet planet, Vector3D chest)
        {
            _volcanoes.Update(planet, chest, false);
            double heat = 0;
            for (int i = 0; i < _volcanoes.Count; i++)
            {
                var vent = _volcanoes.Nearby[i];
                Vector3D jet = vent.Position + vent.Up * 1.1;
                double distance = Vector3D.Distance(chest, jet);
                double intensity = vent.Source.Heat(distance);
                // Le rayonnement direct ne traverse ni les rochers ni les cloisons.
                if (intensity > heat && (distance < 0.05 || FirstObstacle(chest, jet) == null))
                    heat = intensity;
            }
            return heat;
        }

        private double TerrainTemperature(MyPlanet planet, Vector3D point, Vector3D sun, double temperatureIndex,
            double ventHeat = 0)
        {
            Vector3D outward = point - planet.WorldMatrix.Translation;
            double radius = outward.Length();
            ClimateProfile profile = _configuration.GetProfile(planet.Generator.Id.SubtypeName);
            double elevation = profile.UseVenusAtmosphere
                ? VenusAtmosphere.ScaleAltitudeMeters(radius - planet.AverageRadius, planet.AverageRadius)
                : Math.Max(0.0, radius - planet.AverageRadius);
            Vector3D normal = outward / radius;
            double anomaly = 0.0;
            string subtype = planet.Generator.Id.SubtypeName;
            if (profile.UseVenusAtmosphere && (subtype == VenusRelief.SubtypeId || subtype == VenusReliefs.SubtypeId))
            {
                elevation = VenusReliefs.GroundElevation(subtype, elevation, normal.X, normal.Y, normal.Z);
                anomaly = VenusRelief.VentTemperatureRiseK * VenusReliefs.HeatFraction(subtype, normal.X, normal.Y, normal.Z);
            }
            // Au sommet de Maat, je garde l'anomalie la plus chaude sans additionner les deux.
            if (profile.UseVenusAtmosphere && subtype == VenusReliefs.SubtypeId)
                anomaly = Math.Max(anomaly, VenusVolcanism.SurfaceRiseK * ventHeat);
            return SurfaceTemperature(profile, normal, sun, elevation, temperatureIndex) + anomaly;
        }

        private double SurfaceTemperature(ClimateProfile profile, Vector3D outward, Vector3D sun,
            double elevation, double temperatureIndex)
        {
            return ClimateModel.SurfaceTemperatureK(profile, Clamp(Vector3D.Dot(outward, sun), -1.0, 1.0),
                Clamp(Vector3D.Dot(outward, _climateAxis), -1.0, 1.0), elevation,
                WeatherDelta(profile, temperatureIndex), _configuration.MaximumWeatherCorrectionK);
        }

        private double WeatherDelta(ClimateProfile profile, double temperatureIndex)
        {
            double cap = _configuration.MaximumWeatherCorrectionK;
            return Clamp((temperatureIndex - 1.0) * profile.WeatherAdjustmentScaleK, -cap, cap);
        }

        private void ApplyContact(IHitInfo contact, MyPlanet atmosphere, Vector3D sun,
            double temperatureIndex, ref ClimateInputs input)
        {
            if (contact == null)
                return;

            IMyEntity entity = contact.HitEntity;
            var voxel = entity as MyVoxelBase;
            var planet = voxel == null ? null : voxel.RootVoxel as MyPlanet;
            if (planet != null && planet.Generator != null)
                input.ContactK = TerrainTemperature(planet, contact.Position, sun,
                    planet == atmosphere ? temperatureIndex : 1.0, planet == atmosphere ? input.VentHeat : 0);
            else if (voxel != null || entity is IMyCubeGrid || entity is IMyCubeBlock
                || entity.GetTopMostParent() is IMyCubeGrid)
                input.ContactK = input.WallK;
            else
                return;

            input.ContactWPerK = ContactWPerK;
        }

        private void LogContext(long characterId, Vector3D position, MyPlanet atmosphere,
            MyPlanet ground, MyPlanet radiation, ClimateResult result)
        {
            var context = new Context
            {
                Atmosphere = atmosphere == null ? 0 : atmosphere.EntityId,
                Ground = ground == null ? 0 : ground.EntityId,
                Radiation = radiation == null ? 0 : radiation.EntityId,
                Shelter = result.ShelterStatus
            };
            Context previous;
            if (_contexts.TryGetValue(characterId, out previous) && previous.Matches(context))
                return;

            _contexts[characterId] = context;
            ThermalSession.Log("Contexte du corps " + characterId + ", abri " + result.ShelterStatus
                + ", atmosphère " + context.Atmosphere + ", terrain " + context.Ground
                + ", disque dominant " + context.Radiation
                + " · air " + (result.HasAir ? CelsiusForLog(result.Sample.AirK) : "absent")
                + " · surface " + (result.HasSurface ? CelsiusForLog(result.DisplaySurfaceK) : "absente")
                + " · flux reçu " + result.Sample.SolarWm2.ToString("F2") + " W/m²"
                + " · contact " + result.Sample.ContactWPerK + " W/K.");
            if (atmosphere != null)
                LogPlanet("gaz", atmosphere, position);
            if (ground != null && ground != atmosphere)
                LogPlanet("terrain", ground, position);
            if (radiation != null && radiation != atmosphere && radiation != ground)
                LogPlanet("rayonnement", radiation, position);
        }

        private static string CelsiusForLog(double temperatureK)
        {
            return (temperatureK - 273.15).ToString("F2") + " °C";
        }

        private void LogPlanet(string usage, MyPlanet planet, Vector3D? position)
        {
            string subtype = planet.Generator.Id.SubtypeName;
            ClimateProfile profile = _configuration.GetProfile(subtype);
            ClimateProfile gas = ClimateModel.AtmosphereProfile(_configuration, subtype);
            string density = position.HasValue
                ? (planet.HasAtmosphere ? planet.GetAirDensity(position.Value) : 0.0).ToString()
                : "à relever au personnage";
            ThermalSession.Log(usage + " · révision " + ThermalConfiguration.ClimateModelRevision
                + " · configuration v" + _configuration.ConfigurationVersion
                + " · planète " + planet.EntityId + " · générateur " + subtype
                + " · profil " + profile.SubtypeId + " · calibration du gaz " + gas.SubtypeId
                + " · air " + gas.AirNightC + "/" + gas.AirDayC + " °C"
                + " · surface " + profile.SurfaceNightC + "/" + profile.SurfaceDayC + " °C"
                + " · atmosphère " + planet.HasAtmosphere + " · densité " + density
                + " · personnalisations " + ThermalConfigurationMigration.DescribeOverrides(profile)
                + " · échanges atmosphériques désactivés " + profile.DisableAtmosphericExchange + ".");
        }

        private bool IsSolarOccluded(Vector3D origin, Vector3D direction)
        {
            double reach = _configuration.RaycastDistanceMeters;
            foreach (MyPlanet planet in _planets)
            {
                if (planet.MarkedForClose)
                    continue;

                Vector3D offset = planet.WorldMatrix.Translation - origin;
                double distanceSquared = offset.LengthSquared();
                double forward = Vector3D.Dot(offset, direction);
                double entry;
                double exit;
                // Le noyau sphérique masque les éclipses lointaines. Le relief et les cavités restent du ressort des voxels.
                if (EnvironmentGeometry.IntersectSolarRay(distanceSquared, forward, planet.MinimumRadius,
                    out entry, out exit) && entry > 0.0)
                    return true;

                if (EnvironmentGeometry.IntersectSolarRay(distanceSquared, forward, planet.MaximumRadius,
                    out entry, out exit))
                    reach = Math.Max(reach, exit + 1.0);
            }

            double near = Math.Min(ShortRayMeters, reach);
            Vector3D mid = origin + direction * near;
            if (FirstObstacle(origin, mid) != null)
                return true;

            IHitInfo hit;
            return reach > near && MyAPIGateway.Physics.CastLongRay(
                mid, origin + direction * reach, out hit, false);
        }

        private double SampleWallView(Vector3D chest, MatrixD orientation)
        {
            int blocked = 0;
            if (FirstObstacle(chest, chest + orientation.Forward * WallRayMeters) != null)
                blocked++;
            if (FirstObstacle(chest, chest + orientation.Backward * WallRayMeters) != null)
                blocked++;
            if (FirstObstacle(chest, chest + orientation.Left * WallRayMeters) != null)
                blocked++;
            if (FirstObstacle(chest, chest + orientation.Right * WallRayMeters) != null)
                blocked++;
            if (FirstObstacle(chest, chest + orientation.Up * WallRayMeters) != null)
                blocked++;

            IHitInfo floor = FirstObstacle(chest, chest + orientation.Down * WallRayMeters);
            if (floor != null)
            {
                var voxels = floor.HitEntity as MyVoxelBase;
                // Le sol planétaire a déjà son facteur de vue. Une plate-forme ou un astéroïde compte comme paroi.
                if (voxels == null || !(voxels.RootVoxel is MyPlanet))
                    blocked++;
            }

            return blocked / 6.0;
        }

        private IHitInfo FirstObstacle(Vector3D from, Vector3D to)
        {
            _hits.Clear();
            MyAPIGateway.Physics.CastRay(from, to, _hits);

            double nearest = double.PositiveInfinity;
            IHitInfo obstacle = null;
            foreach (IHitInfo hit in _hits)
            {
                if (hit.HitEntity == null || hit.HitEntity is IMyCharacter)
                    continue;

                double distance = Vector3D.DistanceSquared(from, hit.Position);
                if (distance < nearest)
                {
                    obstacle = hit;
                    nearest = distance;
                }
            }

            return obstacle;
        }

        private static double Clamp(double value, double minimum, double maximum)
        {
            if (!IsFinite(value))
                throw new InvalidOperationException("La donnée du monde n'est pas finie.");

            return Math.Max(minimum, Math.Min(maximum, value));
        }

        private static bool IsFinite(double value)
        {
            return !double.IsNaN(value) && !double.IsInfinity(value);
        }
    }
}
