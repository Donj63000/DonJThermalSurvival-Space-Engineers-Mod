using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Sandbox.Definitions;
using Sandbox.Engine.Voxels;
using VRage.Game;
using VRage.Voxels;
using VRageMath;

internal static class Program
{
    private const int Size = 32;
    private static readonly Vector3I Dimensions = new Vector3I(Size);
    private static readonly Vector3I End = new Vector3I(Size - 1);
    private const MyStorageDataTypeFlags Layers = MyStorageDataTypeFlags.ContentAndMaterial;

    // Dans ce processus hors jeu, je ne charge que le matériau que le mod
    // remplace ensuite par la roche du milieu où la dalle apparaît.
    private static void RegisterStone(byte index)
    {
        const BindingFlags flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
        var manager = MyDefinitionManager.Static;
        var definitions = typeof(MyDefinitionManager).GetProperty("m_definitions", flags).GetValue(manager);
        var stone = new MyVoxelMaterialDefinition
        {
            Id = new MyDefinitionId(typeof(MyObjectBuilder_VoxelMaterialDefinition), "Stone"),
            Index = index
        };
        var byName = (Dictionary<string, MyVoxelMaterialDefinition>)definitions.GetType()
            .GetField("m_voxelMaterialsByName", flags).GetValue(definitions);
        var byIndex = (Dictionary<byte, MyVoxelMaterialDefinition>)definitions.GetType()
            .GetField("m_voxelMaterialsByIndex", flags).GetValue(definitions);
        byName.Add("Stone", stone);
        byIndex.Add(stone.Index, stone);
    }

    // Y pointe à l'opposé de la gravité. Le jeu oriente chaque groupe autour
    // de cet axe. Je taille chaque dalle entre des plans de fracture indépendants.
    private readonly record struct Slab(double X, double Z, double Width, double Depth,
        double Heading, double Top, double Dip, double Tilt)
    {
        public double Fill(double x, double y, double z)
        {
            double angle = Heading * Math.PI / 180;
            double u = (x - X) * Math.Cos(angle) + (z - Z) * Math.Sin(angle);
            double v = (z - Z) * Math.Cos(angle) - (x - X) * Math.Sin(angle);
            double a = Width / 2, b = Depth / 2;
            double roof = Top + u * Dip + v * Tilt;
            double edge = Math.Min(a - Math.Abs(u + 0.09 * v), b - Math.Abs(v - 0.04 * u));
            edge = Math.Min(edge, 0.8 * (0.72 * a + b - u - 0.8 * v));
            edge = Math.Min(edge, 0.7 * (a + 0.38 * b + u + v));
            edge = Math.Min(edge, 0.8 * (0.93 * b + 0.37 * a + 0.65 * u - v));
            // Je prolonge chaque fragment sous la surface pour qu'il reste
            // ancré même lorsque son extrémité dépasse au-dessus d'une pente.
            double bottom = -3.2 - Math.Max(Math.Abs(X), Math.Abs(Z)) * 0.8;
            return Math.Min(Math.Min(roof - y, y - bottom), edge + Math.Min(0, roof - y - 0.38) * 0.6);
        }
    }

    private static readonly Dictionary<string, Slab[]> Shapes = new()
    {
        ["Slab01"] = new Slab[] {
            new(-0.4, 0, 5.4, 3.9, 15, 0.98, 0.09, -0.07),
            new(2.4, -1.9, 2.5, 1.7, 37, 0.52, -0.10, 0.16) },
        ["Slab02"] = new Slab[] {
            new(-1.6, 0.5, 3.5, 4.7, -24, 1.14, 0.15, 0.02),
            new(1.7, -0.4, 2.8, 3.6, -12, 0.77, -0.09, -0.13) },
        ["Slab03"] = new Slab[] {
            new(0, 0, 6.6, 3.1, 62, 0.91, -0.12, -0.09),
            new(-1.8, 1.5, 3.2, 1.8, 45, 0.62, 0.05, 0.08) },
        ["Shards01"] = new Slab[] {
            new(0, 0, 3.2, 2.5, 61, 0.86, 0.17, 0.11),
            new(2.2, 0.9, 2.0, 1.7, -26, 0.68, -0.08, 0.14),
            new(-2.2, 1.5, 2.3, 1.6, 25, 0.48, 0.15, -0.06) },
        ["Shards02"] = new Slab[] {
            new(0, 0, 2.7, 2.0, -11, 0.74, -0.13, 0.13),
            new(0.5, -2.0, 2.6, 1.6, 9, 0.58, 0.08, -0.18) },
        ["Shards03"] = new Slab[] {
            new(-0.3, 0.2, 2.4, 2.9, 19, 1.12, 0.21, 0.16),
            new(-2.6, -0.9, 2.0, 1.7, 21, 0.44, 0.04, 0.04),
            new(1.9, 0, 2.3, 1.4, 67, 0.78, -0.06, 0.17),
            new(3.2, 2.5, 1.5, 1.9, -50, 0.56, 0.06, 0.10) },
        ["Ridge01"] = new Slab[] {
            new(-1.7, 0, 5.7, 1.8, 78, 1.49, 0.16, 0.38),
            new(0.4, 0.8, 6.3, 2.1, 72, 1.18, 0.07, 0.34),
            new(2.5, 0.6, 3.8, 1.7, 65, 0.62, 0.14, 0.16) },
        ["Ridge02"] = new Slab[] {
            new(0.5, 0, 6.5, 3.1, -22, 1.36, -0.13, 0.35),
            new(-1.5, -1.9, 3.8, 2.4, -35, 0.85, 0.02, 0.18),
            new(2.2, 1.7, 4.9, 1.5, -27, 0.73, 0.05, 0.28) },
        ["Outcrop01"] = new Slab[] {
            new(0.2, -1.2, 8.1, 4.6, 9, 2.1, 0.11, 0.16),
            new(-0.8, 2.1, 7.3, 2.8, 14, 1.14, 0.04, 0.12),
            new(-3.9, -0.9, 2.6, 3.5, -22, 0.82, -0.06, -0.20) },
        ["Outcrop02"] = new Slab[] {
            new(-1.6, 0, 6.4, 5.3, 71, 1.65, -0.12, 0.24),
            new(2.2, 0.2, 6.9, 2.8, 63, 1.12, -0.04, 0.13),
            new(0.5, -3.4, 3.8, 2.7, 21, 0.77, 0.14, -0.06) }
    };

    private static MyStorageData Sculpt(Slab[] slabs)
    {
        var source = new MyStorageData();
        source.Resize(Dimensions);
        source.ClearMaterials(0);
        for (int z = 0; z < Size; z++)
        for (int y = 0; y < Size; y++)
        for (int x = 0; x < Size; x++)
        {
            var pos = new Vector3I(x, y, z);
            var p = pos - Dimensions / 2;
            double fill = double.NegativeInfinity;
            foreach (var slab in slabs)
                fill = Math.Max(fill, slab.Fill(p.X, p.Y, p.Z));
            source.Content(ref pos, (byte)Math.Round(Math.Clamp(fill + 0.5, 0, 1) * 255));
        }
        return source;
    }

    private static byte[] Encode(MyStorageData source)
    {
        var rock = new MyOctreeStorage(null, Dimensions);
        rock.WriteRange(source, Layers, Vector3I.Zero, End, false, true);
        rock.Save(out byte[] data);
        return data;
    }

    private static void Validate(byte[] data, MyStorageData source, string name, string file)
    {
        var copy = MyStorageBase.Load(data, out bool old);
        if (old || copy == null || copy.Size != Dimensions || data.Length > 8192)
            throw new InvalidDataException("Stockage incompatible ou trop lourd : " + name);
        // En vérification je simule un catalogue où Stone a changé d'indice.
        // J'applique ensuite une substitution comme le proxy des rochers en jeu.
        if (file != null)
            copy = MyStorageBase.LoadFromFile(Path.GetFullPath(file),
                new Dictionary<byte, byte> { [53] = 81 }, false, false);
        var read = new MyStorageData();
        read.Resize(Dimensions);
        copy.ReadRange(read, Layers, 0, Vector3I.Zero, End);
        int occupied = 0, height = -1;
        for (int z = 0; z < Size; z++)
        for (int y = 0; y < Size; y++)
        for (int x = 0; x < Size; x++)
        {
            var pos = new Vector3I(x, y, z);
            byte amount = read.Content(ref pos);
            if (amount != source.Content(ref pos) || (amount > 0 && read.Material(ref pos) != (file == null ? 0 : 81)))
                throw new InvalidDataException("Contenu ou matière incompatible : " + name);
            if (amount < 128 || y < Size / 2)
                continue;
            if (y > Size / 2 && read.Content(x, y - 1, z) < 128)
                throw new InvalidDataException("Fragment en suspension : " + name);
            height = Math.Max(height, y - Size / 2);
            occupied++;
        }
        if (occupied < 4 || height > 3 || read.Content(Size / 2, Size / 2 - 1, Size / 2) < 128)
            throw new InvalidDataException("Roche vide, trop haute ou mal ancrée : " + name);
        var lod = new MyStorageData();
        lod.Resize(Dimensions / 2);
        copy.ReadRange(lod, Layers, 1, Vector3I.Zero, End / 2);
        if (!Enumerable.Range(0, Size * Size * Size / 8).Any(i => lod.Content(i) >= 128))
            throw new InvalidDataException("LOD 1 vide : " + name);
        Console.WriteLine("{0,-11} {1,5} octets, {2,3} voxels visibles au seuil de 50 %", name, data.Length, occupied);
    }

    private static void Main(string[] args)
    {
        if (args.Length != 2 || (args[0] != "--build" && args[0] != "--verify"))
            throw new ArgumentException("Utilisation : --build ou --verify, puis le chemin du dossier Mod.");
        RegisterStone(args[0] == "--build" ? (byte)0 : (byte)53);
        var folder = Path.Combine(args[1], "VoxelMaps", "DonJVenusMagellan");
        foreach (var pair in Shapes)
        {
            var path = Path.Combine(folder, pair.Key + ".vx2");
            var source = Sculpt(pair.Value);
            if (args[0] == "--build")
            {
                var data = Encode(source);
                Validate(data, source, pair.Key, null);
                Directory.CreateDirectory(folder);
                File.WriteAllBytes(path, data);
            }
            else
                Validate(File.ReadAllBytes(path), source, pair.Key, path);
        }
    }
}
