using System;
using System.Collections.Generic;
using System.Text;
using DonJThermal.Integration;
using Sandbox.Definitions;
using Sandbox.Game.Entities;
using Sandbox.ModAPI;
using SpaceEngineers.Game.ModAPI;
using VRage.Game;
using VRage.Game.Components;
using VRage.Game.ModAPI;
using VRage.ModAPI;
using VRage.Utils;
using VRageMath;
using ConnectorState = Sandbox.ModAPI.Ingame.MyShipConnectorStatus;

namespace DonJThermal.ISS
{
    [MySessionComponentDescriptor(MyUpdateOrder.AfterSimulation)]
    public sealed partial class IssSession : MySessionComponentBase
    {
        private const string Prefab = "DonJ_ISS_R04";
        private const string Registry = "DonJ_ISS_R04_Grids";
        private const string Trigger = "ISS-prepare.txt";
        private const ushort Channel = 49163;
        private const string Help = "/iss deploy (admin) · /iss gps · /iss status · /iss bay 1, 2 ou 3 suivi de check, enter, seal, launch, cancel, release, flight ou chutes · /iss eva f, z, r, o, j, i ou s suivi de check, out, in ou cancel";
        private readonly string[] _gridNames = { "ISS R04", "ISS CS01 Aurore", "ISS CS02 Boréale", "ISS CS03 Solstice" };
        private readonly IMyCubeGrid[] _ships = new IMyCubeGrid[3];
        private readonly IMyShipConnector[] _ports = new IMyShipConnector[3];
        private readonly IMyShipConnector[] _plugs = new IMyShipConnector[3];
        private readonly List<IMyCubeGrid> _spawned = new List<IMyCubeGrid>();
        private IMyCubeGrid _station;
        private IMyAirVent _unity;
        private IMyMultiplayer _network;
        private long _preparedOwner, _requester, _characterId;
        private bool _server, _active, _initialized, _claimed, _spawning, _callback, _boarding;
        private int _frames, _deadline, _lastStage;
        private string _status = "Initialisation.";
        private Vector3D _initialPosition;

        public override void BeforeStart()
        {
            if (MyAPIGateway.Session == null)
                return;
            _server = MyAPIGateway.Session.IsServer;
            _network = MyAPIGateway.Multiplayer;
            if (_network != null)
                _network.RegisterSecureMessageHandler(Channel, ReceiveIss);
            if (!MyAPIGateway.Utilities.IsDedicated)
                MyAPIGateway.Utilities.MessageEntered += Chat;
            _active = true;
        }

        protected override void UnloadData()
        {
            DetachBayPanels();
            _active = false;
            if (_network != null)
                _network.UnregisterSecureMessageHandler(Channel, ReceiveIss);
            if (MyAPIGateway.Utilities != null && !MyAPIGateway.Utilities.IsDedicated)
                MyAPIGateway.Utilities.MessageEntered -= Chat;
        }

        private void Chat(string message, ref bool sendToOthers)
        {
            if (!_active || !IssDeployment.IsCommand(message))
                return;
            sendToOthers = false;
            byte[] data = Encoding.UTF8.GetBytes(message);
            if (data.Length > IssDeployment.RequestBytes)
                MyAPIGateway.Utilities.ShowMessage("ISS", Help);
            else if (_server)
                Command(MyAPIGateway.Session.Player, message);
            else if (_network != null)
                _network.SendMessageToServer(Channel, data, true);
        }

        private void ReceiveIss(ushort channel, byte[] packet, ulong sender, bool fromServer)
        {
            if (!_active || channel != Channel || packet == null || packet.Length == 0)
                return;
            if (!_server)
            {
                if (fromServer && packet.Length <= 4096)
                    MyAPIGateway.Utilities.ShowMessage("ISS", Encoding.UTF8.GetString(packet));
                return;
            }
            if (fromServer || sender == 0 || packet.Length > IssDeployment.RequestBytes)
                return;
            string message = Encoding.UTF8.GetString(packet);
            if (IssDeployment.IsCommand(message))
                Command(FindPlayer(p => p.SteamUserId == sender), message);
        }

        private static IMyPlayer FindPlayer(Func<IMyPlayer, bool> predicate)
        {
            var players = new List<IMyPlayer>();
            MyAPIGateway.Players.GetPlayers(players, p => !p.IsBot && predicate(p));
            return players.Count == 1 ? players[0] : null;
        }

        private void Reply(long identityId, string text)
        {
            if (identityId == 0 || string.IsNullOrEmpty(text))
                return;
            var local = MyAPIGateway.Session.Player;
            if (local != null && local.IdentityId == identityId)
                MyAPIGateway.Utilities.ShowMessage("ISS", text);
            else if (_network != null)
            {
                ulong recipient = MyAPIGateway.Players.TryGetSteamId(identityId);
                if (recipient != 0)
                    _network.SendMessageTo(Channel, Encoding.UTF8.GetBytes(text), recipient, true);
            }
        }

        private void Command(IMyPlayer player, string message)
        {
            if (player == null || player.IsBot || player.IdentityId == 0)
                return;
            long owner = player.IdentityId;
            try
            {
                string[] words = message.Trim().ToLowerInvariant().Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
                if (words.Length == 4 && words[1] == "eva")
                {
                    Reply(owner, !_initialized || _spawning || !Live(_station) ? _status :
                        HandleEva(owner, words[2], words[3]));
                    return;
                }
                if (words.Length == 4 && words[1] == "bay")
                {
                    Reply(owner, !_initialized || _spawning ? _status :
                        HandleBay(owner, new[] { words[2], words[3] }));
                    return;
                }
                switch (words.Length == 2 ? words[1] : "")
                {
                    case "status":
                        Reply(owner, _status + (Live(_station) ? " " + StationStatus(false) : ""));
                        return;
                    case "gps":
                        if (Live(_station))
                            AddGps(owner, "ISS R04 • Unity", _station.GridIntegerToWorld(Vector3I.Zero));
                        Reply(owner, Live(_station) ? "Repère Unity disponible." : "Station introuvable.");
                        return;
                    case "deploy":
                        var session = MyAPIGateway.Session;
                        bool host = session.Player != null && session.Player.IdentityId == owner;
                        bool admin = session.IsUserAdmin(player.SteamUserId);
                        if (IssDeployment.CanDeploy(host, admin, _initialized, _claimed, _preparedOwner))
                            Deploy(player, false);
                        else
                            Reply(owner, host || admin ? _status : "Déploiement réservé à l’hôte et aux administrateurs.");
                        return;
                    default:
                        Reply(owner, Help);
                        return;
                }
            }
            catch (Exception e)
            {
                Report("Commande interrompue.", e);
                Reply(owner, "Commande interrompue, voir le journal du jeu.");
            }
        }

        public override void UpdateAfterSimulation()
        {
            if (!_server || !_active || ++_frames % 10 != 0 || _frames < 120)
                return;
            try
            {
                if (!_initialized)
                    InitializeWorld();
                if (_preparedOwner != 0 && _frames % 60 == 0)
                {
                    // L'icône Steam peut préfixer le nom affiché de Val.
                    // Seule l'identité de la copie préparée est déterminante.
                    var pilot = FindPlayer(p => p.IdentityId == _preparedOwner);
                    if (OnFoot(pilot))
                    {
                        _preparedOwner = 0;
                        Deploy(pilot, true);
                    }
                }
                if (_spawning)
                    FinishDeployment();
                else if (Live(_station) || Live(_ships[0]) || Live(_ships[1]) || Live(_ships[2]))
                    TickBays();
                if (!_spawning && Live(_station) && _frames % 30 == 0)
                    TickAirlocks();
                if (_nextReport != 0 && _frames >= _nextReport && Live(_station))
                {
                    InstallSigns();
                    Log(StationStatus(true));
                    _nextReport = 0;
                }
            }
            catch (Exception e)
            {
                _active = false;
                Report("Composant ISS suspendu, aucune recréation automatique.", e);
                Reply(_requester, _status);
            }
        }

        private static bool Live(IMyEntity entity)
        {
            return entity != null && !entity.Closed && !entity.MarkedForClose;
        }

        private static bool OnFoot(IMyPlayer player)
        {
            return player != null && Live(player.Character) && !player.Character.IsDead
                && player.Character.Parent == null && player.Character.Physics != null;
        }

        // Les variables de session sont sérialisées avec les grilles dans la
        // sauvegarde. Quitter sans sauvegarder n'acquitte donc pas le déploiement.
        private void InitializeWorld()
        {
            var api = MyAPIGateway.Utilities;
            string record;
            _claimed = api.GetVariable(Registry, out record);
            long[] ids;
            if (IssDeployment.ReadIds(record, out ids))
            {
                for (int i = 0; i < ids.Length; i++)
                {
                    IMyEntity entity;
                    if (MyAPIGateway.Entities.TryGetEntityById(ids[i], out entity))
                        Bind(i, entity as IMyCubeGrid);
                }
            }
            else
            {
                var candidates = new HashSet<IMyEntity>();
                MyAPIGateway.Entities.GetEntities(candidates, entity => entity is IMyCubeGrid
                    && Array.IndexOf(_gridNames, ((IMyCubeGrid)entity).CustomName) >= 0);
                if (candidates.Count != 0)
                {
                    _claimed = true;
                    if (BindNamed(candidates))
                        Remember();
                }
            }
            _initialized = true;
            if (_claimed)
            {
                Report(Live(_station) ? "ISS enregistrée." : "Déploiement déjà enregistré ou incomplet. Aucune duplication.");
                return;
            }
            string world = MyAPIGateway.Session.Name;
            if (world == IssDeployment.PreparedWorld && api.FileExistsInWorldStorage(Trigger, typeof(ThermalSession)))
            {
                using (var file = api.ReadFileInWorldStorage(Trigger, typeof(ThermalSession)))
                    _preparedOwner = IssDeployment.PreparedOwner(world, file.ReadToEnd().Trim());
            }
            _status = _preparedOwner == 0 ? "Aucune ISS enregistrée." : "En attente de Val à pied.";
            if (world == IssDeployment.PreparedWorld)
                Report(_preparedOwner != 0 ? _status : "Préparation absente ou identité invalide.");
        }

        private void Bind(int i, IMyCubeGrid grid)
        {
            if (i == 0)
            {
                _station = grid;
                _nextReport = _frames + 900;
            }
            else
                _ships[i - 1] = grid;
        }

        private int _nextReport;

        private void InstallSigns()
        {
            // Je laisse les textes personnalisés des joueurs intacts.
            foreach (var panel in _station.GetFatBlocks<IMyTextPanel>())
            {
                if (!String.IsNullOrEmpty(panel.GetText())) continue;
                string text;
                switch (panel.CustomName)
                {
                    case "ISS Destiny | Sciences":
                        text = "ISS    /    DESTINY\n\nAVANT    Harmony, laboratoires\nARRIÈRE  Unity, Zarya\n\nOBSERVATION\nCupola   via Tranquility\nZvezda   via Zarya\n\n/iss status     /iss gps";
                        break;
                    case "ISS Columbus | Biologie":
                        text = "ISS    /    COLUMBUS\n\nH01   AURORE    4 places\n\n1   Casque fermé\n2   /iss bay 1 check\n3   /iss bay 1 enter\n4   Dans le sas   /iss bay 1 seal";
                        break;
                    case "ISS Columbus | Physique":
                        text = "ISS    /    ÉVACUATION\n\n01   Aurore      Columbus\n02   Boréale     Leonardo\n03   Solstice    Zvezda\n\nRetour à Unity par Harmony\net Destiny";
                        break;
                    default:
                        if (!panel.CustomData.StartsWith("ISS=sign:", StringComparison.Ordinal)) continue;
                        string code = panel.CustomData.Substring(9);
                        text = panel.CustomName.ToUpperInvariant() + "\n________________________\n\n" + Directions(code);
                        break;
                }
                panel.ContentType = VRage.Game.GUI.TextPanel.ContentType.TEXT_AND_IMAGE;
                panel.FontSize = .75f;
                panel.TextPadding = 6f;
                panel.FontColor = new Color(199, 236, 255);
                panel.BackgroundColor = new Color(6, 21, 40);
                panel.WriteText(text);
            }
        }

        private static string Directions(string code)
        {
            switch (code)
            {
                case "U": return "AVANT    Destiny  /  Harmony\nARRIÈRE  Zarya  /  Zvezda\nBÂBORD   Tranquility  /  Cupola\nTRIBORD  Quest  /  sortie EVA\n\nSECOURS  01 Columbus\n02 Leonardo    03 Zvezda";
                case "D": return "LABORATOIRE    01\nKit de survie et atelier\n\nHarmony  /  Columbus   H01\nUnity  /  Leonardo   H02";
                case "H": return "COUCHETTES   01 - 04\n\nBâbord   Kibō\nTribord   Columbus  /  H01\nAvant   IDA-2    Haut   IDA-3";
                case "K": return "LABORATOIRE    JAXA\n\nHaut   ELM-PS\nTribord   Harmony  /  H01";
                case "E": return "STOCKS    JAXA\n\nDescendre vers Kibō\npuis Harmony";
                case "C": return "LABORATOIRE    ESA\n\nH01   AURORE\n4 places, pilote compris\n\n/iss bay 1 check";
                case "T": return "AIR    BANC A\n\nDescendre vers Cupola\nAvant   Leonardo  /  H02\nTribord   Unity";
                case "L": return "CUISINE  /  VIVRES\nCultures et compost\n\nH02   BORÉALE\n/iss bay 2 check";
                case "B": return "RÉSERVE DE SECOURS\n\nAvant   Tranquility\npuis Leonardo  /  H02";
                case "Q": return "PRÉPARATION EVA\n\nEntrer dans Quest équipage.\nFermer le casque.\n/iss eva s out";
                case "P": return "TRANSFERT\n\nAvant    Unity\nArrière   Zarya  /  H03";
                case "A": return "GLACE  /  FRET\n\nDescendre vers Rassvet\nArrière   Zvezda  /  H03";
                case "W": return "AIR    BANC B\nCOUCHETTES   05 - 06\nCAMÉRAS   POSTE 02\n\nH03   SOLSTICE\n/iss bay 3 check";
                case "N": return "LABORATOIRE    MLM\nCOUCHETTE    07\n\nHaut   Zvezda  /  H03\nBas   Prichal";
                default: return "SAS    EVA\nFermer le casque\n\nSortie    /iss eva " + code.ToLowerInvariant()
                    + " out\nRetour   /iss eva " + code.ToLowerInvariant() + " in\nÉtat       /iss eva " + code.ToLowerInvariant() + " check";
            }
        }

        // Je relève les valeurs réellement exposées par les blocs, y compris si une
        // partie du circuit a été endommagée depuis la sauvegarde précédente.
        private string StationStatus(bool details)
        {
            if (details) LogBayReadiness();
            double oxygen = 0, hydrogen = 0, batteries = 0;
            int total = 0, ok = 0, docked = 0;
            var problem = new StringBuilder();
            foreach (var vent in _station.GetFatBlocks<IMyAirVent>())
            {
                total++;
                if (vent.IsWorking && vent.CanPressurize && vent.GetOxygenLevel() >= .99f)
                    ok++;
                else
                {
                    if (details) Log(vent.CustomName + " " + vent.Position + " O2=" + vent.GetOxygenLevel()
                        + " étanche=" + vent.CanPressurize + " actif=" + vent.IsWorking);
                    if (problem.Length < 100) problem.Append(" · ").Append(vent.CustomName);
                }
            }
            foreach (var tank in _station.GetFatBlocks<IMyGasTank>())
            {
                if (tank.CustomData == "ISS=ISS:o2") oxygen += tank.Capacity * tank.FilledRatio;
                else if (tank.BlockDefinition.SubtypeName == "LargeHydrogenTankSmall") hydrogen += tank.Capacity * tank.FilledRatio;
            }
            foreach (var battery in _station.GetFatBlocks<IMyBatteryBlock>())
                batteries += battery.CurrentStoredPower;
            if (details)
            {
                int cameras = 0, solar = 0;
                double power = 0;
                foreach (var cell in _station.GetFatBlocks<IMySolarPanel>())
                {
                    if (cell.IsFunctional) solar++;
                    power += cell.MaxOutput;
                }
                foreach (var camera in _station.GetFatBlocks<IMyCameraBlock>())
                    if (camera.IsWorking) cameras++;
                Log("Caméras de station actives " + cameras + ", panneaux fonctionnels " + solar
                    + ", solaire disponible " + Math.Round(power, 3) + " MW.");
            }
            for (int i = 0; i < _ships.Length; i++)
            {
                if (!Live(_ships[i])) continue;
                var port = FindDock(_station, "ISS=H0" + (i + 1) + ":dock");
                var plug = FindDock(_ships[i], "ISS=CS0" + (i + 1) + ":dock");
                if (Live(port) && Live(plug) && port.Status == ConnectorState.Connected && port.OtherConnector == plug)
                    docked++;
                if (!details) continue;
                var report = new StringBuilder(_ships[i].CustomName);
                foreach (var vent in _ships[i].GetFatBlocks<IMyAirVent>())
                    report.Append(" ").Append(vent.CustomData).Append("=").Append(vent.GetOxygenLevel());
                foreach (var tank in _ships[i].GetFatBlocks<IMyGasTank>())
                    report.Append(" ").Append(tank.CustomData).Append("=").Append(tank.FilledRatio);
                Log(report.ToString());
            }
            return "Évents à 99 % ou plus " + ok + "/" + total + " · O₂ " + (int)oxygen
                + " L · H₂ " + (int)hydrogen + " L · " + Math.Round(batteries, 2)
                + " MWh · capsules amarrées " + docked + "/3" + problem;
        }

        private bool BindNamed(IEnumerable<IMyEntity> entities)
        {
            var grids = new IMyCubeGrid[IssDeployment.GridCount];
            foreach (var entity in entities)
            {
                var grid = entity as IMyCubeGrid;
                if (!Live(grid))
                    return false;
                int index = Array.IndexOf(_gridNames, grid.CustomName);
                if (index < 0 || grids[index] != null || (index == 0) != (grid.GridSizeEnum == MyCubeSize.Large))
                    return false;
                grids[index] = grid;
            }
            for (int i = 0; i < grids.Length; i++)
                if (grids[i] == null)
                    return false;
            for (int i = 0; i < grids.Length; i++)
                Bind(i, grids[i]);
            return true;
        }

        private void Remember()
        {
            MyAPIGateway.Utilities.SetVariable(Registry, _station.EntityId + "," + _ships[0].EntityId
                + "," + _ships[1].EntityId + "," + _ships[2].EntityId);
        }

        private void Deploy(IMyPlayer player, bool auto)
        {
            _requester = player.IdentityId;
            if (!OnFoot(player))
            {
                Reply(_requester, "Quitter le siège avant de déployer l’ISS.");
                return;
            }
            var character = player.Character;
            _initialPosition = character.GetPosition();
            _characterId = character.EntityId;
            var objects = new HashSet<IMyEntity>();
            MyAPIGateway.Entities.GetEntities(objects, e => e is MyPlanet || e is IMyCubeGrid);
            Vector3D origin, forward, up;
            string error = CheckLocation(objects, character, auto, out origin, out forward, out up)
                ?? CheckLimits(objects, _requester);
            if (error != null)
            {
                Report(error);
                Reply(_requester, error);
                return;
            }
            // Le verrou précède le lancement asynchrone, y compris si deux
            // administrateurs envoient la commande dans la même frame.
            _claimed = _spawning = true;
            _boarding = auto;
            _deadline = _frames + 10800;
            MyAPIGateway.Utilities.SetVariable(Registry, IssDeployment.Pending);
            AddGps(_requester, "ISS R04 • Départ", _initialPosition);
            Report("Déploiement des quatre grilles en cours.");
            Log("Origine visée " + origin + ", axe vers le nadir " + forward + ".");
            Reply(_requester, _status);
            MyAPIGateway.PrefabManager.SpawnPrefab(_spawned, Prefab, origin, (Vector3)forward,
                (Vector3)up, Vector3.Zero, Vector3.Zero, null,
                SpawningOptions.UseGridOrigin | SpawningOptions.SetAuthorship, _requester, true,
                () => { if (_active) _callback = true; });
        }

        private string CheckLocation(HashSet<IMyEntity> objects, IMyCharacter character, bool auto,
            out Vector3D position, out Vector3D forward, out Vector3D up)
        {
            var settings = MyAPIGateway.Session.SessionSettings;
            position = _initialPosition + character.WorldMatrix.Forward * 750;
            forward = character.WorldMatrix.Forward;
            up = character.WorldMatrix.Up;
            MyPlanet closest = null;
            double distance = double.MaxValue;
            foreach (var entity in objects)
            {
                var grid = entity as IMyCubeGrid;
                if (grid != null && Array.IndexOf(_gridNames, grid.CustomName) >= 0)
                    return "Une grille de l’ISS est déjà présente.";
                var planet = entity as MyPlanet;
                if (!Live(planet) || planet.Generator == null)
                    continue;
                if (auto && planet.Generator.Id.SubtypeName.IndexOf("Venus", StringComparison.OrdinalIgnoreCase) < 0)
                    continue;
                double d = Vector3D.DistanceSquared(entity.WorldAABB.Center, _initialPosition);
                if (d < distance)
                {
                    closest = planet;
                    distance = d;
                }
            }
            if (auto && closest == null)
                return "Vénus introuvable, déploiement suspendu.";
            if (auto || Gravity(_initialPosition))
            {
                if (closest == null || distance < 1)
                    return "Centre planétaire indisponible.";
                // +Z est le zénith de la maquette. La face avant locale (−Z)
                // regarde la planète, même si sa position diffère de l'origine.
                // Le XML du voxel fournit son coin. Dans le monde chargé, la
                // boîte englobante décrit le volume entier de la planète.
                Vector3D center = ((IMyEntity)closest).WorldAABB.Center;
                Log("Centre runtime " + center + ", matrice " + closest.WorldMatrix.Translation
                    + ", rayon moyen " + closest.AverageRadius + " m.");
                forward = Vector3D.Normalize(center - _initialPosition);
                up = Vector3D.CalculatePerpendicularVector(forward);
                position = auto ? center - forward * (closest.AverageRadius + 30000)
                    : _initialPosition - forward * 30000;
            }
            const double clearance = 350;
            if (MyAPIGateway.Entities.IsWorldLimited()
                && position.Length() + clearance >= MyAPIGateway.Entities.WorldSafeHalfExtent())
                return "L’ISS dépasserait les limites du monde.";
            if (!settings.EnableOxygen || !settings.EnableOxygenPressurization)
                return "Activer l’oxygène et la pressurisation du monde.";
            if (Gravity(position) || Gravity(position + forward * clearance) || Gravity(position - forward * clearance))
                return "La zone est encore sous gravité naturelle.";
            var zone = new BoundingSphereD(position, clearance);
            if (MyAPIGateway.Entities.IsSpherePenetrating(ref zone))
                return "Il faut un rayon libre de 350 m.";
            return null;
        }

        private static bool Gravity(Vector3D position)
        {
            float interference;
            return MyAPIGateway.Physics.CalculateNaturalGravityAt(position, out interference).LengthSquared() > 0.000001;
        }

        private static string CheckLimits(HashSet<IMyEntity> entities, long owner)
        {
            var session = MyAPIGateway.Session;
            var settings = session.SessionSettings;
            var mode = settings.BlockLimitsEnabled;
            if (mode == MyBlockLimitsEnabledEnum.NONE)
                return null;
            var faction = session.Factions.TryGetPlayerFaction(owner);
            if (mode == MyBlockLimitsEnabledEnum.PER_FACTION && faction == null)
                return "Rejoindre une faction pour disposer d’un budget PCU.";
            int limit = MyObjectBuilder_SessionSettings.GetInitialPCU(settings);
            int blocks = 0;
            long pcu = 0;
            var list = new List<IMySlimBlock>();
            foreach (var entity in entities)
            {
                var grid = entity as IMyCubeGrid;
                if (!Live(grid))
                    continue;
                list.Clear();
                grid.GetBlocks(list);
                foreach (var block in list)
                {
                    if (block.BuiltBy == owner)
                        blocks++;
                    if (mode == MyBlockLimitsEnabledEnum.PER_PLAYER && block.BuiltBy != owner)
                        continue;
                    if (mode == MyBlockLimitsEnabledEnum.PER_FACTION && !faction.IsMember(block.BuiltBy))
                        continue;
                    var definition = block.BlockDefinition as MyCubeBlockDefinition;
                    if (definition != null)
                        pcu += definition.PCU;
                }
            }
            return IssDeployment.Fits(settings.MaxGridSize, IssCost.MaxGrid, settings.MaxBlocksPerPlayer,
                blocks, IssCost.Blocks, limit, pcu, IssCost.PCU) ? null :
                "Limite de blocs ou de PCU insuffisante. Prévoir " + IssCost.PCU + " PCU et "
                + IssCost.Blocks + " blocs, dont " + IssCost.MaxGrid + " sur la station.";
        }

        private void FinishDeployment()
        {
            if (_frames >= _deadline)
            {
                _spawning = false;
                Report("Délai dépassé. " + _status + " Aucun déplacement ni second déploiement.");
                Reply(_requester, _status);
                return;
            }
            if (_callback)
            {
                _callback = false;
                Log("Fin de création du préfabriqué, grilles renvoyées = " + _spawned.Count + ".");
                if (!BindNamed(_spawned))
                {
                    _spawning = false;
                    Report("Grilles incomplètes ou ambiguës. Contrôler le préfabriqué.");
                    Reply(_requester, _status);
                    return;
                }
                Remember();
                if (!_station.IsStatic)
                    _station.IsStatic = true;
                Log("Unity " + _station.GridIntegerToWorld(Vector3I.Zero) + ", statique = " + _station.IsStatic + ".");
                AddGps(_requester, "ISS R04 • Unity", _station.GridIntegerToWorld(Vector3I.Zero));
                foreach (var vent in _station.GetFatBlocks<IMyAirVent>())
                    if (vent.CustomData == "ISS=Unity:vent")
                        _unity = vent;
                for (int i = 0; i < _ships.Length; i++)
                {
                    _ports[i] = FindDock(_station, "ISS=H0" + (i + 1) + ":dock");
                    _plugs[i] = FindDock(_ships[i], "ISS=CS0" + (i + 1) + ":dock");
                }
            }
            if (!Live(_station) || !_station.IsStatic)
                return;
            bool linked = true;
            bool diagnostic = _frames >= _lastStage;
            for (int i = 0; i < _ships.Length; i++)
            {
                var port = _ports[i];
                var plug = _plugs[i];
                if (!Live(_ships[i]) || _ships[i].IsStatic || !Live(port) || !Live(plug))
                {
                    if (diagnostic)
                    {
                        _lastStage = _frames + 600;
                        Report("H0" + (i + 1) + " en attente. Petite grille dynamique et deux prises requises.");
                    }
                    return;
                }
                if (port.Status == ConnectorState.Connected && port.OtherConnector == plug)
                    continue;
                linked = false;
                if (diagnostic)
                    Log("H0" + (i + 1) + " " + port.Status + " / " + plug.Status
                        + ", écart des centres " + Vector3D.Distance(port.GetPosition(), plug.GetPosition()) + " m.");
                if (port.Status == ConnectorState.Connectable && plug.Status == ConnectorState.Connectable
                    && Vector3D.DistanceSquared(port.GetPosition(), plug.GetPosition()) < 6.25
                    && (port.OtherConnector == null || port.OtherConnector == plug)
                    && (plug.OtherConnector == null || plug.OtherConnector == port))
                    port.Connect();
            }
            if (!linked)
            {
                _status = "Amarrage en attente.";
                if (diagnostic)
                    _lastStage = _frames + 600;
                return;
            }
            if (_boarding)
            {
                const string pressurizing = "Trois capsules amarrées, attente de pressurisation d’Unity.";
                if (_status != pressurizing)
                {
                    Report(pressurizing);
                    _lastStage = _frames;
                }
                if (!BoardUnity())
                    return;
            }
            _spawning = false;
            Report("ISS déployée. Trois capsules amarrées." + (_boarding ? " Bienvenue dans Unity." : " Voir /iss gps."));
            Reply(_requester, _status);
        }

        private static IMyShipConnector FindDock(IMyCubeGrid grid, string role)
        {
            foreach (var dock in grid.GetFatBlocks<IMyShipConnector>())
                if (dock.CustomData == role)
                    return dock;
            return null;
        }

        private bool BoardUnity()
        {
            bool diagnostic = _frames >= _lastStage;
            if (diagnostic)
                _lastStage = _frames + 600;
            if (!Live(_unity) || _station.GasSystem == null)
            {
                if (diagnostic)
                    Log("Évent Unity ou réseau de gaz indisponible.");
                return false;
            }
            var player = FindPlayer(p => p.IdentityId == _requester);
            var unity = _station.GridIntegerToWorld(Vector3I.Zero);
            var gas = _station.GasSystem.GetOxygenBlock(unity);
            bool airtight = _station.IsRoomAtPositionAirtight(Vector3I.Zero);
            bool present = OnFoot(player) && player.Character.EntityId == _characterId;
            float roomLevel = gas == null ? 0 : gas.OxygenLevel(_station.GridSize);
            if (diagnostic)
                Log("Unity étanche = " + airtight + ", O2 évent = " + _unity.GetOxygenLevel()
                    + ", O2 arrivée = " + roomLevel + ", personnage initial à pied = " + present + ".");
            if (!IssDeployment.CanBoard(airtight, _station.GetCubeBlock(Vector3I.Zero) == null, present,
                _unity.IsWorking && _unity.CanPressurize && !_unity.Depressurize, _unity.GetOxygenLevel(), roomLevel))
                return false;
            var occupied = new BoundingSphereD(unity, 1.15);
            if (MyAPIGateway.Entities.IsSpherePenetrating(ref occupied))
            {
                if (diagnostic)
                    Log("Le point d’arrivée dans Unity est occupé.");
                return false;
            }
            // L'origine du personnage est aux pieds, l'origine Unity au centre de la cellule.
            var matrix = _station.WorldMatrix;
            player.Character.Physics.LinearVelocity = Vector3.Zero;
            player.Character.Teleport(MatrixD.CreateWorld(unity + 1.05 * matrix.Forward, matrix.Up, matrix.Backward), null, true);
            return true;
        }

        private static void AddGps(long owner, string name, Vector3D position)
        {
            var gps = MyAPIGateway.Session.GPS;
            foreach (var item in gps.GetGpsList(owner))
            {
                if (item.Name != name || Vector3D.DistanceSquared(item.Coords, position) > 1)
                    continue;
                gps.SetShowOnHud(owner, item, true);
                return;
            }
            gps.AddGps(owner, gps.Create(name, "ISS • R04", position, true, false));
        }

        private void Report(string message, Exception error = null)
        {
            _status = message;
            Log(message + (error == null ? "" : " " + error));
        }

        private static void Log(string text)
        {
            MyLog.Default.WriteLineAndConsole("[DonJ ISS] " + text);
        }
    }
}
