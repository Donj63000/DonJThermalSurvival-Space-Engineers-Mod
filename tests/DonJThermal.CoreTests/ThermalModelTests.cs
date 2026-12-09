using System;
using DonJThermal.Core;
using Xunit;

public sealed class ThermalModelTests
{
    [Fact]
    public void VacuumIgnoresThePlaceholderAirTemperature()
    {
        ThermalState initial = ThermalSimulation.Initialize();
        var sample = Ambient(190.0);
        sample.ConvectionWm2K = 0.0;
        ThermalStep before = ThermalKernel.Advance(initial, sample, 0.25, 0.0);
        sample.AirK = 1100.0;
        ThermalStep after = ThermalKernel.Advance(initial, sample, 0.25, 0.0);

        Assert.Equal(before.State.CoreK, after.State.CoreK);
        Assert.Equal(before.State.ShellK, after.State.ShellK);
        Assert.Equal(before.NetExternalJ, after.NetExternalJ);
    }

    [Theory]
    [InlineData(125.0, true)]
    [InlineData(400.0, false)]
    public void EmptyBatteryStopsRegulationButMaintainsPassiveHeatExchange(double shellK, bool heating)
    {
        var before = new ThermalState { CoreK = 310.15, ShellK = shellK };
        ThermalSample sample = Ambient(293.15);
        ThermalInterval passive = ThermalSimulation.Advance(before, sample, 0.5, 0.0);
        ThermalInterval regulated = ThermalSimulation.Advance(before, sample, 0.5, 1000.0);

        Assert.Equal(0.0, passive.ElectricalJ);
        Assert.False(passive.HeatingActive);
        Assert.False(passive.CoolingActive);
        Assert.NotEqual(before.CoreK, passive.State.CoreK);
        Assert.NotEqual(before.ShellK, passive.State.ShellK);
        Assert.True(regulated.ElectricalJ > 0);
        Assert.Equal(heating, regulated.HeatingActive);
        Assert.Equal(!heating, regulated.CoolingActive);
        Assert.Equal(heating, regulated.State.CoreK > passive.State.CoreK);
    }

    [Theory]
    [InlineData(125.0, 0.01)]
    [InlineData(400.0, 0.01)]
    [InlineData(125.0, 53.0)]
    [InlineData(400.0, 53.0)]
    public void RegulationSharesOneBatteryBudgetAcrossBothSubsteps(double shellK, double budget)
    {
        var before = new ThermalState { CoreK = 310.15, ShellK = shellK };
        ThermalInterval result = ThermalSimulation.Advance(before, Ambient(293.15), 0.5, budget);

        Assert.InRange(result.ElectricalJ, budget - 1e-10, budget);
        double stored = ThermalKernel.CoreCapacity * (result.State.CoreK - before.CoreK)
            + ThermalKernel.ShellCapacity * (result.State.ShellK - before.ShellK);
        Assert.InRange(Math.Abs(stored - result.NetExternalJ), 0.0, 1e-6);
    }

    [Fact]
    public void DirectSunChangesTheInitialEnergyOnlyByTheAbsorbedPower()
    {
        ThermalState before = ThermalSimulation.Initialize();
        ThermalSample sample = Ambient(190.0);
        ThermalStep shade = ThermalKernel.Advance(before, sample, 0.25, 0.0);
        sample.SolarWm2 = 1361.0;
        ThermalStep sun = ThermalKernel.Advance(before, sample, 0.25, 0.0);

        Assert.Equal(1361.0 * 0.25 * 0.45 * 0.25, sun.NetExternalJ - shade.NetExternalJ, 10);
        Assert.Equal(shade.State.CoreK, sun.State.CoreK);
        Assert.True(sun.State.ShellK > shade.State.ShellK);
    }

    [Fact]
    public void ColdExposureAndShelterChangeBodyTemperatureProgressively()
    {
        var before = new ThermalState { CoreK = 306.15, ShellK = 190.0 };
        ThermalSample cold = Ambient(180.0);
        ThermalInterval outdoors = ThermalSimulation.Advance(before, cold, 0.5, 0.0);
        ThermalSample indoors = Ambient(293.15);
        ThermalInterval reentry = ThermalSimulation.Advance(outdoors.State, indoors, 0.5, 0.0);
        ThermalState restored = reentry.State;
        for (int i = 0; i < 7200; i++)
            restored = ThermalSimulation.Advance(restored, indoors, 0.5, 360000.0).State;

        Assert.InRange(outdoors.State.CoreK, before.CoreK - 0.01, before.CoreK);
        Assert.InRange(reentry.State.CoreK, outdoors.State.CoreK - 0.01, outdoors.State.CoreK + 0.01);
        Assert.True(reentry.State.ShellK > outdoors.State.ShellK);
        Assert.True(restored.CoreK > reentry.State.CoreK);
        Assert.Equal(0.0, ThermalInjury.DamagePerSecond(restored.CoreK));
    }

    [Theory]
    [InlineData(double.NaN)]
    [InlineData(double.PositiveInfinity)]
    [InlineData(double.NegativeInfinity)]
    [InlineData(-1.0)]
    [InlineData(1201.0)]
    public void InvalidTemperaturesAreRejected(double invalidTemperature)
    {
        ThermalState before = ThermalSimulation.Initialize();
        var sample = Ambient(293.15);
        sample.AirK = invalidTemperature;

        var error = Assert.Throws<ArgumentException>(
            () => ThermalKernel.Advance(before, sample, 0.25, 100.0));
        Assert.Equal("AirK", error.ParamName);
    }

    [Theory]
    [InlineData(0.0, 100.0, "dt")]
    [InlineData(0.5, 100.0, "dt")]
    [InlineData(0.25, -0.01, "ElectricalJ")]
    [InlineData(0.25, double.NaN, "ElectricalJ")]
    public void InvalidStepOrBatteryBudgetIsRejected(double seconds, double availableJ, string argument)
    {
        var error = Assert.Throws<ArgumentException>(() => ThermalKernel.Advance(
            ThermalSimulation.Initialize(), Ambient(293.15), seconds, availableJ));
        Assert.Equal(argument, error.ParamName);
    }

    [Theory]
    [InlineData(160.0, 0.0, 0.0, 0.0)]
    [InlineData(190.0, 0.5, 0.0, 360000.0)]
    [InlineData(320.0, 5.0, 1361.0, 360000.0)]
    public void QuarterAndEighthSecondIntegrationsConvergeOverOneHour(
        double ambientK, double convection, double solarWm2, double batteryJ)
    {
        ThermalSample sample = Ambient(ambientK);
        sample.ConvectionWm2K = convection;
        sample.SolarWm2 = solarWm2;

        ThermalState coarser = SimulateHour(sample, batteryJ, 0.25);
        ThermalState finer = SimulateHour(sample, batteryJ, 0.125);

        Assert.InRange(Math.Abs(coarser.CoreK - finer.CoreK), 0.0, 0.02);
        Assert.InRange(Math.Abs(coarser.ShellK - finer.ShellK), 0.0, 0.02);
    }

    [Theory]
    [InlineData(37.0, 0.0)]
    [InlineData(35.0, 0.0)]
    [InlineData(39.0, 0.0)]
    [InlineData(34.0, 0.25)]
    [InlineData(40.0, 0.25)]
    [InlineData(20.0, 2.0)]
    [InlineData(55.0, 2.0)]
    public void DamageStartsOutsideSafeThresholdsAndCaps(double coreC, double damagePerSecond)
    {
        Assert.Equal(damagePerSecond, ThermalInjury.DamagePerSecond(ClimateModel.ToKelvin(coreC)), 10);
    }

    [Fact]
    public void DamageAccumulatesOnlyOverTheSimulationInterval()
    {
        var body = new ThermalState { CoreK = 307.15, ShellK = 307.15 };
        ThermalSample noExchange = Ambient(307.15);
        noExchange.MetabolicW = 0.0;

        ThermalInterval result = ThermalSimulation.Advance(body, noExchange, 0.5, 0.0);

        Assert.Equal(0.125, result.Damage, 10);
        Assert.Throws<ArgumentException>(
            () => ThermalSimulation.Advance(body, noExchange, 120.0, 0.0));
    }

    private static ThermalSample Ambient(double k)
    {
        return new ThermalSample
        {
            AirK = k,
            SurfaceK = k,
            RadiantK = k,
            ConvectionWm2K = 5.0,
            MetabolicW = 100.0
        };
    }

    private static ThermalState SimulateHour(ThermalSample sample, double remainingJ, double dt)
    {
        ThermalState state = ThermalSimulation.Initialize();
        int steps = (int)(3600.0 / dt);
        for (int i = 0; i < steps; i++)
        {
            ThermalStep result = ThermalKernel.Advance(state, sample, dt, remainingJ);
            state = result.State;
            remainingJ = Math.Max(0.0, remainingJ - result.ElectricalJ);
        }

        return state;
    }
}
