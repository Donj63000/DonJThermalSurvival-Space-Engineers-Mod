namespace DonJThermal.Core
{
    // Chaque transition dépend d'un retour du matériel. Un délai ne valide jamais un ordre.
    internal enum IssPhase
    {
        Idle, Board, Transfer, Seal, Drain, Open, Ready, Detach, Depart, Close, Fill, Hold
    }

    internal struct IssSensors
    {
        public bool Connected, Pilot, Equipment, CabinFull, HatchClosed, DoorsClosed;
        public bool GateClosed, GateOpen, BayFull, BayEmpty, Sealed, Clear;
        public bool Storage, Supplies, LockFull;
    }

    internal static class IssLaunch
    {
        internal static bool Launching(IssPhase phase)
        {
            return phase == IssPhase.Seal || phase == IssPhase.Drain
                || phase == IssPhase.Open || phase == IssPhase.Ready;
        }

        internal static bool Release(IssPhase phase, IssSensors s)
        {
            return phase == IssPhase.Ready && s.Equipment && s.Connected && s.Pilot
                && s.CabinFull && s.HatchClosed && s.DoorsClosed && s.GateOpen
                && s.BayEmpty && s.Clear && s.Supplies;
        }

        internal static bool Cleared(double pilot, double stern)
        {
            return pilot >= 185 && stern >= 170;
        }

        internal static IssPhase Next(IssPhase phase, IssSensors s)
        {
            if (phase == IssPhase.Idle || phase == IssPhase.Hold || phase == IssPhase.Depart)
                return phase;
            if (!s.Equipment)
                return IssPhase.Hold;
            if (phase == IssPhase.Close)
                return s.GateClosed ? IssPhase.Fill : IssPhase.Close;
            if (phase == IssPhase.Fill)
                return !s.GateClosed ? IssPhase.Hold : s.BayFull ? IssPhase.Idle : IssPhase.Fill;
            if (phase == IssPhase.Detach)
                return s.Connected ? IssPhase.Detach : IssPhase.Depart;
            if (!s.Connected)
                return IssPhase.Hold;
            if (phase == IssPhase.Board || phase == IssPhase.Transfer)
            {
                if (!s.GateClosed || !s.BayFull)
                    return IssPhase.Hold;
                return s.HatchClosed && s.LockFull && s.CabinFull ? IssPhase.Idle : phase;
            }
            if (!s.Pilot || !s.Supplies || !s.CabinFull)
                return IssPhase.Hold;
            if (phase == IssPhase.Seal)
            {
                if (!s.GateClosed || !s.Storage || !s.Clear)
                    return IssPhase.Hold;
                return s.DoorsClosed && s.HatchClosed && s.Sealed ? IssPhase.Drain : phase;
            }
            if (!s.DoorsClosed || !s.HatchClosed)
                return IssPhase.Hold;
            if (phase == IssPhase.Drain)
            {
                if (!s.GateClosed || !s.Sealed || !s.Clear)
                    return IssPhase.Hold;
                return s.BayEmpty ? IssPhase.Open : IssPhase.Drain;
            }
            if (!s.BayEmpty || !s.Clear)
                return IssPhase.Hold;
            return s.GateOpen ? IssPhase.Ready : IssPhase.Open;
        }
    }
}
