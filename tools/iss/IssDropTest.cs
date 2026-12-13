using System;
using System.Collections.Generic;
using Sandbox.Game.Entities;
using Sandbox.ModAPI;
using SpaceEngineers.Game.ModAPI;
using VRage.Game;
using VRage.Game.Components;
using VRage.Game.ModAPI;
using VRage.ModAPI;
using VRage.Utils;
using VRageMath;

namespace DonJISSDropTest
{
    [MySessionComponentDescriptor(MyUpdateOrder.AfterSimulation)]
    public sealed class IssDropTest : MySessionComponentBase
    {
        private readonly List<IMyCubeGrid> spawned = new List<IMyCubeGrid>();
        private readonly List<IMyParachute> chutes = new List<IMyParachute>();
        private readonly List<IMyLandingGear> pads = new List<IMyLandingGear>();
        private MyPlanet earth;
        private Vector3D zenith;
        private IMyCubeGrid ship;
        private int frame, start, resting, opened, closed;
        private bool sent, ready, done;
        private double approach;

        private static void Log(string message)
        {
            MyLog.Default.WriteLineAndConsole("[DonJ ISS DROP] " + message);
        }

        public override void UpdateAfterSimulation()
        {
            if (done || ++frame < 180 || MyAPIGateway.Session == null) return;
            try
            {
                var session = MyAPIGateway.Session;
                if (!session.IsServer || session.Name != "ISS - Test Terre" || session.SessionSettings.AutoSaveInMinutes != 0)
                {
                    done = true;
                    return;
                }
                if (!sent)
                {
                    if (session.Player == null || session.Player.Character == null) return;
                    sent = true;
                    start = frame;
                    Release(session.Player.Character.GetPosition(), session.Player.IdentityId);
                }
                else if (ship == null)
                {
                    if (ready && spawned.Count == 1 && spawned[0].Physics != null) Begin();
                    else if (frame - start > 3600) Stop("Échec de création de la grille.");
                }
                else Measure();
            }
            catch (Exception e) { Stop("ERREUR " + e.ToString()); }
        }

        private void Stop(string reason)
        {
            done = true;
            Log("FIN " + reason);
        }

        private void Release(Vector3D player, long owner)
        {
            var all = new HashSet<IMyEntity>();
            MyAPIGateway.Entities.GetEntities(all, e => e is MyPlanet || e is IMyCubeGrid || e is IMyCharacter);
            foreach (var e in all)
            {
                var planet = e as MyPlanet;
                if (planet != null && planet.Generator != null && planet.Generator.Id.SubtypeName == "EarthLike")
                    earth = planet;
                var g = e as IMyCubeGrid;
                if (g != null && g.CustomName == "Aurore - Essai Terre")
                {
                    Stop("Aurore existe déjà.");
                    return;
                }
            }
            if (earth == null) { Stop("EarthLike introuvable."); return; }
            Vector3D center = ((IMyEntity)earth).WorldAABB.Center;
            Vector3D radial = Vector3D.Normalize(player - center);
            Vector3D x = Vector3D.CalculatePerpendicularVector(radial);
            Vector3D y = Vector3D.Cross(radial, x);
            double best = 2.5;
            Vector3D ground = Vector3D.Zero;
            // Je cherche un terrain peu incliné et un couloir de 120 m de diamètre
            // sans personnage ou construction entre le point de largage et le sol.
            for (int i = 0; i < 36; i++)
            {
                double a = i * Math.PI / 6;
                Vector3D p = earth.GetClosestSurfacePointGlobal(player + (300 + (i / 12)*180) *
                    (Math.Cos(a)*x + Math.Sin(a)*y));
                Vector3D sky = Vector3D.Normalize(p - center);
                bool clear = true;
                foreach (var e in all)
                {
                    if (e is MyPlanet) continue;
                    double h = Math.Max(0, Math.Min(1100, Vector3D.Dot(e.WorldAABB.Center - p, sky)));
                    if (Vector3D.Distance(e.WorldAABB.Center, p + sky*h) < 60 + e.WorldAABB.HalfExtents.Length())
                    { clear = false; break; }
                }
                if (!clear) continue;
                double slope = 0;
                for (int j = 0; j < 8; j++)
                {
                    double theta = j * Math.PI / 4;
                    Vector3D q = earth.GetClosestSurfacePointGlobal(p + 10*(Math.Cos(theta)*x + Math.Sin(theta)*y));
                    slope = Math.Max(slope, Math.Abs(Vector3D.Dot(q - p, sky)));
                }
                if (slope < best) { best = slope; ground = p; zenith = sky; }
            }
            if (ground == Vector3D.Zero) { Stop("Aucun terrain dégagé."); return; }
            // Le toit est l'axe +Z de la grille. SE interprète -Z comme Forward.
            Vector3D origin = ground + zenith*1100;
            Vector3D up = Vector3D.CalculatePerpendicularVector(zenith);
            Log("LARGAGE prévu=1100 m, sol=" + ground + ", relief sur 10 m=" + best + ", passagers=0.");
            MyAPIGateway.PrefabManager.SpawnPrefab(spawned, "DonJ_Aurore_Drop", origin, (Vector3)(-zenith),
                (Vector3)up, Vector3.Zero, Vector3.Zero, null,
                SpawningOptions.UseGridOrigin | SpawningOptions.SetAuthorship, owner, true, () => ready = true);
        }

        private void Canopy(bool state)
        {
            if (state) opened++; else closed++;
            Log("Toile " + (state ? "ouverte" : "refermée") + ", t=" + (frame - start)/60.0);
        }

        private void Begin()
        {
            ship = spawned[0];
            start = frame;
            int enabled = 0, armed = 0;
            foreach (var engine in ship.GetFatBlocks<IMyThrust>()) if (engine.Enabled) enabled++;
            foreach (var pad in ship.GetFatBlocks<IMyLandingGear>()) pads.Add(pad);
            foreach (var chute in ship.GetFatBlocks<IMyParachute>())
            {
                chutes.Add(chute);
                chute.ParachuteStateChanged += Canopy;
                if (chute.AutoDeploy && Math.Abs(chute.AutoDeployHeight - 1000) < .1) armed++;
            }
            foreach (var cockpit in ship.GetFatBlocks<IMyCockpit>())
            {
                if (cockpit.BlockDefinition.SubtypeName != "SmallBlockCockpit") continue;
                var m = cockpit.CalculateShipMass();
                Log("MASSE physique=" + m.PhysicalMass + " kg, totale=" + m.TotalMass
                    + ", structure=" + m.BaseMass + ", passagers=0, inventaires standard.");
            }
            Log("DÉPART moteurs actifs=" + enabled + ", auto1000=" + armed + "/" + chutes.Count
                + ", patins=" + pads.Count + ", toit.zénith=" + Vector3D.Dot(ship.WorldMatrix.Backward, zenith));
        }

        private void Measure()
        {
            if (ship.Closed || ship.MarkedForClose || ship.Physics == null) { Stop("Grille perdue."); return; }
            int age = frame - start;
            Vector3D p = ship.GridIntegerToWorld(Vector3I.Zero);
            double height = Vector3D.Dot(p - earth.GetClosestSurfacePointGlobal(p), zenith);
            double speed = ship.Physics.LinearVelocity.Length();
            double descent = -Vector3D.Dot(ship.Physics.LinearVelocity, zenith);
            int contacts = 0, doors = 0;
            foreach (var pad in pads)
                if (!pad.Closed && pad.LockMode != SpaceEngineers.Game.ModAPI.Ingame.LandingGearMode.Unlocked)
                    contacts++;
            foreach (var c in chutes) if (!c.Closed && c.OpenRatio > .9) doors++;
            if (height < 15 && height > 4) approach = Math.Max(approach, descent);
            if (age % 60 == 1 || (height < 15 && age % 10 == 0))
                Log("VOL t=" + Math.Round(age/60.0, 2) + " hCentre=" + Math.Round(height, 2)
                    + " vitesse=" + Math.Round(speed, 2) + " descente=" + Math.Round(descent, 2)
                    + " trappes=" + doors + " déploiements=" + opened + " replis=" + closed + " patinsProches=" + contacts);
            resting = height < 9 && speed < .25 ? resting + 1 : 0;
            if (resting >= 180 || age > 18000)
            {
                var blocks = new List<IMySlimBlock>();
                ship.GetBlocks(blocks);
                int damage = 0;
                foreach (var b in blocks) if (b.CurrentDamage > 0) damage++;
                Stop((resting >= 180 ? "Repos au sol estimé" : "Délai dépassé")
                    + ", vitesse verticale max 4–15 m=" + approach + ", patinsProches=" + contacts
                    + ", blocs=" + blocks.Count + "/1313, endommagés=" + damage + ", ouvertures=" + opened);
            }
        }

        protected override void UnloadData()
        {
            done = true;
            foreach (var chute in chutes) if (!chute.Closed) chute.ParachuteStateChanged -= Canopy;
        }
    }
}
