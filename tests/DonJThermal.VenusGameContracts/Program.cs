using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Xml.Linq;
using DonJThermal.Integration;
using Sandbox.Game;
using Sandbox.Game.Components;
using Sandbox.Game.Entities;
using VRage;
using VRage.Game;
using VRage.Game.ModAPI;
using VRage.Utils;
using VRageMath;

internal static class Program
{
    private sealed class Stat : MyEntityStat
    {
        public Stat(float maximum, float value)
        {
            m_minValue = 0f;
            m_maxValue = maximum;
            m_currentValue = value;
        }
    }

    private sealed class Logic : MyStatLogic
    {
        public void SetStats(Dictionary<MyStringHash, MyEntityStat> stats)
        {
            m_stats = stats;
        }
    }

    private sealed class Probe : MyStatLogic
    {
        public int Updates;
        public int Updates100;
        public int Closures;
        public int CharacterChanges;

        public override void Update() { Updates++; }
        public override void Update100() { Updates100++; }
        public override void Close() { Closures++; }
        protected override void OnCharacterChanged(IMyCharacter oldCharacter) { CharacterChanges++; }
    }

    private static void Require(bool condition, string message)
    {
        if (!condition)
            throw new InvalidOperationException(message);
    }

    private static MyEntityStatComponent Component(Dictionary<string, MyStatLogic> scripts)
    {
        var result = (MyEntityStatComponent)RuntimeHelpers.GetUninitializedObject(typeof(MyEntityStatComponent));
        typeof(MyEntityStatComponent).GetField("m_scripts", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(result, scripts);
        return result;
    }

    private static void VerifyVenusGravity()
    {
        var path = System.IO.Path.Combine(AppContext.BaseDirectory, "DonJVenusReliefs.sbc");
        var planet = XDocument.Load(path).Root.Element("Definition");
        var hills = planet.Element("HillParams");
        double exponent = (float)planet.Element("GravityFalloffPower");
        double surface = (float)planet.Element("SurfaceGravity");
        double detail = (float)planet.Element("SurfaceDetail").Element("Scale");
        foreach (double radius in new[] { 9500.0, 30000.0, 60000.0 })
        {
            double min = (float)(radius * (1.0 + (float)hills.Attribute("Min")));
            double max = (float)(radius * (1.0 + (float)hills.Attribute("Max")));
            var field = new MySphericalNaturalGravityComponent(min, max, exponent, surface);
            Require(Math.Abs(field.GetWorldGravity(new Vector3D(radius, 0, 0)).Length() - 8.87) < 0.001,
                "La pesanteur au sol de Venus a changé.");
            // Je vérifie la limite depuis le fond d'une vallée, détail de surface compris.
            Require(field.GravityLimit - min + detail < 20000.0, "Gravité au-delà des 20 km.");
            Require(field.GetGravityMultiplier(new Vector3D(0, min - detail + 20000, 0)) == 0,
                "Gravité résiduelle à 20 km.");
            if (radius == 60000.0)
            {
                Require(field.GetGravityMultiplier(new Vector3D(0, 0, max + 19000)) > 0.05f,
                    "Coupure prématurée au-dessus des sommets.");
                Require(field.GravityLimit > 79961 && field.GravityLimit < 79962, "Portée inattendue.");
                Console.WriteLine("Venus 120 km, fin de gravité à {0:F2} m du centre.", field.GravityLimit);
            }
        }
    }

    private static void Main()
    {
        VerifyVenusGravity();
        var gateId = MyStringHash.GetOrCompute(VenusSuitStatLogic.PermissionStatName);
        var healthId = MyStringHash.GetOrCompute("Health");
        var stats = new Dictionary<MyStringHash, MyEntityStat>
        {
            [gateId] = new Stat(1f, 0f),
            [healthId] = new Stat(100f, 70f)
        };
        var restricted = new Logic();
        restricted.SetStats(stats);
        restricted.AddAction("MedRoomHeal", new MyStatLogic.MyStatAction { StatId = healthId, Cost = -1f });
        VenusSuitStatLogic.RestrictMovement(restricted.StatActions);
        var composite = Component(new Dictionary<string, MyStatLogic> { [VenusSuitStatLogic.ScriptName] = restricted });
        MyTuple<ushort, MyStringHash> message;
        foreach (float gateValue in new[] { 0f, 0.5f, 1f })
        {
            stats[gateId].Value = gateValue;
            foreach (string action in new[] { "Jump", "Run", "Sprint" })
            {
                Require(!composite.CanDoAction(action, out message, false), action + " initial autorisé");
                Require(!composite.CanDoAction(action, out message, true), action + " continu autorisé");
            }
        }
        Require(composite.CanDoAction("Walk", out message), "Marche bloquée");
        Require(composite.CanDoAction("MedRoomHeal", out message), "Soins bloqués");
        restricted.DoAction("MedRoomHeal");
        Require(stats[healthId].Value == 71f, "Effet des soins perdu");

        var unrestricted = new Logic();
        unrestricted.SetStats(stats);
        var naive = Component(new Dictionary<string, MyStatLogic>
        {
            ["SpaceStatEffect"] = restricted,
            ["FoodStat"] = unrestricted
        });
        Require(naive.CanDoAction("Jump", out message), "Le contrat d'agrégation natif a changé : réexaminer la composition.");
        Require(unrestricted.CanDoAction("Jump", false, out message), "Personnage normal modifié");

        var owner = new VenusSuitStatLogic();
        typeof(MyStatLogic).GetField("m_stats", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(owner,
            new Dictionary<MyStringHash, MyEntityStat>());
        var native = (List<MyStatLogic>)typeof(VenusSuitStatLogic).GetField("_native", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(owner);
        var probe = new Probe();
        native.Add(probe);
        owner.Character = null;
        owner.Update();
        owner.Update100();
        owner.Close();
        Require(probe.CharacterChanges == 1 && probe.Updates == 1 && probe.Updates100 == 1 && probe.Closures == 1,
            "Cycle de vie de la logique native non conservé");
        Require(native.Count == 0, "Logique native retenue après fermeture");
        Require(typeof(MyObjectBuilder_Definitions).GetField("StatDefinitions") != null, "Racine XML des statistiques modifiée");
        Console.WriteLine("Contrats des DLL du jeu vérifiés : marche, saut/course/sprint bloqués, soins, agrégation et cycle de vie.");
    }
}
