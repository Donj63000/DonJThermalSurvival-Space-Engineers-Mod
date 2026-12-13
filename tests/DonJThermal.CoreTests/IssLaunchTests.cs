using DonJThermal.Core;
using Xunit;

namespace DonJThermal.CoreTests
{
    public class IssLaunchTests
    {
        private static IssSensors Ready()
        {
            return new IssSensors
            {
                Connected = true, Pilot = true, Equipment = true, CabinFull = true,
                HatchClosed = true, DoorsClosed = true, GateOpen = true, BayEmpty = true,
                Clear = true, Storage = true, Supplies = true
            };
        }

        [Fact]
        public void PressureAndDoorsDriveEveryTransition()
        {
            IssSensors s = Ready();
            s.GateClosed = true;
            s.GateOpen = false;
            s.Sealed = true;
            s.BayEmpty = false;
            s.DoorsClosed = false;
            Assert.Equal(IssPhase.Seal, IssLaunch.Next(IssPhase.Seal, s));
            s.DoorsClosed = true;
            Assert.Equal(IssPhase.Drain, IssLaunch.Next(IssPhase.Seal, s));
            Assert.Equal(IssPhase.Drain, IssLaunch.Next(IssPhase.Drain, s));
            s.BayEmpty = true;
            s.Clear = false;
            Assert.Equal(IssPhase.Hold, IssLaunch.Next(IssPhase.Seal, s));
            Assert.Equal(IssPhase.Hold, IssLaunch.Next(IssPhase.Drain, s));
            s.Clear = true;
            Assert.Equal(IssPhase.Open, IssLaunch.Next(IssPhase.Drain, s));
            s.GateClosed = false;
            s.Sealed = false;
            Assert.Equal(IssPhase.Open, IssLaunch.Next(IssPhase.Open, s));
            s.GateOpen = true;
            Assert.Equal(IssPhase.Ready, IssLaunch.Next(IssPhase.Open, s));
            Assert.True(IssLaunch.Release(IssPhase.Ready, s));
            Assert.Equal(IssPhase.Detach, IssLaunch.Next(IssPhase.Detach, s));
            s.Connected = false;
            Assert.Equal(IssPhase.Depart, IssLaunch.Next(IssPhase.Detach, s));
        }

        [Fact]
        public void LaunchRequiresFreshFeedbackEvenAfterReady()
        {
            var s = Ready();
            Assert.False(IssLaunch.Release(IssPhase.Open, s));
            for (int i = 0; i < 10; ++i)
            {
                s = Ready();
                switch (i)
                {
                    case 0: s.Pilot = false; break;
                    case 1: s.Connected = false; break;
                    case 2: s.CabinFull = false; break;
                    case 3: s.DoorsClosed = false; break;
                    case 4: s.HatchClosed = false; break;
                    case 5: s.Supplies = false; break;
                    case 6: s.Clear = false; break;
                    case 7: s.Equipment = false; break;
                    case 8: s.GateOpen = false; break;
                    case 9: s.BayEmpty = false; break;
                }
                Assert.False(IssLaunch.Release(IssPhase.Ready, s));
            }
        }

        [Fact]
        public void PressureLossOrFullTanksDoNotOpenGate()
        {
            var s = Ready();
            s.GateClosed = true;
            s.GateOpen = false;
            s.Sealed = true;
            s.Storage = false;
            Assert.Equal(IssPhase.Hold, IssLaunch.Next(IssPhase.Seal, s));
            s.Sealed = false;
            Assert.Equal(IssPhase.Hold, IssLaunch.Next(IssPhase.Drain, s));
            s.Equipment = false;
            Assert.Equal(IssPhase.Hold, IssLaunch.Next(IssPhase.Open, s));
            Assert.Equal(IssPhase.Hold, IssLaunch.Next(IssPhase.Hold, Ready()));
        }

        [Fact]
        public void RecoveryWaitsForClosedGateAndPressure()
        {
            var s = Ready();
            Assert.Equal(IssPhase.Close, IssLaunch.Next(IssPhase.Close, s));
            Assert.Equal(IssPhase.Hold, IssLaunch.Next(IssPhase.Fill, s));
            s.GateClosed = true;
            s.GateOpen = false;
            s.BayEmpty = false;
            Assert.Equal(IssPhase.Fill, IssLaunch.Next(IssPhase.Close, s));
            Assert.Equal(IssPhase.Fill, IssLaunch.Next(IssPhase.Fill, s));
            s.BayFull = true;
            Assert.Equal(IssPhase.Idle, IssLaunch.Next(IssPhase.Fill, s));
            Assert.Equal(IssPhase.Board, IssLaunch.Next(IssPhase.Board, s));
            s.LockFull = true;
            Assert.Equal(IssPhase.Idle, IssLaunch.Next(IssPhase.Board, s));
            s.HatchClosed = false;
            Assert.Equal(IssPhase.Transfer, IssLaunch.Next(IssPhase.Transfer, s));
        }

        [Theory]
        [InlineData(185, 170, true)]
        [InlineData(184.99, 170, false)]
        [InlineData(185, 169.99, false)]
        [InlineData(-300, -310, false)]
        public void BothClearanceMarkersMustBePassed(double pilot, double stern, bool allowed)
        {
            Assert.Equal(allowed, IssLaunch.Cleared(pilot, stern));
        }
    }
}
