using System;
using System.Linq;
using DonJThermal.Configuration;
using DonJThermal.Core;
using DonJThermal.Networking;
using DonJThermal.Presentation;
using Xunit;

public sealed class VenusAtmosphereTests
{
    [Theory]
    [InlineData(1000.0, 730.9, 9216000.0, 65.28)]
    [InlineData(11000.0, 651.3, 4720000.0, 37.98)]
    [InlineData(21000.0, 575.5, 2214000.0, 20.25)]
    [InlineData(51000.0, 347.3, 100400.0, 1.515)]
    [InlineData(71000.0, 243.5, 3440.0, 0.07381)]
    [InlineData(101000.0, 174.1, 2.252, 0.00006718)]
    [InlineData(117000.0, 190.2, 0.05199, 0.000001405)]
    public void ReproducesPioneerSounderObservationsAtTheirActualDatum(
        double mapAltitude, double temperature, double pressure, double density)
    {
        VenusAtmosphereState state = VenusAtmosphere.Evaluate(mapAltitude);

        Assert.Equal(temperature, state.TemperatureK, 10);
        Assert.Equal(pressure, state.PressurePa, 8);
        Assert.Equal(density, state.DensityKgM3, 10);
    }

    [Fact]
    public void InterpolatesTemperatureAndPressureWithoutLinearPressureBias()
    {
        VenusAtmosphereState state = VenusAtmosphere.Evaluate(1500.0);

        Assert.Equal(726.8, state.TemperatureK, 10);
        Assert.Equal(Math.Sqrt(9216000.0 * 8652000.0), state.PressurePa, 8);
        Assert.Equal(Math.Sqrt(65.28 * 62.08), state.DensityKgM3, 10);
    }

    [Fact]
    public void PreservesColdHighlandsAndHotDepressions()
    {
        VenusAtmosphereState basin = VenusAtmosphere.Evaluate(-3000.0);
        VenusAtmosphereState datum = VenusAtmosphere.Evaluate(0.0);
        VenusAtmosphereState summit = VenusAtmosphere.Evaluate(12000.0);

        Assert.Equal(739.1, datum.TemperatureK, 8);
        Assert.Equal(642.6, summit.TemperatureK, 8);
        Assert.True(basin.TemperatureK > datum.TemperatureK);
        Assert.True(basin.PressurePa > datum.PressurePa);
        Assert.True(datum.PressurePa > summit.PressurePa);
    }

    [Theory]
    [InlineData(9500.0)]
    [InlineData(30000.0)]
    [InlineData(60000.0)]
    public void SameScaledElevationProducesSameClimateOnEveryPlanetSize(double gameRadius)
    {
        double gameElevation = 11000.0 / VenusAtmosphere.MapReferenceRadiusMeters * gameRadius;
        double elevation = VenusAtmosphere.ScaleAltitudeMeters(gameElevation, gameRadius);

        Assert.Equal(11000.0, elevation, 8);
        Assert.Equal(651.3, VenusAtmosphere.Evaluate(elevation).TemperatureK, 8);
    }

    [Fact]
    public void PressureAndDensityDecreaseContinuouslyIntoTheExosphere()
    {
        VenusAtmosphereState previous = VenusAtmosphere.Evaluate(-3000.0);
        for (double altitude = -2900.0; altitude <= 200000.0; altitude += 100.0)
        {
            VenusAtmosphereState current = VenusAtmosphere.Evaluate(altitude);
            Assert.InRange(current.TemperatureK, 150.0, 800.0);
            Assert.InRange(current.PressurePa, 0.0, previous.PressurePa);
            Assert.InRange(current.DensityKgM3, 0.0, previous.DensityKgM3);
            previous = current;
        }

        Assert.Equal(0.0, previous.PressurePa);
        Assert.Equal(0.0, previous.DensityKgM3);
        Assert.Equal(0.0, VenusAtmosphere.Evaluate(double.MaxValue).PressurePa);
    }

    [Theory]
    [InlineData(double.NaN)]
    [InlineData(double.PositiveInfinity)]
    [InlineData(double.NegativeInfinity)]
    public void RejectsNonFiniteAltitudes(double value)
    {
        Assert.Throws<ArgumentException>(() => VenusAtmosphere.Evaluate(value));
        Assert.Throws<ArgumentException>(() => VenusAtmosphere.ScaleAltitudeMeters(value, 60000.0));
    }

    [Fact]
    public void SurfaceStaysHotAtNightAndIgnoresUnrelatedVanillaWeather()
    {
        ThermalConfiguration configuration = ThermalConfiguration.CreateDefault();
        ClimateInputs input = AtAltitude(1000.0);
        input.GroundK = 730.9;
        input.HasGroundReference = true;
        input.GroundSubtypeId = VenusAtmosphere.SubtypeId;
        ClimateResult day = ClimateModel.Evaluate(configuration, input);
        input.SunRadialDot = -1.0;
        input.SunVisible = false;
        input.LatitudeAxisDot = 1.0;
        input.WeatherTemperatureDeltaK = -1000.0;
        input.WeatherSolarTransmission = 0.0;
        ClimateResult night = ClimateModel.Evaluate(configuration, input);

        Assert.True(day.HasAir);
        Assert.True(day.IsVenusAtmosphere);
        Assert.Equal(9216000.0, day.PressurePa, 8);
        Assert.Equal(730.9, day.Sample.AirK, 8);
        Assert.Equal(730.9, day.Sample.RadiantK, 8);
        Assert.Equal(40.0, day.Sample.ConvectionWm2K, 8);
        Assert.Equal(65.0325, day.Sample.SolarWm2, 8);
        Assert.Equal(day.Sample.AirK, night.Sample.AirK);
        Assert.Equal(day.Sample.RadiantK, night.Sample.RadiantK);
        Assert.Equal(day.PressurePa, night.PressurePa);
        Assert.Equal(0.0, night.Sample.SolarWm2);
        Assert.Equal(730.9, ClimateModel.SurfaceTemperatureK(configuration.GetProfile(VenusAtmosphere.SubtypeId),
            -1.0, 1.0, 1000.0, -1000.0, configuration.MaximumWeatherCorrectionK), 8);
    }

    [Fact]
    public void HighAltitudeLosesPressureConvectionAndInfraredHeating()
    {
        ThermalConfiguration configuration = ThermalConfiguration.CreateDefault();
        ClimateResult surface = ClimateModel.Evaluate(configuration, AtAltitude(1000.0));
        ClimateResult high = ClimateModel.Evaluate(configuration, AtAltitude(101000.0));
        ClimateResult space = ClimateModel.Evaluate(configuration, AtAltitude(200000.0));

        Assert.Equal(174.1, high.Sample.AirK, 8);
        Assert.True(high.PressurePa < surface.PressurePa / 1000000.0);
        Assert.True(high.Sample.ConvectionWm2K < surface.Sample.ConvectionWm2K / 500.0);
        Assert.True(high.Sample.RadiantK < 100.0);
        Assert.False(space.HasAir);
        Assert.False(space.IsVenusAtmosphere);
        Assert.Equal(0.0, space.PressurePa);
        Assert.Equal(0.0, space.Sample.ConvectionWm2K);
    }

    [Fact]
    public void MaintainedShelterDoesNotLeakExteriorVenusPressureIntoHud()
    {
        ThermalConfiguration configuration = ThermalConfiguration.CreateDefault();
        ClimateInputs input = AtAltitude(1000.0);
        input.ShelterStatus = ShelterStatus.Maintained;
        ClimateResult result = ClimateModel.Evaluate(configuration, input);

        Assert.Equal(293.15, result.Sample.AirK, 8);
        Assert.False(result.IsVenusAtmosphere);
        Assert.Equal(0.0, result.PressurePa);
    }

    [Fact]
    public void AChargedSuitCannotNeutralizeSustainedVenusSurfaceExposure()
    {
        ThermalConfiguration configuration = ThermalConfiguration.CreateDefault();
        ThermalSample sample = ClimateModel.Evaluate(configuration, AtAltitude(1000.0)).Sample;
        ThermalState state = ThermalSimulation.Initialize();
        double charge = configuration.SuitEnergyEquivalentWh * 3600.0;
        double injury = 0.0;
        for (int step = 0; step < 2400; step++)
        {
            ThermalInterval result = ThermalSimulation.Advance(state, sample, 0.5, charge);
            charge -= result.ElectricalJ;
            injury += result.Damage;
            state = result.State;
            Assert.InRange(charge, 0.0, configuration.SuitEnergyEquivalentWh * 3600.0);
            Assert.InRange(state.ShellK, 293.15, 800.0);
        }

        Assert.True(state.CoreK > 312.15);
        Assert.True(injury > 0.0);
    }

    [Fact]
    public void VersionTwoMigrationAddsOnlyVenusAndPreservesExistingOverrides()
    {
        ThermalConfiguration configuration = ThermalConfiguration.CreateDefault();
        ClimateProfile europa = configuration.GetProfile("Europa");
        europa.HasAir = false;
        europa.SurfaceDayC = -80.0;
        configuration.Profiles = new[] { europa };
        configuration.ConfigurationVersion = 2;

        Assert.True(ThermalConfigurationMigration.Upgrade(configuration));
        configuration.Validate();

        Assert.Equal(2, configuration.Profiles.Length);
        Assert.Same(europa, configuration.GetProfile("Europa"));
        Assert.False(europa.HasAir);
        Assert.False(europa.DisableAtmosphericExchange);
        Assert.Equal(-80.0, europa.SurfaceDayC);
        Assert.True(configuration.GetProfile(VenusAtmosphere.SubtypeId).UseVenusAtmosphere);
        Assert.False(ThermalConfigurationMigration.Upgrade(configuration));
    }

    [Fact]
    public void MigrationPreservesAnExplicitCustomVenusProfile()
    {
        ThermalConfiguration configuration = ThermalConfiguration.CreateDefault();
        ClimateProfile profile = configuration.GetProfile(VenusAtmosphere.SubtypeId);
        profile.UseVenusAtmosphere = false;
        profile.AirDayC = 500.0;
        configuration.ConfigurationVersion = 2;

        ThermalConfigurationMigration.Upgrade(configuration);
        configuration.Validate();

        Assert.Same(profile, configuration.GetProfile(VenusAtmosphere.SubtypeId));
        Assert.False(profile.UseVenusAtmosphere);
        Assert.Equal(500.0, profile.AirDayC);
        Assert.Equal(1, configuration.Profiles.Count(item => item.SubtypeId == VenusAtmosphere.SubtypeId));
    }

    [Fact]
    public void PressureSurvivesNetworkRoundTripAndAppearsAsNonBreathableCo2()
    {
        ThermalSnapshot original = Snapshot();
        ThermalSnapshot received;

        Assert.True(ThermalSnapshot.TryAccept(original.Encode(), true, 44, 2, out received));
        Assert.True(received.IsVenusAtmosphere);
        Assert.Equal(9216000.0, received.PressurePa);

        ThermalHudView view = ThermalHudFormatter.Format(new ThermalHudData
        {
            AirK = received.AirK,
            CoreK = received.CoreK,
            ShellK = received.ShellK,
            ExposureK = received.ExposureK,
            HasAir = received.HasAir,
            IsVenusAtmosphere = received.IsVenusAtmosphere,
            PressurePa = received.PressurePa,
            Regulation = received.Regulation
        });
        Assert.Equal("CO₂ : +458 °C", view.Medium);
        Assert.Contains("92,16 bar", view.ProfileNote);
        Assert.Contains("Non respirable", view.ProfileNote);
    }

    [Theory]
    [InlineData(double.NaN)]
    [InlineData(double.PositiveInfinity)]
    [InlineData(-1.0)]
    [InlineData(20000001.0)]
    [InlineData(0.0)]
    public void RejectsInvalidVenusPressureOnTheWire(double pressure)
    {
        ThermalSnapshot snapshot = Snapshot();
        snapshot.PressurePa = pressure;
        ThermalSnapshot received;

        Assert.False(ThermalSnapshot.TryAccept(snapshot.Encode(), true, 44, 2, out received));
    }

    [Fact]
    public void RejectsPressureWithoutAValidExteriorAtmosphere()
    {
        ThermalSnapshot snapshot = Snapshot();
        ThermalSnapshot received;
        snapshot.HasAir = false;
        Assert.False(ThermalSnapshot.TryAccept(snapshot.Encode(), true, 44, 2, out received));
        snapshot.HasAir = true;
        snapshot.Shelter = ShelterStatus.Maintained;
        Assert.False(ThermalSnapshot.TryAccept(snapshot.Encode(), true, 44, 2, out received));
        snapshot.Shelter = ShelterStatus.Exterior;
        snapshot.IsVenusAtmosphere = false;
        Assert.False(ThermalSnapshot.TryAccept(snapshot.Encode(), true, 44, 2, out received));
    }

    private static ClimateInputs AtAltitude(double altitude)
    {
        return new ClimateInputs
        {
            AtmosphereSubtypeId = VenusAtmosphere.SubtypeId,
            AltitudeMeters = altitude,
            AtmosphericDensity = VenusAtmosphere.Evaluate(altitude).DensityKgM3 / VenusAtmosphere.StandardAirDensityKgM3,
            IncidentSolarWm2 = 2601.3,
            WindFactor = 1.0,
            WeatherSolarTransmission = 1.0,
            SunVisible = true,
            SunRadialDot = 1.0,
            MetabolicW = 100.0
        };
    }

    private static ThermalSnapshot Snapshot()
    {
        return new ThermalSnapshot
        {
            Sequence = 3,
            CharacterId = 44,
            CoreK = 310.15,
            ShellK = 350.0,
            AirK = 730.9,
            SurfaceK = 730.9,
            ExposureK = 730.9,
            SolarWm2 = 65.0325,
            PressurePa = 9216000.0,
            IsVenusAtmosphere = true,
            HasAir = true,
            Regulation = ThermalRegulation.Cooling,
            HudX = 0.02,
            HudY = 0.72,
            HudScale = 0.8
        };
    }
}
