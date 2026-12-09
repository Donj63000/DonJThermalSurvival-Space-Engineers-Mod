using System;
using System.IO;
using System.Xml.Serialization;
using DonJThermal.Configuration;
using DonJThermal.Core;
using Xunit;

public sealed class ClimateModelTests
{
    [Theory]
    [InlineData(-1.0, -83.0, -93.0)]
    [InlineData(0.0, -48.0, -93.0)]
    [InlineData(1.0, -13.0, 17.0)]
    public void MarsCalibratesAirAndGroundIndependently(double sunDot, double airC, double surfaceC)
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Mars", sunDot);
        input.AtmosphericDensity = 1.0;
        ClimateResult climate = ClimateModel.Evaluate(configuration, input);

        Assert.True(climate.HasAir);
        Assert.True(climate.HasSurface);
        Assert.Equal(ClimateModel.ToKelvin(airC), climate.Sample.AirK, 10);
        Assert.Equal(ClimateModel.ToKelvin(surfaceC), climate.Sample.SurfaceK, 10);
    }

    [Theory]
    [InlineData(-1.0, -173.0)]
    [InlineData(0.0, -173.0)]
    [InlineData(1.0, 127.0)]
    public void MoonCalibratesSurfaceAndAppliesNoConvection(double sunDot, double surfaceC)
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Moon", sunDot);
        ClimateResult climate = ClimateModel.Evaluate(configuration, input);

        Assert.False(climate.HasAir);
        Assert.True(climate.HasSurface);
        Assert.Equal(0.0, climate.Sample.ConvectionWm2K);
        Assert.Equal(ClimateModel.ToKelvin(surfaceC), climate.Sample.SurfaceK, 10);
    }

    [Fact]
    public void DensityEnablesConvectionWithoutAnOxygenInput()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Mars", 1.0);
        input.AtmosphericDensity = 0.25;
        input.WindFactor = 2.0;
        ClimateResult gas = ClimateModel.Evaluate(configuration, input);
        input.AtmosphericDensity = 0.0;
        ClimateResult vacuum = ClimateModel.Evaluate(configuration, input);

        Assert.Equal(0.375, gas.Sample.ConvectionWm2K, 10);
        Assert.True(gas.HasAir);
        Assert.Equal(0.0, vacuum.Sample.ConvectionWm2K);
        Assert.False(vacuum.HasAir);
        Assert.True(gas.Sample.RadiantK > vacuum.Sample.RadiantK);
    }

    [Fact]
    public void ShadowCutsDirectSunWithoutResettingGroundOrAir()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "EarthLike", 1.0);
        input.AtmosphericDensity = 1.0;
        ClimateResult sunshine = ClimateModel.Evaluate(configuration, input);
        input.SunVisible = false;
        ClimateResult shadow = ClimateModel.Evaluate(configuration, input);

        Assert.True(sunshine.Sample.SolarWm2 > 0.0);
        Assert.Equal(0.0, shadow.Sample.SolarWm2);
        Assert.Equal(sunshine.Sample.AirK, shadow.Sample.AirK);
        Assert.Equal(sunshine.Sample.SurfaceK, shadow.Sample.SurfaceK);
        Assert.Equal(sunshine.Sample.RadiantK, shadow.Sample.RadiantK);
    }

    [Fact]
    public void RadiantTemperatureUsesFourthPowersAndAllThreeViewFactors()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Moon", -1.0);
        input.WallViewFraction = 0.25;
        input.WallK = 300.0;
        double expectedK4 = 0.75 * (0.5 * ThermalKernel.Pow4(ClimateModel.ToKelvin(-173.0))
            + 0.5 * ThermalKernel.Pow4(ClimateModel.SpaceRadiantK)) + 0.25 * ThermalKernel.Pow4(300.0);

        ClimateResult climate = ClimateModel.Evaluate(configuration, input);

        Assert.Equal(Math.Sqrt(Math.Sqrt(expectedK4)), climate.Sample.RadiantK, 10);
    }

    [Theory]
    [InlineData(0.0, 1361.0)]
    [InlineData(0.5, 973.5)]
    [InlineData(1.0, 586.0)]
    public void ProfileSolarFluxBlendsIntoSpace(double influence, double solarWm2)
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Mars", 1.0);
        input.IncidentSolarWm2 = ClimateModel.BlendSolarFluxWm2(
            influence * configuration.GetProfile("Mars").SolarFluxWm2, influence);

        Assert.Equal(solarWm2, ClimateModel.Evaluate(configuration, input).Sample.SolarWm2, 10);

        configuration.UseProfileSolarFlux = false;
        Assert.Equal(1361.0, ClimateModel.Evaluate(configuration, input).Sample.SolarWm2, 10);
    }

    [Fact]
    public void WeatherAddsBoundedKelvinsAndAltitudeCorrectionSaturates()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        ClimateProfile profile = configuration.GetProfile("Mars");
        var input = Planet(configuration, "Mars", -1.0);
        input.AtmosphericDensity = 1.0;
        input.LatitudeAxisDot = 1.0;
        input.AltitudeMeters = 100000.0;
        input.WeatherTemperatureDeltaK = 1000.0;
        input.GroundK = ClimateModel.SurfaceTemperatureK(profile, -1.0, 1.0, 100000.0, 1000.0,
            configuration.MaximumWeatherCorrectionK);
        ClimateResult warm = ClimateModel.Evaluate(configuration, input);
        input.WeatherTemperatureDeltaK = -1000.0;
        input.GroundK = ClimateModel.SurfaceTemperatureK(profile, -1.0, 1.0, 100000.0, -1000.0,
            configuration.MaximumWeatherCorrectionK);
        ClimateResult cold = ClimateModel.Evaluate(configuration, input);

        Assert.Equal(ClimateModel.ToKelvin(-83.0 - 12.0 - 45.0 + 30.0), warm.Sample.AirK, 10);
        Assert.Equal(ClimateModel.ToKelvin(-93.0 - 5.0 - 20.0 + 15.0), warm.Sample.SurfaceK, 10);
        Assert.Equal(60.0, warm.Sample.AirK - cold.Sample.AirK, 10);
        Assert.Equal(30.0, warm.Sample.SurfaceK - cold.Sample.SurfaceK, 10);
    }

    [Fact]
    public void OnlyMaintainedShelterProvidesConditionedAirInVacuum()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, null, 1.0);
        input.ShelterStatus = ShelterStatus.Indeterminate;
        ClimateResult unknown = ClimateModel.Evaluate(configuration, input);
        input.ShelterStatus = ShelterStatus.Maintained;
        ClimateResult interior = ClimateModel.Evaluate(configuration, input);

        Assert.False(unknown.HasAir);
        Assert.Equal(ShelterStatus.Indeterminate, unknown.ShelterStatus);
        Assert.True(interior.HasAir);
        Assert.False(interior.HasSurface);
        Assert.Equal(ClimateModel.ToKelvin(20.0), interior.Sample.AirK);
        Assert.Equal(interior.Sample.AirK, interior.Sample.RadiantK);
        Assert.Equal(0.0, interior.Sample.SolarWm2);
    }

    [Fact]
    public void GenericProfileUsesTheActualSubtypeAndRequiresGasToConvect()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "CustomSubtype", 0.0);
        configuration.GenericProfile.AirNightC = -40.0;
        configuration.GenericProfile.AirDayC = 20.0;
        input.AtmosphericDensity = 1.0;
        ClimateResult atmosphere = ClimateModel.Evaluate(configuration, input);
        input.AtmosphericDensity = 0.0;
        ClimateResult vacuum = ClimateModel.Evaluate(configuration, input);

        Assert.True(atmosphere.IsGenericProfile);
        Assert.Equal("CustomSubtype", atmosphere.ProfileSubtypeId);
        Assert.Equal(ClimateModel.ToKelvin(-10.0), atmosphere.Sample.AirK);
        Assert.True(vacuum.IsGenericProfile);
        Assert.False(vacuum.HasAir);
        Assert.Equal(0.0, vacuum.Sample.ConvectionWm2K);
    }

    [Fact]
    public void RejectsNonFiniteInputsAndInvalidViewFractions()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "EarthLike", 0.0);
        input.SunRadialDot = double.NaN;
        Assert.Throws<ArgumentException>(() => ClimateModel.Evaluate(configuration, input));

        input.SunRadialDot = 0.0;
        input.PlanetRadiation[0] = new RadiativeContribution { ViewFraction = 0.6, TemperatureK = 280.0 };
        Assert.Throws<ArgumentException>(() => ClimateModel.Evaluate(configuration, input));
    }

    [Fact]
    public void ConfigurationRoundTripsAndRejectsDuplicateSubtypeIds()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        configuration.SuitEnergyEquivalentWh = 110.0;
        configuration.GetProfile("Mars").WeatherAdjustmentScaleK = 13.0;
        configuration.Validate();
        var serializer = new XmlSerializer(typeof(ThermalConfiguration));
        using (var stream = new MemoryStream())
        {
            serializer.Serialize(stream, configuration);
            stream.Position = 0;
            var restored = (ThermalConfiguration)serializer.Deserialize(stream);
            restored.Validate();

            Assert.Equal(8, restored.Profiles.Length);
            Assert.Equal(110.0, restored.SuitEnergyEquivalentWh);
            Assert.Equal(13.0, restored.GetProfile("Mars").WeatherAdjustmentScaleK);
            restored.Profiles[0].SubtypeId = "Mars";
            Assert.Throws<ArgumentException>(() => restored.Validate());
        }
    }

    [Fact]
    public void EuropaSurfaceAndTritonTemperaturesStayWithinTheirCryogenicBounds()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        ClimateProfile europa = configuration.GetProfile("Europa");
        ClimateProfile triton = configuration.GetProfile("Triton");
        Assert.Equal(ClimateModel.ToKelvin(-220.0),
            ClimateModel.SurfaceTemperatureK(europa, -1.0, 0.0, 0.0, 0.0, 30.0), 10);
        Assert.Equal(ClimateModel.ToKelvin(-140.0),
            ClimateModel.SurfaceTemperatureK(europa, 1.0, 0.0, 0.0, 0.0, 30.0), 10);

        foreach (double phase in new[] { -1.0, 0.0, 0.4, 1.0 })
        foreach (double latitude in new[] { -1.0, 0.0, 1.0 })
        foreach (double altitude in new[] { -1000.0, 0.0, 100000.0 })
        foreach (double weather in new[] { -1000.0, 0.0, 1000.0 })
        {
            double europaK = ClimateModel.SurfaceTemperatureK(europa, phase, latitude, altitude, weather,
                configuration.MaximumWeatherCorrectionK);
            Assert.InRange(europaK, ClimateModel.ToKelvin(-225.0), ClimateModel.ToKelvin(-140.0));

            var input = Planet(configuration, "Triton", phase);
            input.LatitudeAxisDot = latitude;
            input.AltitudeMeters = altitude;
            input.WeatherTemperatureDeltaK = weather;
            input.AtmosphericDensity = 1.0;
            input.GroundK = ClimateModel.SurfaceTemperatureK(triton, phase, latitude, altitude, weather,
                configuration.MaximumWeatherCorrectionK);
            ClimateResult result = ClimateModel.Evaluate(configuration, input);

            Assert.InRange(result.Sample.AirK, 1.0, ClimateModel.ToKelvin(-233.0));
            Assert.InRange(result.DisplaySurfaceK, 1.0, ClimateModel.ToKelvin(-230.0));
            Assert.InRange(result.Sample.RadiantK, 1.0, 1200.0);
        }
    }

    [Fact]
    public void SurfaceUsesTheFourthPowerOfKelvinTemperatureUnderPartialSun()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        ClimateProfile moon = configuration.GetProfile("Moon");
        double expected = Math.Pow(0.5 * Math.Pow(100.15, 4) + 0.5 * Math.Pow(400.15, 4), 0.25);

        Assert.Equal(expected, ClimateModel.SurfaceTemperatureK(moon, 0.5, 0.0, 0.0, 0.0, 30.0), 10);
    }

    [Fact]
    public void FixedTerrainAndAtmosphereCanReferToDifferentBodies()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Moon", 1.0);
        input.AtmosphereSubtypeId = "EarthLike";
        input.AtmosphericDensity = 1.0;
        ClimateResult low = ClimateModel.Evaluate(configuration, input);

        input.AltitudeMeters = 10000.0;
        ClimateResult high = ClimateModel.Evaluate(configuration, input);

        Assert.Equal(ClimateModel.ToKelvin(25.0), low.Sample.AirK, 10);
        Assert.Equal(ClimateModel.ToKelvin(-20.0), high.Sample.AirK, 10);
        Assert.Equal(ClimateModel.ToKelvin(127.0), low.DisplaySurfaceK, 10);
        Assert.Equal(low.DisplaySurfaceK, high.DisplaySurfaceK);
    }

    [Fact]
    public void WindlessGasConvectsAndSolarTransmissionIsAppliedOnce()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Mars", 1.0);
        input.AtmosphericDensity = 0.25;
        input.WindFactor = 0.0;
        input.WeatherSolarTransmission = 0.2;
        input.IncidentSolarWm2 = 586.0;

        ClimateResult gas = ClimateModel.Evaluate(configuration, input);

        Assert.Equal(0.25, gas.Sample.ConvectionWm2K, 10);
        Assert.Equal(586.0 * 0.95 * 0.8, gas.Sample.SolarWm2, 10);
    }

    [Fact]
    public void AModifiedMoonWithGasUsesGenericAirButRetainsItsLunarSurface()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Moon", 1.0);
        input.AtmosphericDensity = 1.0;

        ClimateResult gas = ClimateModel.Evaluate(configuration, input);

        Assert.True(gas.HasAir);
        Assert.True(gas.IsGenericProfile);
        Assert.Equal(ClimateModel.ToKelvin(configuration.GenericProfile.AirDayC), gas.Sample.AirK, 10);
        Assert.Equal(ClimateModel.ToKelvin(127.0), gas.DisplaySurfaceK, 10);
        Assert.True(gas.Sample.ConvectionWm2K > 0.0);
    }

    [Fact]
    public void DisablingAtmosphericExchangeKeepsMeasuredGasAndItsTemperature()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Europa", 1.0);
        configuration.GetProfile("Europa").DisableAtmosphericExchange = true;
        input.AtmosphericDensity = 1.0;
        input.IncidentSolarWm2 = 50;
        input.WeatherSolarTransmission = 0.1;

        ClimateResult disabled = ClimateModel.Evaluate(configuration, input);

        Assert.True(disabled.HasAir);
        Assert.Equal(ClimateModel.ToKelvin(-160.0), disabled.Sample.AirK, 10);
        Assert.Equal(0.0, disabled.Sample.ConvectionWm2K);
        Assert.Equal(50, disabled.Sample.SolarWm2);
    }

    [Fact]
    public void PlanetRadiationDoesNotRequireLocalTerrainOrAtmosphere()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, null, 1.0);
        input.PlanetRadiation = new[] { new RadiativeContribution { ViewFraction = 0.2, TemperatureK = 310.0 } };

        ClimateResult orbit = ClimateModel.Evaluate(configuration, input);

        Assert.False(orbit.HasAir);
        Assert.False(orbit.HasSurface);
        Assert.Equal(ClimateModel.SpaceRadiantK, orbit.DisplaySurfaceK);
        double expectedK4 = 0.2 * Math.Pow(310.0, 4) + 0.8 * Math.Pow(ClimateModel.SpaceRadiantK, 4);
        Assert.Equal(Math.Pow(expectedK4, 0.25), orbit.Sample.RadiantK, 10);
    }

    [Fact]
    public void SolarRegionsBlendContinuouslyAcrossUnitTotalWeight()
    {
        double atBoundary = ClimateModel.BlendSolarFluxWm2(0.75 * 50.0 + 0.25 * 586.0, 1.0);
        double before = ClimateModel.BlendSolarFluxWm2(0.75 * 50.0 + (0.25 - 1e-9) * 586.0, 1.0 - 1e-9);
        double after = ClimateModel.BlendSolarFluxWm2(0.75 * 50.0 + (0.25 + 1e-9) * 586.0, 1.0 + 1e-9);

        Assert.Equal(184.0, atBoundary, 10);
        Assert.InRange(Math.Abs(before - atBoundary), 0.0, 0.00001);
        Assert.InRange(Math.Abs(after - atBoundary), 0.0, 0.00001);
        Assert.InRange(ClimateModel.BlendSolarFluxWm2(0.75 * 50.0 + 0.75 * 586.0, 1.5), 50.0, 586.0);
    }

    [Fact]
    public void ContactTemperatureOverridesTheDisplayedGroundAndSurvivesInVacuum()
    {
        var configuration = ThermalConfiguration.CreateDefault();
        var input = Planet(configuration, "Europa", -1.0);
        input.ContactWPerK = 3.0;
        input.ContactK = 230.0;
        ClimateResult onGrid = ClimateModel.Evaluate(configuration, input);

        Assert.True(onGrid.HasSurface);
        Assert.Equal(230.0, onGrid.DisplaySurfaceK);
        Assert.Equal(ClimateModel.ToKelvin(-220.0), onGrid.Sample.SurfaceK, 10);
        Assert.Equal(3.0, onGrid.Sample.ContactWPerK);
        Assert.Equal(230.0, onGrid.Sample.ContactK);

        var space = Planet(configuration, null, -1.0);
        space.ContactWPerK = input.ContactWPerK;
        space.ContactK = input.ContactK;
        ClimateResult onAsteroid = ClimateModel.Evaluate(configuration, space);
        Assert.True(onAsteroid.HasSurface);
        Assert.Equal(230.0, onAsteroid.DisplaySurfaceK);

        space.ShelterStatus = ShelterStatus.Maintained;
        ClimateResult shelter = ClimateModel.Evaluate(configuration, space);
        Assert.False(shelter.HasSurface);
        Assert.Equal(0.0, shelter.Sample.ContactWPerK);
    }

    private static ClimateInputs Planet(ThermalConfiguration configuration, string subtypeId, double sunDot)
    {
        ClimateProfile profile = configuration.GetProfile(subtypeId);
        bool hasGround = subtypeId != null;
        double groundK = hasGround ? ClimateModel.SurfaceTemperatureK(profile, sunDot, 0.0, 0.0, 0.0,
            configuration.MaximumWeatherCorrectionK) : ClimateModel.SpaceRadiantK;
        return new ClimateInputs
        {
            AtmosphereSubtypeId = subtypeId,
            GroundSubtypeId = subtypeId,
            HasGroundReference = hasGround,
            GroundK = groundK,
            PlanetRadiation = hasGround
                ? new[] { new RadiativeContribution { ViewFraction = 0.5, TemperatureK = groundK } } : null,
            IncidentSolarWm2 = ClimateModel.SpaceSolarFluxWm2,
            SunRadialDot = sunDot,
            SunVisible = sunDot > 0.0,
            WindFactor = 1.0,
            WeatherSolarTransmission = 1.0,
            MetabolicW = 100.0
        };
    }
}
