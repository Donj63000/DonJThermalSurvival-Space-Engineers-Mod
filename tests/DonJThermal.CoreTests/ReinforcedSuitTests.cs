using System;
using System.IO;
using System.Xml.Serialization;
using DonJThermal.Core;
using DonJThermal.Integration;
using Xunit;

public sealed class ReinforcedSuitTests
{
    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("Default_Astronaut")]
    [InlineData("Default_Astronaut_Female")]
    [InlineData("DonJVenusReinforcedSuitOther")]
    [InlineData("donjvenusreinforcedsuit")]
    public void ReinforcementRequiresTheExactCharacterDefinition(string subtype)
    {
        Assert.Same(SuitThermalProfile.Standard, SuitThermalProfile.ForCharacter(subtype));
        Assert.Same(SuitThermalProfile.VenusReinforced,
            SuitThermalProfile.ForCharacter("DonJVenusReinforcedSuit"));
    }

    [Theory]
    [InlineData(0.0, 100.0, 293.15)]
    [InlineData(0.0, 250.0, 293.15)]
    [InlineData(0.0, 100.0, 745.0)]
    [InlineData(0.0, 250.0, 745.0)]
    [InlineData(-3000.0, 100.0, 293.15)]
    [InlineData(-3000.0, 250.0, 293.15)]
    [InlineData(-3000.0, 100.0, 770.0)]
    [InlineData(-3000.0, 250.0, 770.0)]
    public void PoweredVenusExposureHoldsCoreTemperatureForThirtyMinutes(
        double altitudeM, double metabolicW, double initialShellK)
    {
        SuitThermalProfile suit = SuitThermalProfile.VenusReinforced;
        ThermalSample sample = VenusSample(altitudeM, metabolicW);
        ThermalState state = ThermalSimulation.Initialize();
        state.ShellK = initialShellK;
        double remainingJ = 800.0 * 3600.0;
        double totalDamage = 0.0;

        for (int step = 0; step < 3600; step++)
        {
            ThermalInterval result = ThermalSimulation.Advance(state, sample, 0.5, remainingJ, suit);
            remainingJ -= result.ElectricalJ;
            totalDamage += result.Damage;
            state = result.State;
            Assert.InRange(state.CoreK, 310.149999, 310.150001);
            Assert.InRange(result.ElectricalJ, 0.0, suit.MaximumElectricalPowerW * 0.5);
        }

        Assert.True(remainingJ > 100.0 * 3600.0);
        Assert.Equal(0.0, totalDamage);
        Assert.True(state.ShellK > sample.AirK);
    }

    [Fact]
    public void HotExteriorRemainsHotWhileTheOccupiedSuitStaysRegulated()
    {
        ThermalSample sample = VenusSample(0.0, 250.0);
        var state = new ThermalState { CoreK = 310.15, ShellK = 745.0 };
        ThermalInterval result = ThermalSimulation.Advance(state, sample, 0.5, 800.0 * 3600.0,
            SuitThermalProfile.VenusReinforced);

        Assert.Equal(state.CoreK, result.State.CoreK);
        Assert.True(result.State.ShellK > 740.0);
        Assert.True(result.CoolingActive);
        Assert.True(result.ElectricalJ > 400.0);
        Assert.Equal(0.0, result.Damage);
    }

    [Fact]
    public void EquippingTheReinforcedSuitIndoorsDoesNotResetBodyHeat()
    {
        var tracker = new SuitChangeTracker();
        var state = new ThermalState { CoreK = 314.15, ShellK = 745.0 };
        state = tracker.Observe("Default_Astronaut", true, 293.15, state);
        state = tracker.Observe(SuitThermalProfile.VenusSubtypeId, true, 293.15, state);
        double charge = SuitEnergyCapacity.TransferCharge(1.0, 1.0, 8.0);
        Assert.Equal(314.15, state.CoreK);
        Assert.Equal(293.15, state.ShellK);
        Assert.Equal(0.125, charge);

        var sample = new ThermalSample
        {
            AirK = 293.15,
            SurfaceK = 293.15,
            RadiantK = 293.15,
            ConvectionWm2K = 8.0,
            MetabolicW = 100.0
        };
        ThermalInterval result = ThermalSimulation.Advance(state, sample, 0.5,
            charge * 800.0 * 3600.0, SuitThermalProfile.VenusReinforced);
        Assert.InRange(result.State.CoreK, 314.14, 314.15);
        Assert.True(result.Damage > 0.0);
        Assert.True(result.ElectricalJ > 0.0);
    }

    [Fact]
    public void UnpoweredReinforcedSuitEventuallyOverheatsWithoutClampingTheBody()
    {
        ThermalSample sample = VenusSample(0.0, 250.0);
        ThermalState state = ThermalSimulation.Initialize();
        double damage = 0.0;
        for (int step = 0; step < 7200; step++)
        {
            ThermalInterval result = ThermalSimulation.Advance(state, sample, 0.5, 0.0,
                SuitThermalProfile.VenusReinforced);
            state = result.State;
            damage += result.Damage;
            Assert.Equal(0.0, result.ElectricalJ);
        }
        Assert.True(state.CoreK > 313.15);
        Assert.True(damage > 0.0);
    }

    [Fact]
    public void StandardSuitStillOverheatsUnderVenusConditions()
    {
        ThermalSample sample = VenusSample(0.0, 100.0);
        ThermalState state = ThermalSimulation.Initialize();
        double remainingJ = 100.0 * 3600.0;
        for (int step = 0; step < 3600; step++)
        {
            ThermalInterval result = ThermalSimulation.Advance(state, sample, 0.5, remainingJ);
            state = result.State;
            remainingJ -= result.ElectricalJ;
        }
        Assert.True(state.CoreK > 313.15);
    }

    [Theory]
    [InlineData(0.0)]
    [InlineData(0.001)]
    [InlineData(1.0)]
    [InlineData(1000.0)]
    public void RefrigerationConservesHeatAndHonorsElectricalBudget(double availableJ)
    {
        SuitThermalProfile suit = SuitThermalProfile.VenusReinforced;
        var state = new ThermalState { CoreK = 311.15, ShellK = 750.0 };
        ThermalStep step = ThermalKernel.Advance(state, VenusSample(0.0, 250.0), 0.25, availableJ, suit);
        double storedJ = ThermalKernel.CoreCapacity * (step.State.CoreK - state.CoreK)
            + suit.ShellCapacityJPerK * (step.State.ShellK - state.ShellK);

        Assert.InRange(Math.Abs(storedJ - step.NetExternalJ), 0.0, 3e-8);
        Assert.InRange(step.ElectricalJ, 0.0, Math.Min(availableJ, suit.MaximumElectricalPowerW * 0.25));
    }

    [Fact]
    public void RefrigerationPaysForTheCarnotTemperatureLift()
    {
        SuitThermalProfile suit = SuitThermalProfile.VenusReinforced;
        var state = new ThermalState { CoreK = 310.15, ShellK = 750.0 };
        ThermalSample sample = VenusSample(0.0, 250.0);
        ThermalStep result = ThermalKernel.Advance(state, sample, 0.25, 1000.0, suit);
        double heatLoadW = sample.MetabolicW + suit.ConductanceWPerK * (state.ShellK - state.CoreK);
        double carnotCop = state.CoreK / (state.ShellK - state.CoreK);
        double electricalW = result.ElectricalJ / 0.25;

        Assert.True(electricalW > heatLoadW / carnotCop);
        Assert.Equal(heatLoadW / (0.4 * carnotCop), electricalW, 8);
        Assert.Equal(state.CoreK, result.State.CoreK);
    }

    [Fact]
    public void PassiveEquilibriumUsesTheActualSuitOptics()
    {
        var sample = new ThermalSample
        {
            AirK = 3.0,
            SurfaceK = 3.0,
            RadiantK = 3.0,
            SolarWm2 = 2601.3
        };
        double reinforcedK = ThermalKernel.PassiveEquilibriumK(sample, SuitThermalProfile.VenusReinforced);
        double ordinaryK = ThermalKernel.PassiveEquilibriumK(sample);
        Assert.True(reinforcedK < ordinaryK);
        Assert.InRange(Math.Abs(ThermalKernel.ExternalPowerW(reinforcedK, sample,
            SuitThermalProfile.VenusReinforced)), 0.0, 1e-8);
    }

    [Fact]
    public void HeavyWalkingRaisesWorkloadWithoutChangingOtherSuits()
    {
        Assert.Equal(250.0, SuitThermalProfile.VenusReinforced.MetabolicPowerW(100.0, true));
        Assert.Equal(100.0, SuitThermalProfile.VenusReinforced.MetabolicPowerW(100.0, false));
        Assert.Equal(500.0, SuitThermalProfile.VenusReinforced.MetabolicPowerW(500.0, true));
        Assert.Equal(100.0, SuitThermalProfile.Standard.MetabolicPowerW(100.0, true));
    }

    [Fact]
    public void ChangingCapacityDoesNotCreateEnergyOrRefillAnEmptyBattery()
    {
        double fraction = SuitEnergyCapacity.TransferCharge(1.0, 1.0, 8.0);
        Assert.Equal(0.125, fraction);
        for (int cycle = 0; cycle < 1000; cycle++)
        {
            fraction = SuitEnergyCapacity.TransferCharge(fraction, 8.0, 1.0);
            fraction = SuitEnergyCapacity.TransferCharge(fraction, 1.0, 8.0);
        }
        Assert.Equal(0.125, fraction);
        Assert.Equal(0.0, SuitEnergyCapacity.TransferCharge(0.0, 1.0, 8.0));
        Assert.Equal(0.0, SuitEnergyCapacity.TransferCharge(0.0, 8.0, 1.0));
        Assert.Equal(1.0, SuitEnergyCapacity.TransferCharge(0.8, 8.0, 1.0));
    }

    [Fact]
    public void LegacyStateMigratesWithoutInventingAChargedReinforcedPack()
    {
        var state = new ThermalWorldData
        {
            Schema = 1,
            Generation = 9
        };
        state.Players.Add(new ThermalPlayerData
        {
            IdentityId = 12,
            CharacterId = 44,
            CoreK = 315.0,
            ShellK = 700.0
        });
        Assert.True(state.TryMigrateToCurrent());
        Assert.True(state.IsValid());
        Assert.Equal(2, state.Schema);
        Assert.Equal(315.0, state.Players[0].CoreK);
        Assert.Equal(700.0, state.Players[0].ShellK);
        Assert.Equal(1.0, state.Players[0].SuitEnergyCapacityMultiplier);
        Assert.Equal(0.125, SuitEnergyCapacity.TransferCharge(1.0,
            state.Players[0].SuitEnergyCapacityMultiplier, 8.0));
    }

    [Fact]
    public void SavedCapacitySurvivesXmlAndReconnectAndIsNotRestoredOntoAnotherBody()
    {
        var serializer = new XmlSerializer(typeof(ThermalWorldData));
        var saved = new ThermalWorldData { Schema = ThermalWorldData.CurrentSchema, Generation = 3 };
        saved.Players.Add(new ThermalPlayerData
        {
            IdentityId = 12,
            CharacterId = 44,
            CoreK = 314.15,
            ShellK = 700.0,
            SuitEnergyCapacityMultiplier = 8.0
        });
        string xml;
        using (var writer = new StringWriter())
        {
            serializer.Serialize(writer, saved);
            xml = writer.ToString();
        }
        ThermalWorldData restored;
        using (var reader = new StringReader(xml))
            restored = (ThermalWorldData)serializer.Deserialize(reader);
        Assert.True(restored.TryMigrateToCurrent());
        Assert.True(restored.IsValid());
        ThermalState state;
        double capacity;
        Assert.True(restored.Players[0].TryRestore(44, out state, out capacity));
        Assert.Equal(8.0, capacity);
        Assert.Equal(314.15, state.CoreK);
        Assert.Equal(700.0, state.ShellK);
        Assert.Equal(0.05, SuitEnergyCapacity.TransferCharge(0.05, capacity, 8.0));
        Assert.False(restored.Players[0].TryRestore(45, out state, out capacity));
        Assert.Equal(0.0, capacity);
    }

    [Theory]
    [InlineData(double.NaN)]
    [InlineData(double.PositiveInfinity)]
    [InlineData(0.0)]
    [InlineData(2.0)]
    [InlineData(8.00001)]
    public void CorruptCapacityCannotPassSaveValidationOrBecomeBatteryEnergy(double multiplier)
    {
        var state = new ThermalWorldData { Schema = ThermalWorldData.CurrentSchema, Generation = 1 };
        state.Players.Add(new ThermalPlayerData
        {
            IdentityId = 12,
            CharacterId = 44,
            CoreK = 310.15,
            ShellK = 293.15,
            SuitEnergyCapacityMultiplier = multiplier
        });
        Assert.False(state.IsValid());
        Assert.Throws<ArgumentException>(() => SuitEnergyCapacity.TransferCharge(0.5, multiplier, 8.0));
    }

    [Fact]
    public void MissingProfileAndUnsupportedSchemasFailExplicitly()
    {
        ThermalSample sample = VenusSample(0.0, 100.0);
        Assert.Throws<ArgumentNullException>(() => ThermalSimulation.Advance(
            ThermalSimulation.Initialize(), sample, 0.5, 0.0, null));
        Assert.Throws<ArgumentNullException>(() => ThermalKernel.PassiveEquilibriumK(sample, null));
        Assert.False(new ThermalWorldData { Schema = 0 }.TryMigrateToCurrent());
        Assert.False(new ThermalWorldData { Schema = 3 }.TryMigrateToCurrent());
    }

    private static ThermalSample VenusSample(double altitudeM, double metabolicW)
    {
        double temperatureK = VenusAtmosphere.Evaluate(altitudeM).TemperatureK;
        return new ThermalSample
        {
            AirK = temperatureK,
            SurfaceK = temperatureK,
            RadiantK = temperatureK,
            ContactK = temperatureK,
            ContactWPerK = 3.0,
            ConvectionWm2K = 40.0,
            SolarWm2 = 2601.3 * 0.025,
            MetabolicW = metabolicW
        };
    }
}
