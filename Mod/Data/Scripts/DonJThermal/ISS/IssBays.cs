using System;
using System.Collections.Generic;
using DonJThermal.Core;
using Sandbox.ModAPI;
using SpaceEngineers.Game.ModAPI;
using VRage.Game.ModAPI;
using VRageMath;
using DoorState = Sandbox.ModAPI.Ingame.DoorStatus;
using DockState = Sandbox.ModAPI.Ingame.MyShipConnectorStatus;
using Charge = Sandbox.ModAPI.Ingame.ChargeMode;
using Item = VRage.Game.ModAPI.Ingame.MyItemType;
using ScriptEvents = Sandbox.Game.MyVisualScriptLogicProvider;

namespace DonJThermal.ISS
{
    public sealed partial class IssSession
    {
        private readonly Bay[] _bays = { new Bay(1), new Bay(2), new Bay(3) };
        private int _bayUpdate;
        private bool _panelsRegistered;
        private static readonly string[] PanelCommands = { "enter", "seal", "cancel", "check" };
        private static readonly string[] PanelLabels =
        {
            "1 • Entrer dans le sas", "2 • Fermer et pressuriser", "3 • Annuler le cycle", "4 • État de la baie"
        };

        private void DetachBayPanels()
        {
            if (_panelsRegistered)
                ScriptEvents.ButtonPressedTerminalName -= PressBayPanel;
            _panelsRegistered = false;
            foreach (var b in _bays) b.UnwatchEngines();
        }

        // Cet événement transmet l'identité de la personne qui a réellement appuyé.
        // Les boutons n'autorisent ni séparation, ni allumage, ni ouverture du portail.
        private void PressBayPanel(string name, int button, long playerId, long blockId)
        {
            if (!_server || !_active || _spawning || playerId <= 0 || button < 0 || button >= PanelCommands.Length)
                return;
            foreach (var b in _bays)
            {
                var panel = b.Panel;
                if (!Bay.Good(panel) || panel.EntityId != blockId || panel.CubeGrid != _station) continue;
                try
                {
                    if (!panel.IsWorking || panel.CustomData != "ISS=H0" + b.Number + ":button"
                        || !panel.HasPlayerAccess(playerId)) return;
                    var player = FindPlayer(p => p.IdentityId == playerId);
                    if (!OnFoot(player) || Vector3D.DistanceSquared(player.Character.GetPosition(), panel.GetPosition()) > 25)
                        return;
                    Reply(playerId, HandleBay(playerId, new[] { b.Number.ToString(), PanelCommands[button] }));
                }
                catch (Exception e)
                {
                    Log("Panneau H0" + b.Number + " indisponible. " + e);
                    Reply(playerId, "Panneau indisponible. Vérifier la baie avec /iss bay " + b.Number + " check.");
                }
                return;
            }
        }

        private void LogBayReadiness()
        {
            foreach (var b in _bays)
            {
                b.Read(_station, _ships[b.Number - 1]);
                var s = b.Sense();
                string problem = b.Missing();
                string mass = Live(b.Ship) ? Math.Ceiling(b.LoadedMass()) + " kg" : "grille absente";
                int buttons = 0;
                if (Bay.Good(b.Panel))
                    for (int i = 0; i < PanelLabels.Length; ++i)
                        if (b.Panel.IsButtonAssigned(i)) buttons++;
                Log("H0" + b.Number + " " + b.Phase + " · masse " + mass
                    + " · vérification des réserves " + (problem == "" ? "OK" : problem)
                    + " · boutons " + buttons + "/4 · équipement=" + s.Equipment
                    + " connecté=" + s.Connected + " pilote=" + b.PilotId
                    + " cabine=" + s.CabinFull + " sas=" + s.LockFull
                    + " portes SG fermées=" + s.HatchClosed + " portes LG fermées=" + s.DoorsClosed
                    + " portail fermé=" + s.GateClosed + " ouvert=" + s.GateOpen
                    + " baie pleine=" + s.BayFull + " vide=" + s.BayEmpty + " étanche=" + s.Sealed
                    + " récupération disponible=" + s.Storage + " passage libre=" + b.ThresholdClear(true)
                    + " gravité=" + (Bay.Good(b.Pilot) ? b.Pilot.GetNaturalGravity().Length().ToString() : "?"));
            }
        }

        // Les grilles restent indépendantes, y compris au quai. Je ne sélectionne jamais
        // un équipement par son nom affiché ou par le réseau de convoyeurs commun.
        private sealed class Bay
        {
            public readonly int Number;
            public IssPhase Phase;
            public long Operator;
            public int Elapsed;
            public string Alert;
            public IMyCubeGrid Station, Ship;
            public IMyShipConnector Dock, Plug;
            public IMyShipController Pilot;
            public IMyButtonPanel Panel;
            public IMyDoor Outer, Inner;
            public IMyAirVent Lock;
            public IMySoundBlock Sound;
            public IMyLightingBlock Light, Inside, Outside;
            public readonly List<IMyDoor> Access = new List<IMyDoor>();
            public readonly List<IMyDoor> Gate = new List<IMyDoor>();
            public readonly List<IMyGasTank> StationO2 = new List<IMyGasTank>();
            public readonly List<IMyGasTank> O2 = new List<IMyGasTank>();
            public readonly List<IMyGasTank> H2 = new List<IMyGasTank>();
            public readonly List<IMyAirVent> BayAir = new List<IMyAirVent>();
            public readonly List<IMyAirVent> Cabin = new List<IMyAirVent>();
            public readonly List<IMyBatteryBlock> Batteries = new List<IMyBatteryBlock>();
            public readonly List<IMyThrust> Ion = new List<IMyThrust>();
            public readonly List<IMyThrust> Hydrogen = new List<IMyThrust>();
            public readonly List<IMyParachute> Chutes = new List<IMyParachute>();
            public Bay(int number) { Number = number; }

            public void UnwatchEngines()
            {
                foreach (var t in Ion) t.EnabledChanged -= InhibitThrust;
                foreach (var t in Hydrogen) t.EnabledChanged -= InhibitThrust;
            }

            // Je coupe dès le changement d'état, y compris entre deux contrôles périodiques.
            private void InhibitThrust(IMyTerminalBlock block)
            {
                var engine = block as IMyThrust;
                if (!Good(engine) || !engine.Enabled || engine.CubeGrid != Ship) return;
                if ((Good(Plug) && Plug.Status == DockState.Connected)
                    || (Phase == IssPhase.Depart && Hydrogen.Contains(engine) && !ClearForFlight()))
                {
                    engine.ThrustOverridePercentage = 0;
                    engine.Enabled = false;
                }
            }

            public void Read(IMyCubeGrid station, IMyCubeGrid ship)
            {
                if (Ship != ship || Station != station)
                {
                    Phase = IssPhase.Idle;
                    Operator = 0;
                    Alert = "";
                }
                Station = station;
                Ship = ship;
                UnwatchEngines();
                Access.Clear(); Gate.Clear(); StationO2.Clear(); O2.Clear(); H2.Clear();
                BayAir.Clear(); Cabin.Clear(); Batteries.Clear(); Ion.Clear(); Hydrogen.Clear(); Chutes.Clear();
                Dock = Plug = null;
                Inner = Outer = null;
                Pilot = null;
                Panel = null;
                Lock = null;
                Light = Inside = Outside = null;
                Sound = null;
                if (station != null && !station.Closed)
                {
                    string prefix = "ISS=H0" + Number + ":";
                    foreach (var b in station.GetFatBlocks<IMyTerminalBlock>())
                    {
                        string tag = b.CustomData;
                        if (tag == "ISS=ISS:o2" && b is IMyGasTank)
                            StationO2.Add((IMyGasTank)b);
                        if (tag == null || !tag.StartsWith(prefix, StringComparison.Ordinal))
                            continue;
                        switch (tag.Substring(prefix.Length))
                        {
                            case "dock": Dock = b as IMyShipConnector; break;
                            case "button": Panel = b as IMyButtonPanel; break;
                            case "lightIn": Inside = b as IMyLightingBlock; break;
                            case "lightOut": Outside = b as IMyLightingBlock; break;
                            case "inner":
                            case "outer": if (b is IMyDoor) Access.Add((IMyDoor)b); break;
                            case "port": if (b is IMyDoor) Gate.Add((IMyDoor)b); break;
                            case "vent": if (b is IMyAirVent) BayAir.Add((IMyAirVent)b); break;
                        }
                    }
                }
                if (Good(Panel))
                {
                    if (Panel.AnyoneCanUse) Panel.AnyoneCanUse = false;
                    for (int i = 0; i < PanelLabels.Length; i++)
                        if (!Panel.HasCustomButtonName(i) || Panel.GetButtonName(i) != PanelLabels[i])
                            Panel.SetCustomButtonName(i, PanelLabels[i]);
                }
                if (ship == null || ship.Closed) return;
                string key = "ISS=CS0" + Number + ":";
                foreach (var b in ship.GetFatBlocks<IMyTerminalBlock>())
                {
                    string tag = b.CustomData;
                    if (tag == null || !tag.StartsWith(key, StringComparison.Ordinal))
                        continue;
                    switch (tag.Substring(key.Length))
                    {
                        case "dock": Plug = b as IMyShipConnector; break;
                        case "pilot": Pilot = b as IMyShipController; break;
                        case "inner": Inner = b as IMyDoor; break;
                        case "outer": Outer = b as IMyDoor; break;
                        case "vent": if (b is IMyAirVent) Cabin.Add((IMyAirVent)b); break;
                        case "lockvent": Lock = b as IMyAirVent; break;
                        case "o2": if (b is IMyGasTank) O2.Add((IMyGasTank)b); break;
                        case "h2": if (b is IMyGasTank) H2.Add((IMyGasTank)b); break;
                        case "battery": if (b is IMyBatteryBlock) Batteries.Add((IMyBatteryBlock)b); break;
                        case "ion": if (b is IMyThrust) Ion.Add((IMyThrust)b); break;
                        case "h2thruster": if (b is IMyThrust) Hydrogen.Add((IMyThrust)b); break;
                        case "chute": if (b is IMyParachute) Chutes.Add((IMyParachute)b); break;
                        case "light": Light = b as IMyLightingBlock; break;
                        case "alarm": Sound = b as IMySoundBlock; break;
                    }
                }
                foreach (var t in Ion) t.EnabledChanged += InhibitThrust;
                foreach (var t in Hydrogen) t.EnabledChanged += InhibitThrust;
            }

            public static bool Good(IMyTerminalBlock b)
            {
                return b != null && !b.Closed && b.IsFunctional;
            }

            public bool Connected
            {
                get
                {
                    return Good(Plug) && Good(Dock) && Plug.Status == DockState.Connected
                        && Dock.Status == DockState.Connected && Plug.OtherConnector == Dock
                        && Dock.OtherConnector == Plug;
                }
            }

            public long PilotId
            {
                get
                {
                    if (!Good(Pilot) || Pilot.Pilot == null) return 0;
                    var player = MyAPIGateway.Players.GetPlayerControllingEntity(Pilot);
                    return player == null ? 0 : player.IdentityId;
                }
            }

            private static bool Full(IMyAirVent v)
            {
                return Good(v) && v.IsWorking && v.PressurizationEnabled && v.CanPressurize
                    && !v.Depressurize && v.GetOxygenLevel() >= .999f;
            }

            public static bool Shut(IMyDoor d)
            {
                return Good(d) && d.Status == DoorState.Closed && d.IsFullyClosed;
            }

            public static void Close(IMyDoor d)
            {
                if (!Good(d)) return;
                if (Shut(d))
                {
                    if (d.Enabled) d.Enabled = false;
                    return;
                }
                if (!d.Enabled) d.Enabled = true;
                if (d.Status != DoorState.Closing) d.CloseDoor();
            }

            public static void Open(IMyDoor d)
            {
                if (!Good(d)) return;
                if (!d.Enabled) d.Enabled = true;
                if (d.Status != DoorState.Open && d.Status != DoorState.Opening) d.OpenDoor();
            }

            public static void Engines(List<IMyThrust> thrusters, bool enabled)
            {
                foreach (var t in thrusters)
                    if (Good(t))
                    {
                        if (t.ThrustOverridePercentage != 0) t.ThrustOverridePercentage = 0;
                        if (t.Enabled != enabled) t.Enabled = enabled;
                    }
            }

            // Le portail se situe huit blocs LG après la prise, dans l'axe de sa face avant.
            public double Clearance()
            {
                return Vector3D.Dot(Pilot.GetPosition() - Dock.GetPosition(), Dock.WorldMatrix.Forward) - 20;
            }

            public bool ClearForFlight()
            {
                if (!Good(Dock) || !Good(Pilot) || Ship == null || Ship.Closed) return false;
                Vector3D direction = Dock.WorldMatrix.Forward;
                double aft = double.MaxValue;
                var bounds = Ship.WorldAABB;
                for (int i = 0; i < 8; i++)
                    aft = Math.Min(aft, Vector3D.Dot(bounds.GetCorner(i) - Dock.GetPosition(), direction) - 20);
                return IssLaunch.Cleared(Clearance(), aft);
            }

            public bool ThresholdClear(bool includeBay = false)
            {
                if (Gate.Count != 10 || !Gate.TrueForAll(Good)) return false;
                Vector3D center = Vector3D.Zero;
                foreach (var d in Gate) center += d.GetPosition();
                center /= Gate.Count;
                var sphere = new BoundingSphereD(center, 8.5);
                var search = new BoundingSphereD(center, includeBay ? 26 : 8.5);
                foreach (var e in MyAPIGateway.Entities.GetTopMostEntitiesInSphere(ref search))
                {
                    if (e == Station || ((e == Ship || e.Parent == Ship) && Connected)) continue;
                    if ((e is IMyCubeGrid || e is IMyCharacter) && e.WorldAABB.Intersects(sphere))
                        return false;
                    // Détecter aussi l'équipier resté à pied entre le sas et la poupe.
                    // Les occupants assis appartiennent déjà à la grille de la capsule.
                    if (includeBay && e is IMyCharacter && Good(Dock))
                    {
                        Vector3D offset = e.GetPosition() - center;
                        double distance = -Vector3D.Dot(offset, Dock.WorldMatrix.Forward);
                        if (distance >= 0 && distance <= 23.75
                            && Math.Abs(Vector3D.Dot(offset, Dock.WorldMatrix.Up)) <= 5.5
                            && Math.Abs(Vector3D.Dot(offset, Dock.WorldMatrix.Right)) <= 6.75)
                            return false;
                    }
                }
                return true;
            }

            public void Reserve(bool stockpile)
            {
                foreach (var tank in O2)
                    if (Good(tank) && tank.Stockpile != stockpile) tank.Stockpile = stockpile;
                foreach (var tank in H2)
                    if (Good(tank) && tank.Stockpile != stockpile) tank.Stockpile = stockpile;
            }

            private bool HasStorage()
            {
                double free = 0;
                foreach (var tank in StationO2)
                    if (Good(tank) && tank.IsWorking)
                        free += tank.Capacity * (1 - tank.FilledRatio);
                return free >= 3000;
            }

            private static bool TankReady(IMyGasTank t)
            {
                return Good(t) && t.IsWorking && t.FilledRatio >= .9;
            }

            public string Missing()
            {
                if (H2.Count != 2 || !H2.TrueForAll(TankReady)) return "H₂ < 90 % ou réservoir indisponible";
                if (O2.Count != 2 || !O2.TrueForAll(TankReady)) return "O₂ < 90 % ou réservoir indisponible";
                if (Batteries.Count != 6 || !Batteries.TrueForAll(b => Good(b) && b.Enabled
                    && b.MaxStoredPower > 0 && b.CurrentStoredPower >= .9 * b.MaxStoredPower))
                    return "batterie < 90 % ou indisponible";
                if (Ion.Count != 4 || Hydrogen.Count != 18 || !Ion.TrueForAll(Good) || !Hydrogen.TrueForAll(Good))
                    return "propulsion incomplète";
                if (Chutes.Count != 10 || !Chutes.TrueForAll(c => Good(c) && c.Enabled
                    && c.GetInventory() != null && (double)c.GetInventory().GetItemAmount(Item.MakeComponent("Canvas")) >= 1))
                    return "vérifier les dix parachutes et leurs toiles";
                return "";
            }

            // Au quai, la masse donnée par le poste peut inclure la station. Je somme
            // les blocs, les inventaires et les occupants de cette seule grille.
            public double LoadedMass()
            {
                var blocks = new List<IMySlimBlock>();
                Ship.GetBlocks(blocks);
                double mass = 0;
                foreach (var b in blocks)
                {
                    mass += b.Mass;
                    var block = b.FatBlock;
                    if (block == null) continue;
                    for (int i = 0; i < block.InventoryCount; i++)
                    {
                        var inventory = block.GetInventory(i);
                        if (inventory != null) mass += (double)inventory.CurrentMass;
                    }
                    var seat = block as IMyShipController;
                    if (seat != null && seat.Pilot != null) mass += seat.Pilot.CurrentMass;
                }
                return mass;
            }

            public IssSensors Sense()
            {
                bool lg = Access.Count == 2 && Gate.Count == 10 && BayAir.Count == 2
                    && Access.TrueForAll(Good) && Gate.TrueForAll(Good)
                    && BayAir.TrueForAll(v => Good(v) && v.IsWorking && v.PressurizationEnabled);
                bool sg = Good(Outer) && Good(Inner) && Good(Lock) && Good(Pilot)
                    && Cabin.Count == 2 && Cabin.TrueForAll(Good);
                return new IssSensors
                {
                    Equipment = lg && (sg || Phase == IssPhase.Close || Phase == IssPhase.Fill),
                    Connected = Connected,
                    Pilot = Operator != 0 && Operator == PilotId,
                    CabinFull = sg && Cabin.TrueForAll(Full),
                    LockFull = sg && Full(Lock),
                    HatchClosed = Shut(Outer) && Shut(Inner),
                    DoorsClosed = lg && Access.TrueForAll(Shut),
                    GateClosed = lg && Gate.TrueForAll(Shut),
                    GateOpen = lg && Gate.TrueForAll(d => d.IsWorking && d.Status == DoorState.Open),
                    BayFull = lg && BayAir.TrueForAll(Full),
                    BayEmpty = lg && BayAir.TrueForAll(v => v.Depressurize && v.GetOxygenLevel() <= .001f),
                    Sealed = lg && BayAir.TrueForAll(v => v.CanPressurize),
                    Storage = HasStorage(),
                    Clear = lg && (!IssLaunch.Launching(Phase) || ThresholdClear(true)),
                    Supplies = !IssLaunch.Launching(Phase) || Missing() == ""
                };
            }
        }

        private string HandleBay(long playerIdentityId, string[] args)
        {
            int n;
            if (playerIdentityId <= 0 || args == null || args.Length != 2
                || !int.TryParse(args[0], out n) || n < 1 || n > 3) return Help;
            var b = _bays[n - 1];
            b.Read(_station, _ships[n - 1]);
            string cmd = args[1];
            bool pilot = b.PilotId == playerIdentityId;
            if (!Bay.Good(b.Pilot) || !b.Pilot.HasPlayerAccess(playerIdentityId))
                return "Poste de pilotage absent ou accès refusé.";
            if (cmd == "chutes")
            {
                if (!pilot || (Bay.Good(b.Plug) && b.Plug.Status == DockState.Connected))
                    return "Commande du pilote, en vol uniquement.";
                foreach (var c in b.Chutes) if (Bay.Good(c)) c.OpenDoor();
                return "Ouverture manuelle demandée. Vérifier les voiles.";
            }
            if (cmd == "flight")
            {
                if (!pilot || b.Connected || !Bay.Good(b.Plug) || b.Plug.Status == DockState.Connected)
                    return "Seul le pilote d’une capsule détachée peut engager le vol.";
                if (!b.ClearForFlight())
                    return "Vérifier le dégagement du pilote à 185 m et de la poupe à 170 m.";
                Bay.Engines(b.Hydrogen, true);
                b.Pilot.DampenersOverride = true;
                b.Phase = IssPhase.Close;
                b.Elapsed = 0;
                b.Operator = playerIdentityId;
                return "H₂ et amortisseurs actifs. Navigation manuelle.";
            }

            var s = b.Sense();
            if (cmd == "check")
            {
                string missing = b.Missing();
                return "H0" + n + " • " + b.Phase + (s.Connected ? " à quai" : " séparée")
                    + (s.BayFull ? " • baie en pression" : s.BayEmpty ? " • baie vide" : " • pression à vérifier")
                    + (s.CabinFull ? " • cabine OK" : " • vérifier cabine")
                    + (s.Storage ? "" : " • prévoir 3 000 L libres O₂ station")
                    + (missing.Length > 0 ? " • " + missing : " • réserves OK")
                    + " • " + Math.Ceiling(b.LoadedMass()) + " kg"
                    + (!s.Connected && Bay.Good(b.Dock) ? " • pilote à " + Math.Floor(b.Clearance()) + " m" : "");
            }
            if (!Bay.Good(b.Dock) || !b.Dock.HasPlayerAccess(playerIdentityId))
                return "Prise de station absente ou inaccessible.";
            if (!pilot)
            {
                var player = FindPlayer(p => p.IdentityId == playerIdentityId);
                if (player == null || player.Character == null ||
                    Vector3D.Distance(player.Character.GetPosition(), b.Dock.GetPosition()) > 45)
                    return "Approchez de la baie ou installez-vous au poste de pilotage.";
            }
            if (cmd == "cancel")
            {
                if (!s.Connected || b.Phase == IssPhase.Detach)
                    return "Annulation impossible après séparation.";
                if (!s.GateClosed && !b.ThresholdClear())
                    return "Dégager le seuil avant d’annuler.";
                b.Operator = playerIdentityId;
                b.Phase = IssPhase.Close;
                b.Elapsed = 0;
                return "Retour en pression demandé. Les accès restent verrouillés jusque-là.";
            }
            if (!s.Connected || !s.Equipment)
                return "Vérifier la paire de connecteurs, les portes et les évents.";
            if (cmd == "release")
            {
                if (!pilot || !IssLaunch.Release(b.Phase, s) || !(b.LoadedMass() <= 75000))
                    return "Séparation refusée. Vérifier pilote, portail, pression, masse et réserves.";
                foreach (var bat in b.Batteries) bat.ChargeMode = Charge.Auto;
                b.Reserve(false);
                foreach (var c in b.Chutes) { c.AutoDeployHeight = 1000; c.AutoDeploy = true; }
                b.Pilot.DampenersOverride = false;
                Bay.Engines(b.Ion, false);
                Bay.Engines(b.Hydrogen, false);
                b.Plug.PullStrength = 0;
                b.Phase = IssPhase.Detach;
                b.Elapsed = 0;
                b.Plug.Disconnect();
                return "Déverrouillage demandé. Attendre la confirmation des ions.";
            }
            if (b.Phase != IssPhase.Idle)
                return "Cycle en cours ou suspendu. Consulter check ou demander cancel.";
            if (!s.GateClosed || !s.BayFull)
                return "Baie hors pression ou portail ouvert. Demander cancel.";
            if (cmd == "enter" || cmd == "seal")
            {
                b.Operator = playerIdentityId;
                b.Elapsed = 0;
                b.Phase = cmd == "enter" ? IssPhase.Board : IssPhase.Transfer;
                return "Cycle du petit sas. Garder le casque fermé et attendre l’ouverture.";
            }
            if (cmd != "launch") return Help;
            if (!pilot || !b.Pilot.IsUnderControl) return "Installez-vous au poste de pilotage.";
            if (!b.Station.IsStatic || b.Pilot.GetNaturalGravity().LengthSquared() > .0001)
                return "Départ réservé à une station fixe hors gravité naturelle.";
            if (!s.CabinFull || !s.Storage) return "Vérifier cabine et capacité libre O₂ station (3 000 L).";
            string problem = b.Missing();
            if (problem.Length > 0) return problem;
            if (!(b.LoadedMass() <= 75000)) return "Masse chargée supérieure à 75 t.";
            foreach (var other in _bays)
                if (other != b && (IssLaunch.Launching(other.Phase) || other.Phase == IssPhase.Detach
                    || other.Phase == IssPhase.Depart || other.Phase == IssPhase.Close || other.Phase == IssPhase.Fill
                    || (other.Gate.Count == 10 && !other.Gate.TrueForAll(Bay.Shut))))
                    return "Finir le cycle de l’autre baie avant le départ.";
            b.Operator = playerIdentityId;
            b.Phase = IssPhase.Seal;
            b.Elapsed = 0;
            return "Isolement puis récupération de l’air. Attendre le feu vert avant release.";
        }

        private void TickBays()
        {
            if (!_panelsRegistered && Live(_station))
            {
                ScriptEvents.ButtonPressedTerminalName += PressBayPanel;
                _panelsRegistered = true;
            }
            _bayUpdate++;
            for (int i = 0; i < _bays.Length; i++)
            {
                var b = _bays[i];
                if (b.Station != _station || b.Ship != _ships[i] || _bayUpdate % 30 == i)
                    b.Read(_station, _ships[i]);
                if (b.Ship != null && !b.Ship.Closed && _bayUpdate % 6 == i) WarnPilot(b);
                if (b.Station != null && !b.Station.Closed) CycleBay(b);
            }
        }

        private void CycleBay(Bay b)
        {
            var s = b.Sense();
            if (Bay.Good(b.Inside))
            {
                var color = s.GateClosed && s.BayFull && b.Phase == IssPhase.Idle ? Color.LimeGreen : Color.Red;
                if (b.Inside.Color != color) b.Inside.Color = color;
            }
            if (Bay.Good(b.Outside))
            {
                var color = s.GateOpen && b.Phase == IssPhase.Ready ? Color.LimeGreen : Color.Red;
                if (b.Outside.Color != color) b.Outside.Color = color;
            }
            if (s.Connected)
            {
                Bay.Engines(b.Ion, false);
                Bay.Engines(b.Hydrogen, false);
                if (b.Phase != IssPhase.Detach) b.Reserve(true);
            }
            if (b.Phase == IssPhase.Idle)
            {
                if (s.GateClosed)
                    foreach (var d in b.Gate) Bay.Close(d);
                foreach (var d in b.Access)
                {
                    if (!s.BayFull || !s.GateClosed) Bay.Close(d);
                    else if (Bay.Good(d) && !d.Enabled) d.Enabled = true;
                }
                if (s.Connected)
                {
                    if (!s.BayFull || !s.GateClosed || !Bay.Shut(b.Inner)) Bay.Close(b.Outer);
                    if (!Bay.Shut(b.Outer)) Bay.Close(b.Inner);
                }
                return;
            }
            if (b.Phase == IssPhase.Depart)
            {
                // Le pilote choisit le moment d'activer le H₂, après les deux repères.
                if (!b.ClearForFlight()) Bay.Engines(b.Hydrogen, false);
                return;
            }
            IssPhase previous = b.Phase;
            IssPhase next = IssLaunch.Next(previous, s);
            // Seul effet de la temporisation : arrêter le cycle et demander une intervention.
            if (next == previous && ++b.Elapsed > 720) next = IssPhase.Hold;
            if (previous != next) b.Elapsed = 0;
            b.Phase = next;
            if (next == IssPhase.Hold)
            {
                foreach (var d in b.Access) Bay.Close(d);
                if (s.Connected && (s.GateClosed || b.ThresholdClear()))
                    foreach (var d in b.Gate) Bay.Close(d);
                if (s.GateClosed)
                    foreach (var v in b.BayAir)
                        if (Bay.Good(v) && v.Depressurize) v.Depressurize = false;
                if (previous != next)
                    Reply(b.Operator, "H0" + b.Number + " suspendue. Vérifier check, dégager le seuil puis demander cancel.");
                return;
            }
            if (previous == IssPhase.Board || previous == IssPhase.Transfer)
            {
                if (next == IssPhase.Idle)
                {
                    if (previous == IssPhase.Board)
                    {
                        foreach (var d in b.Access) Bay.Open(d);
                        Bay.Open(b.Outer);
                        Reply(b.Operator, "Entrer dans le petit sas puis demander seal.");
                    }
                    else
                    {
                        Bay.Open(b.Inner);
                        Reply(b.Operator, "Sas en pression. Rejoindre la cabine.");
                    }
                }
                else
                {
                    Bay.Close(b.Outer);
                    Bay.Close(b.Inner);
                    b.Lock.Enabled = true;
                    b.Lock.Depressurize = false;
                }
                return;
            }
            if (next == IssPhase.Idle)
            {
                if (s.Connected && s.LockFull && Bay.Shut(b.Outer)) b.Inner.Enabled = true;
                Reply(b.Operator, "H0" + b.Number + " en pression. Accès rétabli.");
                return;
            }
            if (next == IssPhase.Depart)
            {
                if (!Bay.Good(b.Plug) || b.Plug.Status == DockState.Connected || !s.Pilot)
                {
                    b.Phase = IssPhase.Hold;
                    Reply(b.Operator, "Vérifier la séparation et les commandes ioniques au terminal.");
                    return;
                }
                b.Plug.Enabled = false;
                b.Inner.Enabled = true;
                b.Outer.Enabled = true;
                Bay.Engines(b.Ion, true);
                Reply(b.Operator, "Ions actifs. Sortir à 1 m/s puis 5 m/s maximum. Demander flight à 185 m.");
                return;
            }
            foreach (var d in b.Access) Bay.Close(d);
            if (s.Connected)
            {
                Bay.Close(b.Inner);
                Bay.Close(b.Outer);
            }
            if (next == IssPhase.Close || next == IssPhase.Fill)
            {
                if (s.GateClosed || b.ThresholdClear()) foreach (var d in b.Gate) Bay.Close(d);
                if (next == IssPhase.Fill && s.GateClosed)
                    foreach (var v in b.BayAir) v.Depressurize = false;
            }
            if (next == IssPhase.Drain)
                foreach (var v in b.BayAir) v.Depressurize = true;
            if (next == IssPhase.Open)
                foreach (var d in b.Gate) Bay.Open(d);
            if (next == IssPhase.Ready && previous != next)
                Reply(b.Operator, "Portail ouvert. Contrôler la voie, puis /iss bay " + b.Number + " release.");
        }

        private void WarnPilot(Bay b)
        {
            if (!Bay.Good(b.Pilot)) return;
            string alert = "";
            if (b.H2.Count != 2 || b.H2.Exists(t => !Bay.Good(t) || t.FilledRatio <= .35)) alert += " H₂";
            if (b.O2.Count != 2 || b.O2.Exists(t => !Bay.Good(t) || t.FilledRatio <= .40)) alert += " O₂";
            if (b.Batteries.Count != 6 || b.Batteries.Exists(t => !Bay.Good(t)
                || t.CurrentStoredPower <= .30 * t.MaxStoredPower)) alert += " batteries";
            if (!Bay.Shut(b.Inner) || !Bay.Shut(b.Outer)) alert += " sas ouvert";
            double altitude;
            if (!b.Connected && b.Pilot.TryGetPlanetElevation(Sandbox.ModAPI.Ingame.MyPlanetElevation.Surface, out altitude)
                && altitude <= 3000) alert += " altitude ≤ 3 000 m";
            if (b.Alert == alert) return;
            b.Alert = alert;
            if (Bay.Good(b.Light))
            {
                b.Light.Color = alert.Length > 0 ? Color.Red : Color.White;
                b.Light.BlinkIntervalSeconds = alert.Length > 0 ? 1f : 0f;
                b.Light.Enabled = true;
            }
            if (Bay.Good(b.Sound))
            {
                if (alert.Length == 0) b.Sound.Stop();
                else if (b.Sound.IsSoundSelected) b.Sound.Play();
            }
            if (alert.Length > 0) Reply(b.PilotId, "CS0" + b.Number + " • alerte" + alert);
        }
    }
}
