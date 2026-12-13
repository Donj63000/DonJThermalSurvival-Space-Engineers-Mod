using DonJThermal.ISS;
using Xunit;

public sealed class IssEvaTests
{
    [Fact]
    public void LowSuitOxygenBlocksDepartureButAllowsEmergencyReturn()
    {
        Assert.False(IssEva.SuitReady(true, false, .05f));
        Assert.True(IssEva.SuitReady(true, true, .01f));
        Assert.False(IssEva.SuitReady(false, true, 1));
    }

    [Fact]
    public void InteriorRequiresBothRoomsAndSealedOuterHatch()
    {
        Assert.True(IssEva.OpenInside(true, true, 1, .99f));
        Assert.False(IssEva.OpenInside(false, true, 1, 1));
        Assert.False(IssEva.OpenInside(true, false, 1, 1));
        Assert.False(IssEva.OpenInside(true, true, 1, .98f));
        Assert.False(IssEva.OpenInside(true, true, .98f, 1));
    }

    [Fact]
    public void VacuumOnlyWithPositiveIsolationAndVentConfirmation()
    {
        Assert.True(IssEva.OpenOutside(true, true, true, .001f));
        Assert.False(IssEva.OpenOutside(false, true, true, 0));
        Assert.False(IssEva.OpenOutside(true, false, true, 0));
        Assert.False(IssEva.OpenOutside(true, true, false, 0));
        Assert.False(IssEva.OpenOutside(true, true, true, .002f));
        Assert.False(IssEva.OpenOutside(true, true, true, float.NaN));
    }

    [Fact]
    public void OnlyOnePresentPlayerCanCommandAnEmptyPassage()
    {
        Assert.True(IssEva.MayReserve(0, 2, true, false, false, false));
        Assert.True(IssEva.MayReserve(2, 2, false, true, false, false));
        Assert.False(IssEva.MayReserve(1, 2, false, true, false, false));
        Assert.False(IssEva.MayReserve(2, 2, true, false, true, false));
        Assert.False(IssEva.MayReserve(2, 2, true, false, false, true));
        Assert.False(IssEva.MayReserve(2, 2, false, false, false, false));
    }

    [Fact]
    public void InterruptedCycleReturnsToAir()
    {
        Assert.False(IssEva.Recover(true, false, 179));
        Assert.True(IssEva.Recover(false, false, 1));
        Assert.True(IssEva.Recover(true, true, 1));
        Assert.True(IssEva.Recover(true, false, 180));
    }
}
