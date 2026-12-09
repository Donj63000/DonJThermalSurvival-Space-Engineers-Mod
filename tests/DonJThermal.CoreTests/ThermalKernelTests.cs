using System;
using DonJThermal.Core;
using Xunit;

public sealed class ThermalKernelTests
{
    [Fact]
    public void CoolingPreservesTotalEnergy()
    {
        var before = new ThermalState
        {
            CoreK = 310.15,
            ShellK = 293.15
        };

        var environment = new ThermalSample
        {
            AirK = 293.15,
            SurfaceK = 293.15,
            RadiantK = 293.15,
            MetabolicW = 100.0
        };

        ThermalStep result =
            ThermalKernel.Advance(before, environment, 0.25, 1000.0);

        double storedEnergy =
            ThermalKernel.CoreCapacity *
                (result.State.CoreK - before.CoreK)
            + ThermalKernel.ShellCapacity *
                (result.State.ShellK - before.ShellK);

        Assert.InRange(
            Math.Abs(storedEnergy - result.NetExternalJ),
            0.0,
            1e-6);

        Assert.InRange(result.ElectricalJ, 0.0, 1000.0);
    }
}
