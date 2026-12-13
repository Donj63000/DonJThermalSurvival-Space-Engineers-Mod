using System;
using System.Collections.Generic;
using Sandbox.Game.Entities.Character.Components;
using Sandbox.ModAPI;
using SpaceEngineers.Game.ModAPI;
using VRage.Game.ModAPI;
using VRageMath;

namespace DonJThermal.ISS
{
    public sealed partial class IssSession
    {
        private enum EvaStep { Idle, Drain, Outside, Return }

        private sealed class EvaLock
        {
            public readonly string Code;
            public readonly Vector3I Inside, Outside, Air, Parent, Low, High;
            public IMyDoor Inner, Outer;
            public IMyAirVent Vent;
            public EvaStep Step;
            public long Owner;
            public int Ticks;
            public bool InnerBusy, OuterBusy, Companion, InRoom, Nearby;
            public IMyPlayer Player;

            public EvaLock(string code, Vector3I inside, Vector3I outside, Vector3I air, Vector3I parent,
                Vector3I low, Vector3I high)
            {
                Code = code;
                Inside = inside;
                Outside = outside;
                Air = air;
                Parent = parent;
                Low = low;
                High = high;
            }

            // Les seuils sont des cellules de 2,50 m. Je teste aussi le volume
            // du personnage afin de ne pas refermer une porte sur ses jambes.
            public void Observe(IMyCubeGrid station, List<IMyPlayer> players, long owner)
            {
                InnerBusy = OuterBusy = Companion = InRoom = Nearby = false;
                Player = null;
                var hatch = station.GridIntegerToWorld(Outside);
                var normal = Vector3D.Normalize(hatch - station.GridIntegerToWorld((High + Low) / 2));
                foreach (var p in players)
                {
                    var c = p.Character;
                    if (!Live(c) || c.IsDead) continue;
                    var body = c.WorldAABB;
                    var point = body.Center;
                    Vector3I cell = station.WorldToGridInteger(point);
                    bool here = cell.X >= Low.X && cell.X <= High.X && cell.Y >= Low.Y
                        && cell.Y <= High.Y && cell.Z >= Low.Z && cell.Z <= High.Z;
                    InnerBusy |= cell == Inside || body.Distance(station.GridIntegerToWorld(Inside)) < 1.15;
                    OuterBusy |= cell == Outside || body.Distance(hatch) < 1.15;
                    if (p.IdentityId != owner)
                        Companion |= here;
                    else
                    {
                        Player = p;
                        InRoom = here;
                        Nearby = Vector3D.DistanceSquared(point, hatch) < 64
                            && Vector3D.Dot(point - hatch, normal) > 1.25;
                    }
                }
            }
        }

        // Repère R04. L'ordre est porte intérieure, porte EVA, évent,
        // cellule voisine côté station, puis limites du module.
        private readonly EvaLock[] _eva = {
            new EvaLock("f", V(0,22,0), V(2,24,0), V(-1,24,1), V(0,21,0), V(-2,22,-2), V(2,26,2)),
            new EvaLock("z", V(0,18,3), V(2,18,5), V(-1,19,5), V(0,18,2), V(-2,16,3), V(2,20,7)),
            new EvaLock("r", V(0,-9,-3), V(2,-9,-6), V(-1,-8,-6), V(0,-9,-2), V(-2,-11,-9), V(2,-7,-3)),
            new EvaLock("o", V(0,-23,3), V(2,-23,5), V(-1,-22,5), V(0,-23,2), V(-2,-25,3), V(2,-21,7)),
            new EvaLock("j", V(0,-23,-18), V(2,-22,-20), V(-1,-22,-20), V(0,-23,-17), V(-2,-25,-22), V(2,-21,-18)),
            new EvaLock("i", V(-11,0,0), V(-14,0,0), V(-13,-1,1), V(-10,0,0), V(-14,-2,-2), V(-11,2,2)),
            new EvaLock("s", V(7,0,0), V(10,0,0), V(8,-1,1), V(6,0,0), V(7,-2,-2), V(10,2,2))
        };
        private readonly List<IMyPlayer> _evaPlayers = new List<IMyPlayer>();

        private static Vector3I V(int x, int y, int z) { return new Vector3I(x, y, z); }

        private T EvaBlock<T>(Vector3I cell) where T : class
        {
            var slim = _station.GetCubeBlock(cell);
            return slim == null ? null : slim.FatBlock as T;
        }

        private bool EvaReady()
        {
            if (!_claimed || !Live(_station) || !_station.IsStatic) return false;
            var unity = EvaBlock<IMyAirVent>(V(-1,0,1));
            if (!Live(unity) || unity.CustomData != "ISS=Unity:vent") return false;
            _evaPlayers.Clear();
            MyAPIGateway.Players.GetPlayers(_evaPlayers);
            return true;
        }

        private bool EvaEquipment(EvaLock a, long owner)
        {
            a.Inner = EvaBlock<IMyDoor>(a.Inside);
            a.Outer = EvaBlock<IMyDoor>(a.Outside);
            a.Vent = EvaBlock<IMyAirVent>(a.Air);
            a.Observe(_station, _evaPlayers, owner);
            return Bay.Good(a.Inner) && Bay.Good(a.Outer) && Bay.Good(a.Vent)
                && a.Vent.IsWorking && a.Vent.PressurizationEnabled;
        }

        private static bool Helmet(EvaLock a)
        {
            var character = a.Player.Character;
            var oxygen = character.Components.Get<MyCharacterOxygenComponent>();
            return IssEva.SuitReady(oxygen != null && oxygen.HelmetEnabled,
                a.Nearby || a.Step == EvaStep.Outside, character.OxygenLevel);
        }

        private string HandleEva(long owner, string code, string action)
        {
            if (!EvaReady()) return "Station EVA indisponible.";
            foreach (var a in _eva)
            {
                if (a.Code != code) continue;
                if (!EvaEquipment(a, owner)) return "Vérifier portes, évent et alimentation du sas.";
                if (!a.Inner.HasPlayerAccess(owner) || !a.Outer.HasPlayerAccess(owner)
                    || !a.Vent.HasPlayerAccess(owner)) return "Accès au sas refusé.";
                if (action == "check")
                    return "EVA " + code + " • O₂ " + Math.Round(100 * a.Vent.GetOxygenLevel()) + " %"
                        + (a.Owner != 0 ? " • réservé" : " • disponible")
                        + (a.Step == EvaStep.Outside ? " • accès extérieur" : "");
                if (action != "out" && action != "in" && action != "cancel")
                    return "Actions EVA • check, out, in, cancel.";
                if (action == "cancel" && a.Owner == owner)
                {
                    a.Step = EvaStep.Return;
                    a.Ticks = 0;
                    return "Fermeture et remise en pression dès que les seuils sont libres.";
                }
                if (!IssEva.MayReserve(a.Owner, owner, a.InRoom, a.Nearby, a.Companion,
                    a.InnerBusy || a.OuterBusy)) return "Sas réservé ou occupé. Rester seul dans le sas ou devant la porte EVA, seuils dégagés.";
                if (action == "out" && !Helmet(a)) return "Fermer le casque et vérifier l’oxygène de la combinaison.";
                a.Owner = owner;
                a.Step = action == "out" ? EvaStep.Drain : EvaStep.Return;
                a.Ticks = 0;
                return action == "out" ? "Récupération d’air. Attendre l’ouverture extérieure." :
                    "Remise en pression. Attendre l’ouverture intérieure.";
            }
            return "Codes EVA • f, z, r, o, j, i, s.";
        }

        private void TickAirlocks()
        {
            if (!EvaReady()) return;
            foreach (var a in _eva)
            {
                if (!EvaEquipment(a, a.Owner))
                {
                    if (!a.OuterBusy) Bay.Close(a.Outer);
                    if (!a.InnerBusy) Bay.Close(a.Inner);
                    a.Step = EvaStep.Return;
                    continue;
                }
                if (a.Step == EvaStep.Drain || a.Step == EvaStep.Outside)
                {
                    if (IssEva.Recover(a.Player != null, a.Companion, ++a.Ticks)
                        || !Helmet(a) || (!a.Nearby && !a.InRoom && !a.OuterBusy))
                    {
                        Reply(a.Owner, "EVA " + a.Code + " • fin de réservation, retour en pression.");
                        a.Step = EvaStep.Return;
                    }
                }
                if (a.Step == EvaStep.Outside)
                {
                    if (!Bay.Shut(a.Inner) || !a.Vent.Depressurize || a.Vent.GetOxygenLevel() > .001f)
                        a.Step = EvaStep.Return;
                    else
                    {
                        Bay.Close(a.Inner);
                        continue;
                    }
                }
                if (!a.OuterBusy) Bay.Close(a.Outer);
                if (a.Step == EvaStep.Drain)
                {
                    if (!a.InnerBusy) Bay.Close(a.Inner);
                    if (!Bay.Shut(a.Outer) || !Bay.Shut(a.Inner) || !a.Vent.CanPressurize) continue;
                    if (!a.Vent.Depressurize)
                    {
                        a.Vent.Depressurize = true;
                        continue;
                    }
                    if (IssEva.OpenOutside(Bay.Shut(a.Inner), a.Vent.IsWorking,
                        a.Vent.Depressurize, a.Vent.GetOxygenLevel()))
                    {
                        Bay.Open(a.Outer);
                        a.Step = EvaStep.Outside;
                        Reply(a.Owner, "EVA " + a.Code + " • passage extérieur. Pour revenir, /iss eva " + a.Code + " in dans le sas.");
                    }
                    continue;
                }
                if (Bay.Shut(a.Outer) && a.Vent.Depressurize)
                    a.Vent.Depressurize = false;
                var system = _station.GasSystem;
                var air = system == null ? null : system.GetOxygenBlock(_station.GridIntegerToWorld(a.Parent));
                if (!IssEva.OpenInside(Bay.Shut(a.Outer), !a.Vent.Depressurize && a.Vent.CanPressurize,
                    a.Vent.GetOxygenLevel(), air == null ? 0 : air.OxygenLevel(_station.GridSize)))
                {
                    if (!a.InnerBusy) Bay.Close(a.Inner);
                    if (a.Step == EvaStep.Return && ++a.Ticks >= 180) a.Owner = 0;
                    continue;
                }
                if (!a.Inner.Enabled) a.Inner.Enabled = true;
                if (a.Step == EvaStep.Return)
                {
                    if (a.Owner != 0 && a.InRoom)
                    {
                        Bay.Open(a.Inner);
                        Reply(a.Owner, "EVA " + a.Code + " • pression rétablie, accès à la station.");
                    }
                    a.Owner = 0;
                    a.Step = EvaStep.Idle;
                }
            }
        }
    }
}
