using DonJThermal.ISS;
using Xunit;

public sealed class IssDeploymentTests
{
    [Theory]
    [InlineData("Monde vide - Venus Venera - ISS", "144115188075855873", 144115188075855873L)]
    [InlineData("Monde vide - Venus Venera", "123", 0L)]
    [InlineData("Monde vide - Venus Venera - ISS 2", "123", 0L)]
    [InlineData("Monde vide - Venus Venera - ISS", "Val", 0L)]
    [InlineData("Monde vide - Venus Venera - ISS", "-1", 0L)]
    [InlineData("Monde vide - Venus Venera - ISS", "0", 0L)]
    [InlineData("Monde vide - Venus Venera - ISS", null, 0L)]
    public void OnlyThePreparedCopyAcceptsAnIdentity(string world, string trigger, long expected)
    {
        Assert.Equal(expected, IssDeployment.PreparedOwner(world, trigger));
    }

    [Theory]
    [InlineData("/iss", true)]
    [InlineData("/ISS deploy", true)]
    [InlineData("/iss bay 2 check", true)]
    [InlineData("/issue", false)]
    [InlineData("/issdeploy", false)]
    [InlineData("dire /iss", false)]
    [InlineData(null, false)]
    public void ChatDoesNotCaptureOtherCommands(string message, bool captured)
    {
        Assert.Equal(captured, IssDeployment.IsCommand(message));
    }

    [Fact]
    public void HostAndServerAdminAreTheOnlyManualDeployers()
    {
        Assert.True(IssDeployment.CanDeploy(true, false, true, false, 0));
        Assert.True(IssDeployment.CanDeploy(false, true, true, false, 0));
        Assert.False(IssDeployment.CanDeploy(false, false, true, false, 0));
        Assert.False(IssDeployment.CanDeploy(true, true, false, false, 0));
        Assert.False(IssDeployment.CanDeploy(true, true, true, true, 0));
        Assert.False(IssDeployment.CanDeploy(true, true, true, false, 123));
    }

    [Fact]
    public void FourDistinctEntityIdsSurviveReloadWithoutPrecisionLoss()
    {
        long[] ids;
        Assert.True(IssDeployment.ReadIds("72057594037927937,72057594037927938,20,21", out ids));
        Assert.Equal(new long[] { 72057594037927937, 72057594037927938, 20, 21 }, ids);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("pending")]
    [InlineData("1,2,3")]
    [InlineData("1,2,3,4,5")]
    [InlineData("1,2,0,4")]
    [InlineData("1,2,3,2")]
    [InlineData("1,x,3,4")]
    public void InterruptedOrCorruptRecordsCannotBindUnrelatedShips(string record)
    {
        long[] ids;
        Assert.False(IssDeployment.ReadIds(record, out ids));
        Assert.Null(ids);
    }

    [Fact]
    public void LimitsIncludeExistingConstructionsAndAllFourGrids()
    {
        Assert.True(IssDeployment.Fits(100, 100, 180, 50, 130, 1100, 100, 1000));
        Assert.True(IssDeployment.Fits(0, 100, 0, 50, 130, 1100, 100, 1000));
        Assert.False(IssDeployment.Fits(99, 100, 180, 50, 130, 1100, 100, 1000));
        Assert.False(IssDeployment.Fits(100, 100, 179, 50, 130, 1100, 100, 1000));
        Assert.False(IssDeployment.Fits(100, 100, 180, 50, 130, 1100, 101, 1000));
        Assert.False(IssDeployment.Fits(100, 100, 180, int.MaxValue, 130, 1100, 100, 1000));
    }

    [Fact]
    public void BoardingRequiresBothActualRoomPressureAndWorkingVent()
    {
        Assert.True(IssDeployment.CanBoard(true, true, true, true, 1, 0.99f));
        Assert.False(IssDeployment.CanBoard(false, true, true, true, 1, 1));
        Assert.False(IssDeployment.CanBoard(true, false, true, true, 1, 1));
        Assert.False(IssDeployment.CanBoard(true, true, false, true, 1, 1));
        Assert.False(IssDeployment.CanBoard(true, true, true, false, 1, 1));
        Assert.False(IssDeployment.CanBoard(true, true, true, true, 0.98f, 1));
        Assert.False(IssDeployment.CanBoard(true, true, true, true, 1, 0.98f));
        Assert.False(IssDeployment.CanBoard(true, true, true, true, 1, float.NaN));
    }
}
