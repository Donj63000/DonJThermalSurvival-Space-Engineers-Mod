using System;
using DonJThermal.Core;
using DonJThermal.Integration;
using Xunit;

public sealed class SuitChangeTests
{
    [Theory]
    [InlineData(700.0, 293.15)]
    [InlineData(180.0, 298.15)]
    [InlineData(400.0, 310.15)]
    public void ChangingModelInVerifiedShelterReplacesOnlyTheSuit(double shellK, double roomK)
    {
        var tracker = new SuitChangeTracker();
        var state = new ThermalState { CoreK = 314.15, ShellK = shellK };
        state = tracker.Observe("OriginalSuit", true, roomK, state);
        state = tracker.Observe("ReplacementSuit", true, roomK, state);

        Assert.Equal(roomK, state.ShellK);
        Assert.Equal(314.15, state.CoreK);
        ThermalInterval next = ThermalSimulation.Advance(state, IndoorSample(roomK), 0.5, 0.0);
        Assert.True(next.State.CoreK > 312.15);
        Assert.True(next.Damage > 0.0);
        Assert.Equal(0.0, next.ElectricalJ);
    }

    [Fact]
    public void FirstObservationAndUnchangedModelDoNotCoolTheSuit()
    {
        var tracker = new SuitChangeTracker();
        var state = HotState();

        state = tracker.Observe("OriginalSuit", true, 293.15, state);
        Assert.Equal(700.0, state.ShellK);
        state = ThermalSimulation.Advance(state, IndoorSample(293.15), 0.5, 0.0).State;
        double passivelyCooled = state.ShellK;
        state = tracker.Observe("OriginalSuit", true, 293.15, state);

        Assert.InRange(passivelyCooled, 293.150001, 699.999999);
        Assert.Equal(passivelyCooled, state.ShellK);
    }

    [Fact]
    public void EachActualChangeIsAppliedOnceWithoutClampingSubsequentHeating()
    {
        var tracker = new SuitChangeTracker();
        var state = tracker.Observe("OriginalSuit", true, 293.15, HotState());
        state = tracker.Observe("ReplacementSuit", true, 293.15, state);
        Assert.Equal(293.15, state.ShellK);

        state.ShellK = 350.0;
        state = tracker.Observe("ReplacementSuit", true, 293.15, state);
        Assert.Equal(350.0, state.ShellK);
        state = tracker.Observe("OriginalSuit", true, 293.15, state);
        Assert.Equal(293.15, state.ShellK);
    }

    [Fact]
    public void OutdoorChangeIsConsumedAndCannotTriggerWhenEnteringShelter()
    {
        var tracker = new SuitChangeTracker();
        var state = tracker.Observe("OriginalSuit", false, 737.15, HotState());
        state = tracker.Observe("ReplacementSuit", false, 737.15, state);
        Assert.Equal(700.0, state.ShellK);
        state = tracker.Observe("ReplacementSuit", true, 293.15, state);
        state = tracker.Observe("ReplacementSuit", true, 293.15, state);

        Assert.Equal(700.0, state.ShellK);
    }

    [Theory]
    [InlineData(false, true)]
    [InlineData(true, false)]
    [InlineData(false, false)]
    public void UnverifiedOrCrossingShelterObservationsDoNotPermitReplacement(bool beforeInside, bool afterInside)
    {
        var tracker = new SuitChangeTracker();
        var state = tracker.Observe("OriginalSuit", beforeInside, 293.15, HotState());
        state = tracker.Observe("ReplacementSuit", afterInside, 293.15, state);
        state = tracker.Observe("ReplacementSuit", true, 293.15, state);

        Assert.Equal(700.0, state.ShellK);
        Assert.Equal(314.15, state.CoreK);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    public void MissingDefinitionBreaksObservationContinuity(string unavailableModel)
    {
        var tracker = new SuitChangeTracker();
        var state = tracker.Observe("OriginalSuit", true, 293.15, HotState());
        state = tracker.Observe(unavailableModel, true, 293.15, state);
        state = tracker.Observe("ReplacementSuit", true, 293.15, state);

        Assert.Equal(700.0, state.ShellK);
    }

    [Fact]
    public void SamplingFailureStartsANewBaselineInsteadOfDeferringAChange()
    {
        var tracker = new SuitChangeTracker();
        var state = tracker.Observe("OriginalSuit", true, 293.15, HotState());
        tracker.Forget();
        state = tracker.Observe("ReplacementSuit", true, 293.15, state);

        Assert.Equal(700.0, state.ShellK);
    }

    [Fact]
    public void ReloadOrReconnectRestoresTemperaturesWithoutTreatingCurrentModelAsNew()
    {
        var saved = new ThermalPlayerData { IdentityId = 12, CharacterId = 44, CoreK = 314.15, ShellK = 700.0 };
        ThermalState state;
        Assert.True(saved.TryRestore(44, out state));
        state = new SuitChangeTracker().Observe("CurrentSuit", true, 293.15, state);

        Assert.Equal(700.0, state.ShellK);
        Assert.Equal(314.15, state.CoreK);
    }

    [Fact]
    public void RespawnCannotRestoreThePreviousBodyOrTriggerASuitChange()
    {
        var saved = new ThermalPlayerData { IdentityId = 12, CharacterId = 44, CoreK = 314.15, ShellK = 700.0 };
        ThermalState state;
        Assert.False(saved.TryRestore(45, out state));
        state = new SuitChangeTracker().Observe("DifferentSuit", true, 320.0, ThermalSimulation.Initialize());

        Assert.Equal(293.15, state.ShellK);
        Assert.Equal(310.15, state.CoreK);
    }

    [Fact]
    public void PlayersHaveIndependentSuitObservations()
    {
        var first = new SuitChangeTracker();
        var second = new SuitChangeTracker();
        var firstState = first.Observe("OriginalSuit", true, 293.15, HotState());
        var secondState = second.Observe("ReplacementSuit", true, 293.15, HotState());
        firstState = first.Observe("ReplacementSuit", true, 293.15, firstState);
        secondState = second.Observe("ReplacementSuit", true, 293.15, secondState);

        Assert.Equal(293.15, firstState.ShellK);
        Assert.Equal(700.0, secondState.ShellK);
    }

    [Theory]
    [InlineData(double.NaN)]
    [InlineData(double.PositiveInfinity)]
    [InlineData(double.NegativeInfinity)]
    [InlineData(0.0)]
    [InlineData(1200.01)]
    public void InvalidAmbientTemperatureCannotEnterTheThermalState(double ambientK)
    {
        var tracker = new SuitChangeTracker();
        var state = tracker.Observe("OriginalSuit", true, 293.15, HotState());

        Assert.Throws<ArgumentException>(() => tracker.Observe("ReplacementSuit", true, ambientK, state));
        Assert.Equal(700.0, state.ShellK);
        Assert.Equal(314.15, state.CoreK);
    }

    private static ThermalState HotState()
    {
        return new ThermalState { CoreK = 314.15, ShellK = 700.0 };
    }

    private static ThermalSample IndoorSample(double roomK)
    {
        return new ThermalSample
        {
            AirK = roomK,
            SurfaceK = roomK,
            RadiantK = roomK,
            ConvectionWm2K = 5.0,
            MetabolicW = 100.0
        };
    }
}
