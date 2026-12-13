using System;
using System.Linq;
using DonJThermal.Configuration;
using DonJThermal.Core;
using DonJThermal.Networking;
using DonJThermal.Presentation;
using Xunit;

public sealed class VenusVolcanismTests
{
    [Fact]
    public void FixedGroupsCoverBothHemispheresAndKeepTheMaatGps()
    {
        var vents = VenusVolcanism.Vents;
        Assert.Equal(1800, vents.Length);
        Assert.Equal(15, vents.Count(v => v.Tier == 3));
        Assert.Equal(90, vents.Count(v => v.Tier == 2));
        Assert.Equal(255, vents.Count(v => v.Tier == 1));
        Assert.True(vents.Min(v => v.Y) < -0.85 && vents.Max(v => v.Y) > 0.85);
        var maat = VenusReliefs.Sites.Single(v => v.Name == "Maat Mons");
        Assert.True(vents[0].DistanceSquared(maat.X, maat.Y, maat.Z) < 1e-20);
        for (int i = 0; i < vents.Length; i++)
        {
            var v = vents[i];
            Assert.Equal(1, v.X * v.X + v.Y * v.Y + v.Z * v.Z, 10);
            if (i % VenusVolcanism.Stride == 0)
            {
                Assert.Equal(i, VenusVolcanism.Nearest(v.X, v.Y, v.Z, 1, -1, -1));
                int second = VenusVolcanism.Nearest(v.X, v.Y, v.Z, 1, i, -1);
                int third = VenusVolcanism.Nearest(v.X, v.Y, v.Z, 1, i, second);
                Assert.True(third >= 0 && third != i && third != second && second != i);
                int major = VenusVolcanism.Nearest(v.X, v.Y, v.Z, 3, -1, -1);
                Assert.Equal(3, vents[major].Tier);
            }
            else
            {
                var root = vents[i - i % VenusVolcanism.Stride];
                Assert.InRange(60000 * Math.Sqrt(root.DistanceSquared(v.X, v.Y, v.Z)), 16, 62);
            }
        }
    }

    [Fact]
    public void EveryVentIsVisibleThroughoutItsDangerZoneAndCoolsContinuously()
    {
        foreach (var vent in VenusVolcanism.Vents)
        {
            Assert.InRange(vent.Height, 2.5, 90);
            Assert.InRange(vent.HeatRadius, 4, 12);
            Assert.Equal(1, vent.Visibility(vent.HeatRadius));
            Assert.Equal(0, vent.Visibility(vent.Range));
            Assert.InRange(vent.Visibility(vent.Range * 0.9), 0.05, 0.6);
            Assert.Equal(0, vent.Heat(vent.HeatRadius));
            Assert.Equal(0, vent.Heat(100));
            Assert.Equal(0, vent.Heat(double.NaN));
            for (int i = 0; i < 50; i++)
                Assert.True(vent.Heat(i * vent.HeatRadius / 50) > vent.Heat((i + 1) * vent.HeatRadius / 50));
        }
    }

    private static ClimateInputs Atmosphere(double heat)
    {
        return new ClimateInputs
        {
            AtmosphereSubtypeId = VenusReliefs.SubtypeId, AltitudeMeters = 1000, VentHeat = heat,
            AtmosphericDensity = 65.28 / VenusAtmosphere.StandardAirDensityKgM3, MetabolicW = 100,
            IncidentSolarWm2 = 2601, SunVisible = true, SunRadialDot = 1, WindFactor = 1, WeatherSolarTransmission = 1
        };
    }

    [Fact]
    public void HeatChangesEnergyBalanceWithoutChangingPressureOrBypassingTheSuit()
    {
        var config = ThermalConfiguration.CreateDefault();
        var cold = ClimateModel.Evaluate(config, Atmosphere(0));
        var hot = ClimateModel.Evaluate(config, Atmosphere(0.9));
        Assert.True(hot.VolcanicExposure && !cold.VolcanicExposure);
        Assert.Equal(cold.PressurePa, hot.PressurePa);
        Assert.Equal(cold.Sample.AirK + 67.5, hot.Sample.AirK, 8);
        Assert.True(hot.Sample.RadiantK > cold.Sample.RadiantK);
        foreach (var suit in new[] { SuitThermalProfile.Standard, SuitThermalProfile.VenusReinforced })
        {
            var a = ThermalSimulation.Initialize();
            var b = a;
            double normal = 0, exposed = 0;
            for (int i = 0; i < 360; i++)
            {
                var outside = ThermalSimulation.Advance(a, cold.Sample, 0.5, 100000, suit);
                var inside = ThermalSimulation.Advance(b, hot.Sample, 0.5, 100000, suit);
                a = outside.State;
                b = inside.State;
                normal += outside.ElectricalJ;
                exposed += inside.ElectricalJ;
                if (i == 0) Assert.Equal(0, inside.Damage);
            }
            Assert.True(b.ShellK > a.ShellK + 15);
            Assert.True(exposed > normal || b.CoreK > a.CoreK + 0.01);
            Assert.True(exposed > 0);
        }
    }

    [Fact]
    public void MaintainedShelterOtherPlanetsAndInvalidReadingsAreHandled()
    {
        var config = ThermalConfiguration.CreateDefault();
        var input = Atmosphere(1);
        input.ShelterStatus = ShelterStatus.Maintained;
        var shelter = ClimateModel.Evaluate(config, input);
        Assert.False(shelter.VolcanicExposure);
        Assert.True(shelter.Sample.AirK < 310);
        input.ShelterStatus = ShelterStatus.Exterior;
        input.AtmosphereSubtypeId = VenusRelief.SubtypeId;
        var legacy = ClimateModel.Evaluate(config, input);
        Assert.False(legacy.VolcanicExposure);
        Assert.Equal(730.9, legacy.Sample.AirK, 6);
        Assert.Throws<ArgumentException>(() => ClimateModel.Evaluate(config, Atmosphere(double.NaN)));
        Assert.Throws<ArgumentException>(() => ClimateModel.Evaluate(config, Atmosphere(1.1)));
    }

    [Fact]
    public void ServerFlagIsBoundToExteriorVenusAndProducesOnlyOneHudRow()
    {
        var sent = new ThermalSnapshot
        {
            Sequence = 2, CharacterId = 481, CoreK = 310, ShellK = 620, AirK = 805,
            SurfaceK = 850, ExposureK = 808, HasAir = true, IsVenusAtmosphere = true,
            VolcanicExposure = true, PressurePa = 9200000, Regulation = ThermalRegulation.Cooling, HudScale = 1
        };
        ThermalSnapshot data;
        byte[] bytes = sent.Encode();
        Assert.Equal(108, bytes.Length);
        Assert.True(ThermalSnapshot.TryAccept(bytes, true, 481, 1, out data));
        Assert.True(data.VolcanicExposure);
        var hud = new ThermalHudData
        {
            AirK = data.AirK, CoreK = data.CoreK, ShellK = data.ShellK, HasAir = data.HasAir,
            IsVenusAtmosphere = data.IsVenusAtmosphere, PressurePa = data.PressurePa,
            Regulation = data.Regulation, VolcanicExposure = data.VolcanicExposure
        };
        Assert.Contains("Évent actif", ThermalHudFormatter.Format(hud).ShelterNote);
        hud.VolcanicExposure = false;
        Assert.Null(ThermalHudFormatter.Format(hud).ShelterNote);
        bytes[1] |= 64;
        Assert.False(ThermalSnapshot.TryAccept(bytes, true, 481, 1, out data));
        sent.Shelter = ShelterStatus.Indeterminate;
        Assert.False(ThermalSnapshot.TryAccept(sent.Encode(), true, 481, 1, out data));
        sent.Shelter = ShelterStatus.Exterior;
        sent.IsVenusAtmosphere = false;
        sent.PressurePa = 0;
        Assert.False(ThermalSnapshot.TryAccept(sent.Encode(), true, 481, 1, out data));
    }
}
