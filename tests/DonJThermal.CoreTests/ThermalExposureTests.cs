using System;
using DonJThermal.Core;
using Xunit;

public sealed class ThermalExposureTests
{
    [Fact]
    public void VacuumExposureUsesTheSameExternalEnergyBalance()
    {
        var sample = new ThermalSample
        {
            AirK = 3.0,
            SurfaceK = 3.0,
            RadiantK = 3.0,
            SolarWm2 = 1361.0,
            ConvectionWm2K = 0.0,
            ContactWPerK = 0.0
        };

        double equilibriumK =
            ThermalKernel.PassiveEquilibriumK(sample);

        Assert.InRange(equilibriumK, 208.09378, 208.09379);
        Assert.InRange(
            Math.Abs(ThermalKernel.ExternalPowerW(
                equilibriumK, sample)),
            0.0, 1e-6);

        sample.AirK = 1100.0;

        Assert.Equal(
            equilibriumK,
            ThermalKernel.PassiveEquilibriumK(sample),
            10);

        sample.SolarWm2 = 0.0;

        Assert.Equal(
            3.0,
            ThermalKernel.PassiveEquilibriumK(sample),
            10);
    }

    [Fact]
    public void SunCanPushTheExposureAboveTheSimulationTemperatureRange()
    {
        ThermalSample sample = Vacuum();
        sample.RadiantK = 1200.0;
        sample.SolarWm2 = 20000.0;

        double equilibriumK = ThermalKernel.PassiveEquilibriumK(sample);

        Assert.InRange(equilibriumK, 1203.96690, 1203.96691);
        Assert.InRange(Math.Abs(ThermalKernel.ExternalPowerW(equilibriumK, sample)), 0.0, 1e-6);
    }

    [Fact]
    public void EffectiveContactTemperatureContributesToEquilibriumAndActualHeatFlow()
    {
        var sample = new ThermalSample
        {
            AirK = 280.0,
            SurfaceK = 100.0,
            ContactK = 330.0,
            RadiantK = 290.0,
            SolarWm2 = 200.0,
            ConvectionWm2K = 1.0,
            ContactWPerK = 3.0
        };

        double equilibriumK = ThermalKernel.PassiveEquilibriumK(sample);
        Assert.InRange(equilibriumK, 290.0, 330.0);
        Assert.InRange(Math.Abs(ThermalKernel.ExternalPowerW(equilibriumK, sample)), 0.0, 1e-6);

        var state = new ThermalState { CoreK = 310.15, ShellK = 300.0 };
        ThermalStep result = ThermalKernel.Advance(state, sample, 0.25, 0.0);
        Assert.Equal(ThermalKernel.ExternalPowerW(state.ShellK, sample) * 0.25, result.NetExternalJ, 10);

        sample.SurfaceK = 400.0;
        sample.MetabolicW = 100.0;
        Assert.Equal(equilibriumK, ThermalKernel.PassiveEquilibriumK(sample), 10);

        sample.ContactWPerK = 0.0;
        Assert.True(ThermalKernel.PassiveEquilibriumK(sample) < equilibriumK);
    }

    [Fact]
    public void AContactTemperatureIsRequiredOnlyWhenTouchingASurface()
    {
        ThermalSample sample = Vacuum();
        Assert.Equal(3.0, ThermalKernel.PassiveEquilibriumK(sample), 10);

        sample.ContactWPerK = 3.0;
        Assert.Equal("ContactK", Assert.Throws<ArgumentException>(() =>
            ThermalKernel.PassiveEquilibriumK(sample)).ParamName);

        sample.ContactK = double.NaN;
        Assert.Equal("ContactK", Assert.Throws<ArgumentException>(() =>
            ThermalKernel.Advance(ThermalSimulation.Initialize(), sample, 0.25, 0.0)).ParamName);
    }

    [Fact]
    public void RadiationNormalizesOverlappingPlanetsAndLeavesRoomForNearbyWalls()
    {
        var planets = new[]
        {
            new RadiativeContribution { ViewFraction = 0.5, TemperatureK = 100.0 },
            new RadiativeContribution { ViewFraction = 0.5, TemperatureK = 200.0 },
            new RadiativeContribution { ViewFraction = 0.5, TemperatureK = 300.0 }
        };

        double planetaryK4 = (Math.Pow(100.0, 4) + Math.Pow(200.0, 4) + Math.Pow(300.0, 4)) / 3.0;
        double expectedK4 = 0.75 * planetaryK4 + 0.25 * Math.Pow(400.0, 4);

        Assert.Equal(Math.Pow(expectedK4, 0.25),
            RadiativeEnvironment.ComposeTemperatureK(planets, 3.0, 0.25, 400.0), 10);
    }

    private static ThermalSample Vacuum()
    {
        return new ThermalSample { AirK = 3.0, SurfaceK = 3.0, RadiantK = 3.0 };
    }
}
