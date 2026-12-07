/*
 * Kernel.cs: kernel.py in C#. .NET 5 or later, the base class library only
 * (built and checked on .NET 8 and on the .NET 5.0.0 runtime, C# 9).
 *
 *   dotnet build Kernel.csproj -c Release -o out
 *   dotnet out/Kernel.dll init    --box DIR --pile FOLDER --key FILE
 *   dotnet out/Kernel.dll bite    --box DIR "your words"
 *   dotnet out/Kernel.dll propose --box DIR --file ROWS.jsonl
 *   dotnet out/Kernel.dll seal    --box DIR proposal:<sha256>
 *   dotnet out/Kernel.dll verify  --box DIR
 *   dotnet out/Kernel.dll out     --box DIR
 *   dotnet out/Kernel.dll vectors CASES.json RESULTS.json
 *
 * The third port, made from two sources: Java's shape (../java/Kernel.java)
 * and TypeScript's scanners (../ts/kernel.ts). Held to ../cases.json by
 * ../compare.py, byte for byte and both ways.
 *
 * The kernel's four patterns are scanners here, not .NET regular
 * expressions: .NET matches UTF-16 units and can't put an astral code point
 * in a character class, which the tables need. Python's decisions come from
 * vectors/kernel_tables.json (gen.py reads them out of Python); it is found
 * at $KERNEL_TABLES, else in vectors/ three folders above the built
 * Kernel.dll (built into ports/csharp/out/).
 *
 * On Linux and macOS it takes libc's flock on the record, the lock kernel.py
 * takes, so this port and kernel.py keep out of each other's way when they
 * write one box. (.NET's own lock emulation is switched off in Kernel.csproj:
 * it takes a shared flock on every read, which kernel.py's writer refuses.)
 *
 * Exit codes, the kernel's: 0 a human said it, 42 not enough information to
 * say a human said this was true, 2 refused.
 */

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Security.Cryptography;
using System.Text;

public static class Kernel
{
    const int ALIVE = 0, ESCALATE = 42, REFUSED = 2;

    // ── JSON: Python's json.loads in, the kernel's canon out ───────────────
    /** A JSON object as Python's dict: insertion order, a repeated key keeps
     *  its place and takes the last value. */
    sealed class JObj
    {
        public readonly List<string> Keys = new();
        readonly Dictionary<string, object?> map = new(StringComparer.Ordinal);
        public object? this[string k]
        {
            get => map[k];
            set { if (!map.ContainsKey(k)) Keys.Add(k); map[k] = value; }
        }
        public bool Has(string k) => map.ContainsKey(k);
        public object? Get(string k) => map.TryGetValue(k, out var v) ? v : null;
        public void Remove(string k) { if (map.Remove(k)) Keys.Remove(k); }
        public int Count => Keys.Count;
        public JObj Copy() { var o = new JObj(); foreach (var k in Keys) o[k] = map[k]; return o; }
    }

    static JObj Obj(params object?[] kv)
    {
        var o = new JObj();
        for (int i = 0; i < kv.Length; i += 2) o[(string)kv[i]!] = kv[i + 1];
        return o;
    }

    static bool IsAsciiDigit(char c) => c >= '0' && c <= '9';

    sealed class JsonError : Exception { public JsonError(string m) : base(m) { } }

    sealed class Parser
    {
        readonly string s;
        int i;
        Parser(string s) { this.s = s; }

        public static object? Loads(string text)
        {
            var p = new Parser(text);
            p.Ws();
            var v = p.Value();
            p.Ws();
            if (p.i != p.s.Length) throw new JsonError("extra data");
            return v;
        }

        void Ws() { while (i < s.Length && " \t\n\r".IndexOf(s[i]) >= 0) i++; }

        bool Lit(string w) { if (string.CompareOrdinal(s, i, w, 0, w.Length) == 0) { i += w.Length; return true; } return false; }

        object? Value()
        {
            if (i >= s.Length) throw new JsonError("expecting value");
            switch (s[i])
            {
                case '{': return Object();
                case '[': return Array();
                case '"': return Str();
            }
            if (Lit("null")) return null;
            if (Lit("true")) return true;
            if (Lit("false")) return false;
            if (Lit("NaN")) return double.NaN;
            if (Lit("Infinity")) return double.PositiveInfinity;
            if (Lit("-Infinity")) return double.NegativeInfinity;
            return Number();
        }

        object Number()
        {
            int st = i;
            if (i < s.Length && s[i] == '-') i++;
            if (i < s.Length && s[i] == '0') i++;
            else if (i < s.Length && s[i] >= '1' && s[i] <= '9') while (i < s.Length && IsAsciiDigit(s[i])) i++;
            else throw new JsonError("expecting value");
            int intEnd = i;
            bool frac = false, exp = false;
            if (i + 1 < s.Length && s[i] == '.' && IsAsciiDigit(s[i + 1])) { frac = true; i++; while (i < s.Length && IsAsciiDigit(s[i])) i++; }
            if (i < s.Length && (s[i] == 'e' || s[i] == 'E'))
            {
                int j = i + 1;
                if (j < s.Length && (s[j] == '+' || s[j] == '-')) j++;
                if (j < s.Length && IsAsciiDigit(s[j])) { exp = true; i = j; while (i < s.Length && IsAsciiDigit(s[i])) i++; }
            }
            if (!frac && !exp) return BigInteger.Parse(s.Substring(st, intEnd - st), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
            return double.Parse(s.Substring(st, i - st), NumberStyles.Float, CultureInfo.InvariantCulture);
        }

        JObj Object()
        {
            i++;
            var o = new JObj();
            Ws();
            if (i < s.Length && s[i] == '}') { i++; return o; }
            while (true)
            {
                Ws();
                if (i >= s.Length || s[i] != '"') throw new JsonError("expecting key");
                var k = Str();
                Ws();
                if (i >= s.Length || s[i] != ':') throw new JsonError("expecting :");
                i++;
                Ws();
                o[k] = Value();
                Ws();
                if (i < s.Length && s[i] == ',') { i++; continue; }
                if (i < s.Length && s[i] == '}') { i++; return o; }
                throw new JsonError("expecting , or }");
            }
        }

        List<object?> Array()
        {
            i++;
            var o = new List<object?>();
            Ws();
            if (i < s.Length && s[i] == ']') { i++; return o; }
            while (true)
            {
                Ws();
                o.Add(Value());
                Ws();
                if (i < s.Length && s[i] == ',') { i++; continue; }
                if (i < s.Length && s[i] == ']') { i++; return o; }
                throw new JsonError("expecting , or ]");
            }
        }

        string Str()
        {
            i++;
            var b = new StringBuilder();
            while (true)
            {
                if (i >= s.Length) throw new JsonError("unterminated string");
                char c = s[i++];
                if (c == '"') return b.ToString();
                if (c < 0x20) throw new JsonError("invalid control character");
                if (c != '\\') { b.Append(c); continue; }
                if (i >= s.Length) throw new JsonError("unterminated escape");
                char e = s[i++];
                switch (e)
                {
                    case '"': b.Append('"'); break;
                    case '\\': b.Append('\\'); break;
                    case '/': b.Append('/'); break;
                    case 'b': b.Append('\b'); break;
                    case 'f': b.Append('\f'); break;
                    case 'n': b.Append('\n'); break;
                    case 'r': b.Append('\r'); break;
                    case 't': b.Append('\t'); break;
                    case 'u':
                        if (i + 4 > s.Length || !int.TryParse(s.Substring(i, 4), NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture, out int u))
                            throw new JsonError("bad \\u escape");
                        b.Append((char)u);
                        i += 4;
                        break;
                    default: throw new JsonError("invalid escape");
                }
            }
        }
    }

    /** Code point order, as Python compares str: not UTF-16 unit order. */
    sealed class CodePointOrder : IComparer<string>
    {
        public static readonly CodePointOrder It = new();
        public int Compare(string? a, string? b)
        {
            int i = 0, j = 0;
            while (i < a!.Length && j < b!.Length)
            {
                int x = char.ConvertToUtf32(a, i), y = char.ConvertToUtf32(b, j);
                if (x != y) return x.CompareTo(y);
                i += x > 0xFFFF ? 2 : 1;
                j += y > 0xFFFF ? 2 : 1;
            }
            return (a.Length - i).CompareTo(b!.Length - j);
        }
    }

    static void Quote(string s, StringBuilder b, bool ascii)
    {
        b.Append('"');
        foreach (char c in s)
        {
            switch (c)
            {
                case '"': b.Append("\\\""); break;
                case '\\': b.Append("\\\\"); break;
                case '\n': b.Append("\\n"); break;
                case '\r': b.Append("\\r"); break;
                case '\t': b.Append("\\t"); break;
                case '\b': b.Append("\\b"); break;
                case '\f': b.Append("\\f"); break;
                default:
                    if (c < 0x20 || (ascii && c > 0x7e)) b.Append("\\u").Append(((int)c).ToString("x4"));
                    else b.Append(c);
                    break;
            }
        }
        b.Append('"');
    }

    /** json.dumps: keys sorted by code point when `sort`; `item`/`key`
     *  separators; ensure_ascii when `ascii`. No floats: rows never hold one. */
    static void Dump(object? o, StringBuilder b, bool sort, string item, string key, bool ascii)
    {
        switch (o)
        {
            case null: b.Append("null"); return;
            case bool x: b.Append(x ? "true" : "false"); return;
            case BigInteger n: b.Append(n.ToString(CultureInfo.InvariantCulture)); return;
            case int n: b.Append(n.ToString(CultureInfo.InvariantCulture)); return;
            case string str: Quote(str, b, ascii); return;
            case List<object?> list:
                b.Append('[');
                for (int i = 0; i < list.Count; i++) { if (i > 0) b.Append(item); Dump(list[i], b, sort, item, key, ascii); }
                b.Append(']');
                return;
            case JObj m:
                var keys = new List<string>(m.Keys);
                if (sort) keys.Sort(CodePointOrder.It);
                b.Append('{');
                for (int i = 0; i < keys.Count; i++)
                {
                    if (i > 0) b.Append(item);
                    Quote(keys[i], b, ascii);
                    b.Append(key);
                    Dump(m[keys[i]], b, sort, item, key, ascii);
                }
                b.Append('}');
                return;
        }
        throw new ArgumentException("canon refuses " + o.GetType().Name);
    }

    static string Dumps(object? o, bool sort, string item, string key, bool ascii)
    {
        var b = new StringBuilder();
        Dump(o, b, sort, item, key, ascii);
        return b.ToString();
    }

    /** Family A, `sorted_compact_utf8`. */
    static string Canon(object? o) => Dumps(o, true, ",", ":", false);
    /** json.dumps(o) with Python's defaults: kernel.json, the proposal files. */
    static string DumpsDefault(object? o, bool sort) => Dumps(o, sort, ", ", ": ", true);
    /** json.dumps(o, ensure_ascii=False): what the person reads. */
    static string DumpsShown(object? o) => Dumps(o, false, ", ", ": ", false);

    // ── hashing and the seal ───────────────────────────────────────────────
    static readonly UTF8Encoding Utf8 = new(false, true); // strict, and a BOM stays a character
    static string Hex(byte[] d) => Convert.ToHexString(d).ToLowerInvariant();
    static string Sha256(byte[] d) => Hex(SHA256.HashData(d));
    static string H256(string text) => Sha256(Utf8.GetBytes(text));
    static string Hmac(byte[] key, byte[] msg) { using var h = new HMACSHA256(key); return Hex(h.ComputeHash(msg)); }
    /** onescript/sign.py hmac_parts(key, "seal", subject). */
    /** A seal that names the question it answers (`asked`) is proved over that question's key too. */
    static string Proof(byte[] key, string subject, string act = "seal", string? asked = null) =>
        Hmac(key, Utf8.GetBytes(asked == null ? act + "\u001f" + subject : act + "\u001f" + subject + "\u001f" + asked));

    // ── the tables: Python's decisions, read out of Python ─────────────────
    sealed class Ranges
    {
        readonly int[] lo, hi;
        public Ranges(object? rs)
        {
            var list = (List<object?>)rs!;
            lo = new int[list.Count];
            hi = new int[list.Count];
            for (int i = 0; i < list.Count; i++)
            {
                var r = (List<object?>)list[i]!;
                lo[i] = (int)(BigInteger)r[0]!;
                hi[i] = (int)(BigInteger)r[1]!;
            }
        }
        public bool Has(int c)
        {
            int a = 0, z = lo.Length - 1;
            while (a <= z)
            {
                int m = (a + z) / 2;
                if (c < lo[m]) z = m - 1;
                else if (c > hi[m]) a = m + 1;
                else return true;
            }
            return false;
        }
    }

    static Ranges WORD = null!, SPACE = null!, DIGIT = null!, CASED = null!, IGNORABLE = null!;
    static Dictionary<int, string> LOWER = null!, INVALID_CHARREFS = null!;
    static HashSet<int> LINE_BREAKS = null!, INVALID_CODEPOINTS = null!;
    static Dictionary<int, int> CCC = null!;
    static Dictionary<int, int[]> DECOMP = null!;
    static Dictionary<(int, int), int> COMPOSE = null!;
    static Dictionary<string, string> HTML5 = null!, NEXT = null!;
    static Dictionary<char, HashSet<int>> TAG_FOLD = null!;
    static Dictionary<char, HashSet<(int, int)>> TAG_BACKREF = null!;
    static string GENESIS = "";
    static int TOP, SNIFF, MAX_FILE, MAX_CHUNK, ECHO_RUN;
    static BigInteger HOLD_NUM, HOLD_DEN;
    static HashSet<string> FUNCTION = null!, MAKE = null!;
    static List<string> ROW_KEYS = null!;
    static string VERSION = "";

    static int I(object? v) => (int)(BigInteger)v!;
    static List<object?> L(object? v) => (List<object?>)v!;

    static void LoadTables(string file)
    {
        var t = (JObj)Parser.Loads(File.ReadAllText(file, Utf8))!;
        var kc = (JObj)t["kernel"]!;
        var sigma = (JObj)t["sigma"]!;
        WORD = new Ranges(t["word"]);
        SPACE = new Ranges(t["space"]);
        DIGIT = new Ranges(t["digit"]);
        CASED = new Ranges(sigma["cased"]);
        IGNORABLE = new Ranges(sigma["case_ignorable"]);
        var lower = (JObj)t["lower"]!;
        LOWER = lower.Keys.ToDictionary(k => int.Parse(k, CultureInfo.InvariantCulture), k => (string)lower[k]!);
        LINE_BREAKS = L(t["line_breaks"]).Select(I).ToHashSet();
        var html5 = (JObj)t["html5"]!;
        HTML5 = html5.Keys.ToDictionary(k => k, k => (string)html5[k]!, StringComparer.Ordinal);
        var icr = (JObj)t["invalid_charrefs"]!;
        INVALID_CHARREFS = icr.Keys.ToDictionary(k => int.Parse(k, CultureInfo.InvariantCulture), k => (string)icr[k]!);
        INVALID_CODEPOINTS = L(t["invalid_codepoints"]).Select(I).ToHashSet();
        var nfc = (JObj)t["nfc"]!;
        var ccc = (JObj)nfc["ccc"]!;
        CCC = ccc.Keys.ToDictionary(k => int.Parse(k, CultureInfo.InvariantCulture), k => I(ccc[k]));
        var decomp = (JObj)nfc["decomp"]!;
        DECOMP = decomp.Keys.ToDictionary(k => int.Parse(k, CultureInfo.InvariantCulture), k => L(decomp[k]).Select(I).ToArray());
        COMPOSE = L(nfc["compose"]).Select(L).ToDictionary(p => (I(p[0]), I(p[1])), p => I(p[2]));
        var fold = (JObj)t["tag_fold"]!;
        TAG_FOLD = fold.Keys.ToDictionary(k => k[0], k => L(fold[k]).Select(I).ToHashSet());
        var back = (JObj)t["tag_backref"]!;
        TAG_BACKREF = back.Keys.ToDictionary(k => k[0], k => L(back[k]).Select(p => (I(L(p)[0]), I(L(p)[1]))).ToHashSet());
        GENESIS = (string)kc["GENESIS"]!;
        TOP = I(kc["TOP"]);
        SNIFF = I(kc["SNIFF"]);
        MAX_FILE = I(kc["MAX_FILE"]);
        MAX_CHUNK = I(kc["MAX_CHUNK"]);
        ECHO_RUN = I(kc["ECHO_RUN"]);
        var hold = L(kc["HOLD"]);
        HOLD_NUM = (BigInteger)hold[0]!;
        HOLD_DEN = (BigInteger)hold[1]!;
        FUNCTION = L(kc["FUNCTION"]).Select(x => (string)x!).ToHashSet(StringComparer.Ordinal);
        MAKE = L(kc["MAKE"]).Select(x => (string)x!).ToHashSet(StringComparer.Ordinal);
        var next = (JObj)kc["NEXT"]!;
        NEXT = next.Keys.ToDictionary(k => k, k => (string)next[k]!, StringComparer.Ordinal);
        ROW_KEYS = L(kc["ROW_KEYS"]).Select(x => (string)x!).ToList();
    }

    // ── str, as Python has it ──────────────────────────────────────────────
    static int[] Cps(string s)
    {
        var o = new List<int>(s.Length);
        for (int i = 0; i < s.Length; i++)
        {
            if (char.IsHighSurrogate(s[i]) && i + 1 < s.Length && char.IsLowSurrogate(s[i + 1])) { o.Add(char.ConvertToUtf32(s[i], s[i + 1])); i++; }
            else o.Add(s[i]);
        }
        return o.ToArray();
    }

    static string FromCps(int[] a, int from, int to)
    {
        var b = new StringBuilder();
        for (int i = from; i < to; i++) Cp(b, a[i]);
        return b.ToString();
    }

    static StringBuilder Cp(StringBuilder b, int c) => c > 0xFFFF ? b.Append(char.ConvertFromUtf32(c)) : b.Append((char)c);

    static int Len(string s) => Cps(s).Length;
    /** Python's \w: a word character or "_". */
    static bool IsW(int c) => c == '_' || WORD.Has(c);

    /** str.lower: the table, and U+03A3 by CPython's final-sigma context. */
    static string Lower(string s)
    {
        var a = Cps(s);
        var b = new StringBuilder(s.Length);
        for (int i = 0; i < a.Length; i++)
        {
            if (a[i] == 0x03A3) b.Append(FinalSigma(a, i) ? 'ς' : 'σ');
            else if (LOWER.TryGetValue(a[i], out var l)) b.Append(l);
            else Cp(b, a[i]);
        }
        return b.ToString();
    }

    static int Ccc(int c) => CCC.TryGetValue(c, out var n) ? n : 0;

    /** unicodedata.normalize("NFC"): decompose, put marks in canonical order,
     * compose, by gen.py's tables, so .NET's Unicode version never decides. */
    static int[] Nfc(int[] a)
    {
        var d = new List<int>(a.Length);
        foreach (int c in a)
        {
            if (c >= 0xAC00 && c <= 0xD7A3)
            {
                int s = c - 0xAC00;
                d.Add(0x1100 + s / 588);
                d.Add(0x1161 + s % 588 / 28);
                if (s % 28 != 0) d.Add(0x11A7 + s % 28);
            }
            else if (DECOMP.TryGetValue(c, out var x)) d.AddRange(x);
            else d.Add(c);
        }
        for (int i = 1; i < d.Count; i++)
            for (int j = i; j > 0 && Ccc(d[j]) != 0 && Ccc(d[j - 1]) > Ccc(d[j]); j--)
                (d[j - 1], d[j]) = (d[j], d[j - 1]);
        var o = new List<int>(d.Count);
        int st = -1;
        foreach (int c in d)
        {
            int cc = Ccc(c);
            if (st >= 0)
            {
                int last = Ccc(o[^1]);
                if (o.Count - 1 == st || (last != 0 && last < cc))
                {
                    int s = o[st];
                    if (s >= 0x1100 && s < 0x1113 && c >= 0x1161 && c < 0x1176)
                    {
                        o[st] = 0xAC00 + ((s - 0x1100) * 21 + c - 0x1161) * 28;
                        continue;
                    }
                    if (s >= 0xAC00 && s <= 0xD7A3 && (s - 0xAC00) % 28 == 0 && c >= 0x11A8 && c <= 0x11C2)
                    {
                        o[st] = s + c - 0x11A7;
                        continue;
                    }
                    if (COMPOSE.TryGetValue((s, c), out var p)) { o[st] = p; continue; }
                }
            }
            if (cc == 0) st = o.Count;
            o.Add(c);
        }
        return o.ToArray();
    }

    static bool FinalSigma(int[] a, int i)
    {
        int j = i - 1;
        while (j >= 0 && IGNORABLE.Has(a[j])) j--;
        if (j < 0 || !CASED.Has(a[j])) return false;
        j = i + 1;
        while (j < a.Length && IGNORABLE.Has(a[j])) j++;
        return j == a.Length || !CASED.Has(a[j]);
    }

    /** str.strip() == "" */
    static bool Blank(string s) => Cps(s).All(SPACE.Has);

    /** str.strip() */
    static string Strip(string s)
    {
        var a = Cps(s);
        int i = 0, j = a.Length;
        while (i < j && SPACE.Has(a[i])) i++;
        while (j > i && SPACE.Has(a[j - 1])) j--;
        return FromCps(a, i, j);
    }

    /** str.splitlines(): "\r\n" is one break; no terminators kept. */
    static List<string> Splitlines(string s)
    {
        var a = Cps(s);
        var o = new List<string>();
        int start = 0, i = 0;
        while (i < a.Length)
        {
            if (LINE_BREAKS.Contains(a[i]))
            {
                o.Add(FromCps(a, start, i));
                i += a[i] == '\r' && i + 1 < a.Length && a[i + 1] == '\n' ? 2 : 1;
                start = i;
            }
            else i++;
        }
        if (start < a.Length) o.Add(FromCps(a, start, a.Length));
        return o;
    }

    static string Take(string s, int n) { var a = Cps(s); return a.Length <= n ? s : FromCps(a, 0, n); }

    // ── words and the bite key: onescript/words.py ─────────────────────────
    static List<string> Words(string text)
    {
        var o = new List<string>();
        var cur = new StringBuilder();
        foreach (int c in Nfc(Cps(Lower(text))))
        {
            if (WORD.Has(c)) Cp(cur, c);
            else if (cur.Length > 0) { o.Add(cur.ToString()); cur.Clear(); }
        }
        if (cur.Length > 0) o.Add(cur.ToString());
        return o;
    }

    static string? BiteKey(string text) { var ws = Words(text); return ws.Count == 0 ? null : H256(string.Join(" ", ws)); }

    static string SubjectOf(JObj prop) =>
        "proposal:" + H256(Canon(Obj("path", prop.Get("path"), "data", prop.Get("data"), "cites", prop.Get("cites"), "claim", prop.Get("claim"))));

    // ── the scanners: the kernel's regular expressions, by hand (from kernel.ts) ──
    /** " " and one newline for each the match held: line numbers still point home. */
    static string Kept(int[] a, int from, int to)
    {
        int n = 0;
        for (int i = from; i < to; i++) if (a[i] == '\n') n++;
        return " " + new string('\n', n);
    }

    /** `<(script|style)\b.*?</\1\s*>|<!--.*?-->` under re.S | re.I, at `i` (a "<"). */
    static int HiddenAt(int[] a, int i)
    {
        foreach (var name in new[] { "script", "style" })
        {
            int n = name.Length;
            bool ok = i + 1 + n <= a.Length;
            for (int k = 0; ok && k < n; k++) ok = TAG_FOLD[name[k]].Contains(a[i + 1 + k]);
            if (!ok) continue;
            int e = i + 1 + n;
            if (e < a.Length && IsW(a[e])) continue; // \b
            for (int k = e; k + 1 < a.Length; k++)
            {
                if (a[k] != '<' || a[k + 1] != '/') continue;
                bool same = k + 2 + n <= a.Length;
                for (int x = 0; same && x < n; x++) same = TAG_BACKREF[name[x]].Contains((a[i + 1 + x], a[k + 2 + x]));
                if (!same) continue;
                int p = k + 2 + n;
                while (p < a.Length && SPACE.Has(a[p])) p++;
                if (p < a.Length && a[p] == '>') return p + 1;
            }
        }
        if (i + 3 < a.Length && a[i + 1] == '!' && a[i + 2] == '-' && a[i + 3] == '-')
            for (int k = i + 4; k + 2 < a.Length; k++) if (a[k] == '-' && a[k + 1] == '-' && a[k + 2] == '>') return k + 3;
        return -1;
    }

    static string Hidden(string text)
    {
        var a = Cps(text);
        var b = new StringBuilder();
        int i = 0;
        while (i < a.Length)
        {
            int m = a[i] == '<' ? HiddenAt(a, i) : -1;
            if (m >= 0) { b.Append(Kept(a, i, m)); i = m; }
            else Cp(b, a[i++]);
        }
        return b.ToString();
    }

    /** `<[^>]*>` */
    static string Tags(string text)
    {
        var a = Cps(text);
        var b = new StringBuilder();
        int i = 0;
        while (i < a.Length)
        {
            if (a[i] == '<')
            {
                int q = System.Array.IndexOf(a, '>', i + 1);
                if (q >= 0) { b.Append(Kept(a, i, q + 1)); i = q + 1; continue; }
            }
            Cp(b, a[i++]);
        }
        return b.ToString();
    }

    static bool IsDec(int c) => c >= '0' && c <= '9';
    static bool IsHex(int c) => IsDec(c) || (c >= 'A' && c <= 'F') || (c >= 'a' && c <= 'f');
    static readonly HashSet<int> NAME_STOP = new() { '\t', '\n', '\f', ' ', '<', '&', '#', ';' };
    static int At(int[] a, int i) => i < a.Length ? a[i] : -1;

    /** html.unescape: `&(#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)`. */
    static string Unescape(string s)
    {
        if (s.IndexOf('&') < 0) return s;
        var a = Cps(s);
        var b = new StringBuilder();
        int i = 0;
        while (i < a.Length)
        {
            if (a[i] != '&') { Cp(b, a[i++]); continue; }
            int j = i + 1;
            if (At(a, j) == '#')
            {
                if (IsDec(At(a, j + 1))) { j += 1; while (j < a.Length && IsDec(a[j])) j++; }
                else if ((At(a, j + 1) == 'x' || At(a, j + 1) == 'X') && IsHex(At(a, j + 2))) { j += 2; while (j < a.Length && IsHex(a[j])) j++; }
                else { b.Append('&'); i++; continue; }
            }
            else
            {
                while (j < a.Length && j - (i + 1) < 32 && !NAME_STOP.Contains(a[j])) j++;
                if (j == i + 1) { b.Append('&'); i++; continue; }
            }
            if (At(a, j) == ';') j++;
            b.Append(Charref(FromCps(a, i + 1, j)));
            i = j;
        }
        return b.ToString();
    }

    static string Charref(string s)
    {
        if (s[0] == '#')
        {
            bool hex = s[1] == 'x' || s[1] == 'X';
            string digits = (hex ? s.Substring(2) : s.Substring(1)).TrimEnd(';');
            BigInteger num = hex ? BigInteger.Parse("0" + digits, NumberStyles.HexNumber, CultureInfo.InvariantCulture)
                                 : BigInteger.Parse(digits, CultureInfo.InvariantCulture);
            if (num > 0x10FFFF) return "�";
            int n = (int)num;
            if (INVALID_CHARREFS.TryGetValue(n, out var r)) return r;
            if (n >= 0xD800 && n <= 0xDFFF) return "�";
            if (INVALID_CODEPOINTS.Contains(n)) return "";
            return char.ConvertFromUtf32(n);
        }
        if (HTML5.TryGetValue(s, out var v)) return v;
        var a = Cps(s);
        for (int x = a.Length - 1; x > 1; x--)
        {
            var head = FromCps(a, 0, x);
            if (HTML5.TryGetValue(head, out var hv)) return hv + FromCps(a, x, a.Length);
        }
        return "&" + s;
    }

    static string HtmlText(string text) => Unescape(Tags(Hidden(text)));

    static readonly string[] KEYWORDS = { "def", "function", "sub", "class", "func", "fn" };
    static bool IdentHead(int c) => c == '_' || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z');
    static bool IdentTail(int c) => IdentHead(c) || IsDec(c);

    /** re.findall of `\b(?:def|function|sub|class|func|fn)\s+([A-Za-z_][A-Za-z0-9_]*)`. */
    static List<string> Defines(string text)
    {
        var a = Cps(text);
        var o = new List<string>();
        int p = 0;
        while (p < a.Length)
        {
            bool found = false;
            if (p == 0 || !IsW(a[p - 1]))
            {
                foreach (var kw in KEYWORDS)
                {
                    int k = 0;
                    while (k < kw.Length && At(a, p + k) == kw[k]) k++;
                    if (k < kw.Length) continue;
                    int q = p + kw.Length, s0 = q;
                    while (q < a.Length && SPACE.Has(a[q])) q++;
                    if (q == s0 || !(q < a.Length && IdentHead(a[q]))) continue;
                    int start = q;
                    while (q < a.Length && IdentTail(a[q])) q++;
                    o.Add(FromCps(a, start, q));
                    p = q;
                    found = true;
                    break;
                }
            }
            if (!found) p++;
        }
        return o;
    }

    /** How many times `\bname\b` occurs (name is an identifier: \w all through). */
    static int Named(string text, string name)
    {
        var a = Cps(text);
        var b = Cps(name);
        int n = 0, p = 0;
        while (p + b.Length <= a.Length)
        {
            int k = 0;
            while (k < b.Length && a[p + k] == b[k]) k++;
            if (k == b.Length && (p == 0 || !IsW(a[p - 1])) && (p + b.Length == a.Length || !IsW(a[p + b.Length]))) { n++; p += b.Length; }
            else p++;
        }
        return n;
    }

    // ── the pile ───────────────────────────────────────────────────────────
    /** kernel.py's stem: an English word's plain form; only words of ASCII letters. */
    static string Stem(string w)
    {
        if (w.Length < 3 || !w.All(c => (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'))) return w;
        var s = w;
        int n = s.Length;
        if (n > 4 && (s.EndsWith("ies", StringComparison.Ordinal) || s.EndsWith("ied", StringComparison.Ordinal))) s = s.Substring(0, n - 3) + "y";
        else if (n > 4 && s.EndsWith("ing", StringComparison.Ordinal)) s = s.Substring(0, n - 3);
        else if (n > 3 && s.EndsWith("ed", StringComparison.Ordinal) && !s.EndsWith("eed", StringComparison.Ordinal)) s = s.Substring(0, n - 2);
        else if (n > 3 && s.EndsWith("s", StringComparison.Ordinal) && !s.EndsWith("ss", StringComparison.Ordinal)) s = s.Substring(0, n - 1);
        n = s.Length;
        if (n > 3 && s[n - 1] == s[n - 2] && !"aeiouls".Contains(s[n - 1])) s = s.Substring(0, --n);
        if (n > 2 && s.EndsWith("e", StringComparison.Ordinal)) s = s.Substring(0, n - 1);
        return s;
    }

    /** kernel.py's forms: words, and each one's plain form. */
    static HashSet<string> Forms(IEnumerable<string> ws)
    {
        var o = new HashSet<string>(ws, StringComparer.Ordinal);
        o.UnionWith(o.Select(Stem).ToList());
        return o;
    }

    static bool Holds(string w, ISet<string> toks)
    {
        if (toks.Contains(w) || toks.Contains(Stem(w))) return true;
        if (Len(w) < 4 || !Cps(w).Any(DIGIT.Has)) return false;
        foreach (var t in toks) if (t.EndsWith(w, StringComparison.Ordinal) || t.StartsWith(w, StringComparison.Ordinal)) return true;
        return false;
    }

    static bool Echo(string bite, string text)
    {
        var ws = Words(bite);
        var ts = Words(text);
        int n = Math.Min(ws.Count, ECHO_RUN);
        if (n < 3) return false;
        var runs = new HashSet<string>(StringComparer.Ordinal);
        for (int i = 0; i + n <= ts.Count; i++) runs.Add(string.Join("\u0000", ts.GetRange(i, n)));
        for (int i = 0; i + n <= ws.Count; i++) if (runs.Contains(string.Join("\u0000", ws.GetRange(i, n)))) return true;
        return false;
    }

    sealed class Chunk
    {
        public readonly string Path, Text, Id;
        public readonly int Line;
        public string? Source; // a source's name, which places it and is no word of it (CONST-VI-9)
        public string OwnPath => Source == null ? Path : Path.Substring(Source.Length + 1);
        public Chunk(string path, int line, string text) { Path = path; Line = line; Text = text; Id = H256(text); }
        public JObj Json() => Obj("path", Path, "line", new BigInteger(Line), "text", Text, "id", Id);
    }

    /** Path.rglob("*"), every entry: into folders, not through folder links. */
    static void Walk(string dir, List<string> parts, List<List<string>> o)
    {
        foreach (var p in Directory.EnumerateFileSystemEntries(dir))
        {
            var mine = new List<string>(parts) { System.IO.Path.GetFileName(p) };
            o.Add(mine);
            if (Directory.Exists(p) && (File.GetAttributes(p) & FileAttributes.ReparsePoint) == 0) Walk(p, mine, o);
        }
    }

    static int ByParts(List<string> a, List<string> b)
    {
        for (int i = 0; i < Math.Min(a.Count, b.Count); i++)
        {
            int c = CodePointOrder.It.Compare(a[i], b[i]);
            if (c != 0) return c;
        }
        return a.Count.CompareTo(b.Count);
    }

    static string Suffix(string name) { int i = name.LastIndexOf('.'); return i > 0 && i < name.Length - 1 ? name.Substring(i) : ""; }

    /** One file's paragraphs, as Chunks cuts them; none when the kernel doesn't read it. */
    static List<Chunk> Chunked(string p, string relPath, string name)
    {
        var o = new List<Chunk>();
        string text;
        try
        {
            if (!File.Exists(p) || new FileInfo(p).Length > MAX_FILE) return o;
            var raw = File.ReadAllBytes(p);
            if (System.Array.IndexOf(raw, (byte)0, 0, Math.Min(raw.Length, SNIFF)) >= 0) return o;
            text = Utf8.GetString(raw);
        }
        catch (Exception e) when (e is IOException || e is DecoderFallbackException || e is UnauthorizedAccessException) { return o; }
        var suf = Suffix(name).ToLowerInvariant();
        if (suf == ".html" || suf == ".htm") text = HtmlText(text);
        var lines = Splitlines(text);
        lines.Add("");
        var para = new List<string>();
        int start = 1, size = 0;
        for (int i = 1; i <= lines.Count; i++)
        {
            var line = lines[i - 1];
            if (para.Count > 0 && (Blank(line) || size + Len(line) > MAX_CHUNK))
            {
                o.Add(new Chunk(relPath, start, string.Join("\n", para)));
                para.Clear();
                size = 0;
            }
            if (!Blank(line))
            {
                if (para.Count == 0) start = i;
                para.Add(Take(line, MAX_CHUNK));
                size += Len(para[^1]) + 1;
            }
        }
        return o;
    }

    /** os.path.samefile, for a link: the same real path. (A hard link is not seen: .NET has no
     *  device and inode without a libc struct per platform.) */
    static bool SameFile(string a, string b) => File.Exists(a) && File.Exists(b) && Resolved(a) == Resolved(b);

    /** Whether p really is under one of roots, links followed to the end. */
    static bool LiesIn(string p, IEnumerable<string> roots) => roots.Any(r => Inside(p, r));

    static bool IsLink(string p)
    {
        try { return new FileInfo(p).LinkTarget != null; }
        catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { return false; }
    }

    /** A link to a file is read only when the file it comes to lies under pile or one of the folders in
     *  within; one that goes out is left out, and its name is added to left when it is given. */
    static List<Chunk> Chunks(string pile, string[]? skip = null, IEnumerable<string>? within = null, List<string>? left = null)
    {
        var roots = new List<string> { pile };
        if (within != null) roots.AddRange(within);
        var all = new List<List<string>>();
        Walk(pile, new List<string>(), all);
        all.Sort(ByParts);
        var o = new List<Chunk>();
        foreach (var rel in all)
        {
            var p = System.IO.Path.Combine(new[] { pile }.Concat(rel).ToArray());
            if (!File.Exists(p) || rel.Any(x => x.StartsWith('.'))) continue;
            if (skip != null && skip.Any(k => SameFile(p, k))) continue;
            if (IsLink(p) && !LiesIn(p, roots))
            {
                left?.Add(string.Join("/", rel));
                continue;
            }
            o.AddRange(Chunked(p, string.Join("/", rel), rel[^1]));
        }
        return o;
    }

    // ── sources: the person's files, read where they are kept (CONST-VI-9) ──
    /** One line of a list: the line, the path as written made whole with no link followed, the file it comes to. */
    record Entry(string Line, string Lex, string Real);

    /** The files a list names, in its order. */
    static List<Entry> Entries(string lst)
    {
        var o = new List<Entry>();
        string text;
        try { text = Utf8.GetString(File.ReadAllBytes(lst)); }
        catch (Exception e) when (e is IOException || e is DecoderFallbackException || e is UnauthorizedAccessException) { return o; }
        var dir = System.IO.Path.GetDirectoryName(Resolved(lst))!;
        foreach (var raw in Splitlines(text))
        {
            var line = Strip(raw);
            if (line == "" || line.StartsWith('#')) continue;
            var f = System.IO.Path.IsPathRooted(line) ? line : System.IO.Path.Combine(dir, line);
            o.Add(new Entry(line, System.IO.Path.GetFullPath(f), Resolved(f)));
        }
        return o;
    }

    /** The files a list names, in its order, each once. */
    static List<string> Listed(string lst)
    {
        var o = new List<string>();
        foreach (var e in Entries(lst)) if (!o.Contains(e.Real)) o.Add(e.Real);
        return o;
    }

    /** os.path.commonpath of absolute paths, part by part. */
    static string CommonPath(List<string> ps)
    {
        var first = ps[0].Split('/');
        int n = first.Length;
        foreach (var p in ps.Skip(1))
        {
            var parts = p.Split('/');
            int k = 0;
            while (k < n && k < parts.Length && parts[k] == first[k]) k++;
            n = k;
        }
        var root = string.Join("/", first.Take(n));
        return root == "" ? "/" : root;
    }

    /** A file named by a link, or by a path through one, is read only when it really lies under the folder
     *  that holds the name or one of the folders in within; one that goes out is left out, and its line is
     *  added to left when it is given. */
    static List<Chunk> ListChunks(string lst, string[]? skip = null, IEnumerable<string>? within = null, List<string>? left = null)
    {
        var files = new List<string>();
        foreach (var e in Entries(lst))
        {
            if (e.Real != e.Lex && !(skip != null && skip.Any(k => SameFile(e.Real, k))))
            {
                var roots = new List<string> { System.IO.Path.GetDirectoryName(e.Lex)! };
                if (within != null) roots.AddRange(within);
                if (!LiesIn(e.Real, roots))
                {
                    if (File.Exists(e.Real)) left?.Add(e.Line);
                    continue;
                }
            }
            if (!files.Contains(e.Real)) files.Add(e.Real);
        }
        var o = new List<Chunk>();
        if (files.Count == 0) return o;
        var root = CommonPath(files.Select(f => System.IO.Path.GetDirectoryName(f)!).ToList());
        var rels = files.Select(f => (parts: System.IO.Path.GetRelativePath(root, f).Split('/').ToList(), file: f)).ToList();
        rels.Sort((x, y) => ByParts(x.parts, y.parts));
        foreach (var (parts, file) in rels)
            if (!parts.Any(x => x.StartsWith('.')) && !(skip != null && skip.Any(k => SameFile(file, k)))) o.AddRange(Chunked(file, string.Join("/", parts), parts[^1]));
        return o;
    }

    /** Everything the box reads: its pile folder, then each source in name order, as NAME/path. */
    static (List<Chunk>? pile, string? why) PileOfBox(JObj cfg, List<string>? left = null)
    {
        var skip = new[] { "key", "old_key" }.Where(k => cfg.Has(k)).Select(k => (string)cfg[k]!).ToArray(); // their keys, never passages
        var here = new List<string>(); // the folders the box reads
        if (cfg.Has("pile")) here.Add((string)cfg["pile"]!);
        if (cfg.Get("sources") is JObj given)
            foreach (var k in given.Keys) if (!((string)given[k]!).StartsWith('@')) here.Add((string)given[k]!);
        var o = cfg.Has("pile") ? Chunks((string)cfg["pile"]!, skip, here, left) : new List<Chunk>();
        var tops = new HashSet<string>(o.Select(c => c.Path.Split('/')[0]), StringComparer.Ordinal);
        if (cfg.Get("sources") is JObj srcs)
        {
            var names = new List<string>(srcs.Keys);
            names.Sort(CodePointOrder.It);
            foreach (var name in names)
            {
                if (tops.Contains(name)) return (null, $"the source {name} has the name of a file or folder at the top of the pile");
                var at = (string)srcs[name]!;
                var gone = new List<string>();
                var part = at.StartsWith('@') ? ListChunks(at.Substring(1), skip, here, gone) : Chunks(at, skip, here, gone);
                left?.AddRange(gone.Select(n => name + "/" + n));
                foreach (var c in part) o.Add(new Chunk(name + "/" + c.Path, c.Line, c.Text) { Source = name });
            }
        }
        return (o, null);
    }

    /** NAME=FOLDER or NAME=@LIST as (name, where), or why not. */
    static (string? name, string? place, string? why) SourceOf(string given)
    {
        int eq = given.IndexOf('=');
        if (eq <= 0 || given.Substring(eq + 1) == "" || given.Substring(eq + 1) == "@")
            return (null, null, $"{given}: a source is NAME=FOLDER or NAME=@LIST");
        var name = given.Substring(0, eq);
        var at = given.Substring(eq + 1);
        if (name.Contains('/') || name.Contains('\\') || name.StartsWith('.'))
            return (null, null, $"{name}: a source's name is plain, no / and not starting with .");
        if (at.StartsWith('@'))
        {
            var l = at.Substring(1);
            if (!File.Exists(l)) return (null, null, $"{l}: a list of files is a file, and isn't there");
            var gone = Listed(l).Where(f => !File.Exists(f)).ToList();
            if (gone.Count > 0)
                return (null, null, $"{l} names {gone.Count} file{(gone.Count == 1 ? "" : "s")} that aren't there, the first {gone[0]}");
            return (name, "@" + Resolved(l), null);
        }
        if (!Directory.Exists(at)) return (null, null, $"{at} is not a folder");
        return (name, Resolved(at), null);
    }

    /** An exact rational, for the rank's scores. */
    readonly struct Q
    {
        public readonly BigInteger N, D;
        public Q(BigInteger n, BigInteger d) { N = n; D = d; }
        public Q Plus(Q o)
        {
            var n = N * o.D + o.N * D;
            var d = D * o.D;
            var g = BigInteger.GreatestCommonDivisor(n, d);
            return g.IsZero ? new Q(n, d) : new Q(n / g, d / g);
        }
        public int CompareTo(Q o) => (N * o.D).CompareTo(o.N * D);
    }

    /** kernel.py's parse_words: their words list as {their word: the folder's words}, or why not. */
    static (Dictionary<string, List<string>> alias, string? why) ParseWords(string text)
    {
        var o = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        var order = new List<string>();
        var lines = Splitlines(text);
        for (int n = 1; n <= lines.Count; n++)
        {
            var s = Strip(lines[n - 1]);
            if (s.Length == 0 || s.StartsWith('#')) continue;
            int eq = s.IndexOf('=');
            var left = eq < 0 ? s : s.Substring(0, eq);
            var right = eq < 0 ? "" : s.Substring(eq + 1);
            var theirs = right.Split(',').Select(x => Words(x)).ToList();
            if (eq < 0 || Words(left).Count != 1 || theirs.Any(t => t.Count != 1))
                return (new Dictionary<string, List<string>>(StringComparer.Ordinal),
                    $"words list line {n}: one word = one or more words, a comma between");
            var her = Words(left)[0];
            if (!o.ContainsKey(her)) { o[her] = new List<string>(); order.Add(her); }
            foreach (var t in theirs) if (t[0] != her && !o[her].Contains(t[0])) o[her].Add(t[0]);
        }
        var res = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var w in order)
            if (o[w].Count > 0) { var v = o[w].ToList(); v.Sort(CodePointOrder.It); res[w] = v; }
        return (res, null);
    }

    /** kernel.py's read_words: the list, its SHA-256, why not; kept like the key. */
    static (Dictionary<string, List<string>>? alias, string sha, string? why) ReadWords(string file, string box)
    {
        if (Inside(file, box)) return (null, "", "the words list can't live inside the box");
        try
        {
            if (!OperatingSystem.IsWindows() && (Libc.Mode(file) & 0x3F) != 0) // 0o077
                return (null, "", $"{file} is readable beyond its owner; chmod 600 it");
            var raw = File.ReadAllBytes(file);
            string text;
            try { text = Utf8.GetString(raw); }
            catch (DecoderFallbackException) { return (null, "", "the words list could not be read: UnicodeDecodeError"); }
            var (alias, why) = ParseWords(text);
            if (why != null) return (null, "", why);
            return (alias, Hex(SHA256.HashData(raw)), null);
        }
        catch (FileNotFoundException) { return (null, "", "the words list could not be read: FileNotFoundError"); }
        catch (DirectoryNotFoundException) { return (null, "", "the words list could not be read: FileNotFoundError"); }
        catch (UnauthorizedAccessException) { return (null, "", "the words list could not be read: PermissionError"); }
        catch (IOException) { return (null, "", "the words list could not be read: OSError"); }
    }

    /** Their word holds where it, or a word their list reads it as, does. */
    static bool HeldBy(string w, HashSet<string> toks, Dictionary<string, List<string>> alias) =>
        Holds(w, toks) || (alias.TryGetValue(w, out var xs) && xs.Any(x => Holds(x, toks)));

    /** How many ASCII digits run from i. */
    static int Digits(string t, int i)
    {
        int j = i;
        while (j < t.Length && t[j] >= '0' && t[j] <= '9') j++;
        return Math.Max(0, j - i);
    }

    static string Date(string y, string m, string d)
    {
        bool ok = (y.StartsWith("19", StringComparison.Ordinal) || y.StartsWith("20", StringComparison.Ordinal))
            && string.CompareOrdinal(m, "01") >= 0 && string.CompareOrdinal(m, "12") <= 0
            && string.CompareOrdinal(d, "01") >= 0 && string.CompareOrdinal(d, "31") <= 0;
        if (ok && m == "02")
        {
            int n = int.Parse(y, System.Globalization.CultureInfo.InvariantCulture);
            ok = string.CompareOrdinal(d, n % 4 == 0 && (n % 100 != 0 || n % 400 == 0) ? "29" : "28") <= 0;
        }
        else if (ok && (m == "04" || m == "06" || m == "09" || m == "11"))
        {
            ok = string.CompareOrdinal(d, "30") <= 0;
        }
        return ok ? y + m + d : "";
    }

    /** kernel.py's newest: the latest ISO or compact date written in t, or "". */
    /** kernel.py's _day_month: a/b/y read only when it can't be misread. */
    static string DayMonth(string a, string b, string y)
    {
        int x = int.Parse(a, CultureInfo.InvariantCulture), z = int.Parse(b, CultureInfo.InvariantCulture);
        string Two(int v) => v.ToString("00", CultureInfo.InvariantCulture);
        if (x == z || (x > 12 && z <= 12)) return Date(y, Two(z), Two(x));
        if (z > 12 && x <= 12) return Date(y, Two(x), Two(z));
        return "";
    }

    static string Newest(string t)
    {
        string best = "";
        int i = 0;
        while (i < t.Length)
        {
            int n = Digits(t, i);
            if (n == 0) { i++; continue; }
            string got = "";
            if (n == 8)
                got = Date(t.Substring(i, 4), t.Substring(i + 4, 2), t.Substring(i + 6, 2));
            else if (n == 4 && i + 4 < t.Length && t[i + 4] == '-' && Digits(t, i + 5) == 2
                     && i + 7 < t.Length && t[i + 7] == '-' && Digits(t, i + 8) == 2)
            {
                got = Date(t.Substring(i, 4), t.Substring(i + 5, 2), t.Substring(i + 8, 2));
                if (got.Length > 0) n = 10;
            }
            else if (n <= 2 && i + n < t.Length && (t[i + n] == '/' || t[i + n] == '.'))
            {
                char sep = t[i + n];
                int m = Digits(t, i + n + 1), j = i + n + 1 + m;
                if (m >= 1 && m <= 2 && j < t.Length && t[j] == sep && Digits(t, j + 1) == 4)
                {
                    got = DayMonth(t.Substring(i, n), t.Substring(i + n + 1, m), t.Substring(j + 1, 4));
                    if (got.Length > 0) n = j + 5 - i;
                }
            }
            if (string.CompareOrdinal(got, best) > 0) best = got;
            i += n;
        }
        return best;
    }

    /** kernel.py's dates: each chunk's date, carried down its file; 0 for none. */
    static int[] Dates(List<Chunk> pile)
    {
        var o = new int[pile.Count];
        string? path = null;
        string cur = "";
        for (int i = 0; i < pile.Count; i++)
        {
            var c = pile[i];
            if (c.Path != path) { path = c.Path; cur = Newest(c.OwnPath); }
            var t = Newest(c.Text);
            if (string.CompareOrdinal(t, cur) > 0) cur = t;
            o[i] = cur.Length == 0 ? 0 : int.Parse(cur, System.Globalization.CultureInfo.InvariantCulture);
        }
        return o;
    }

    static List<Chunk> Rank(List<Chunk> pile, string bite, Dictionary<string, List<string>> alias)
    {
        var want = new List<string>();
        foreach (var w in Words(bite)) if (!FUNCTION.Contains(w) && !want.Contains(w)) want.Add(w);
        if (want.Count == 0) return new List<Chunk>();
        var when = Dates(pile);
        var held = new List<(Chunk c, HashSet<string> h, int d)>();
        for (int k = 0; k < pile.Count; k++)
        {
            var c = pile[k];
            var toks = new HashSet<string>(Words(c.Text), StringComparer.Ordinal);
            toks.UnionWith(Words(c.OwnPath)); // a folder's name is the person's word too
            toks = Forms(toks);
            var h = want.Where(w => HeldBy(w, toks, alias)).ToHashSet(StringComparer.Ordinal);
            if (new BigInteger(h.Count) * HOLD_DEN >= HOLD_NUM * want.Count) held.Add((c, h, when[k]));
        }
        var df = want.ToDictionary(w => w, w => held.Count(x => x.h.Contains(w)), StringComparer.Ordinal);
        var scored = new List<(Q s, Chunk c, int d)>();
        foreach (var (c, h, d) in held)
        {
            if (h.Count == 0) continue;
            var s = new Q(0, 1);
            foreach (var w in h) s = s.Plus(new Q(1, df[w]));
            scored.Add((s, c, d));
        }
        var copies = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var c in pile) copies[c.Id] = copies.TryGetValue(c.Id, out var n) ? n + 1 : 1;
        scored.Sort((x, y) =>
        {
            int c = y.s.CompareTo(x.s);
            if (c != 0) return c;
            c = copies[x.c.Id].CompareTo(copies[y.c.Id]); // said once before said every week
            if (c != 0) return c;
            if (x.d != y.d) return y.d.CompareTo(x.d);
            c = CodePointOrder.It.Compare(x.c.Path, y.c.Path);
            if (c != 0) return c;
            // a log grows downward: on one date, the later line is the newer one
            return x.d != 0 ? y.c.Line.CompareTo(x.c.Line) : x.c.Line.CompareTo(y.c.Line);
        });
        var o = new List<Chunk>(); // one id, one place
        foreach (var x in scored)
        {
            if (o.Count == TOP) break;
            if (!o.Any(y => y.Id == x.c.Id)) o.Add(x.c);
        }
        return o;
    }

    static JObj Hint(string why, string? where, string? next)
    {
        var m = Obj("why", why);
        if (where != null) m["where"] = where;
        if (next != null) m["next"] = next;
        return m;
    }

    static List<object?> Look(List<Chunk> pile, string bite, List<Chunk> served, Dictionary<string, List<string>> alias)
    {
        var o = new List<object?>();
        var ws = Words(bite);
        var want = new List<string>();
        foreach (var w in ws) if (!FUNCTION.Contains(w) && !want.Contains(w)) want.Add(w);
        if (want.Count == 0) o.Add(Hint("every word is a common one: name the thing you mean", null, null));
        var every = new HashSet<string>(StringComparer.Ordinal);
        foreach (var c in pile) { every.UnionWith(Forms(Words(c.Text))); every.UnionWith(Forms(Words(c.OwnPath))); }
        var absent = want.Where(w => !HeldBy(w, every, alias)).ToList();
        foreach (var w in want) // said, so a match their list made is never taken for theirs
        {
            if (Holds(w, every) || !alias.TryGetValue(w, out var xs)) continue;
            var read = xs.Where(x => Holds(x, every)).ToList();
            if (read.Count > 0) o.Add(Hint($"read {w} as {string.Join(", ", read)}, from your words list", null, null));
        }
        if (absent.Count > 0)
            o.Add(Hint("no file in your folder has " + string.Join(", ", absent), "it may be called something else there", NEXT["other words"]));
        foreach (var c in served)
        {
            var names = new List<string>();
            foreach (var nm in Defines(c.Text)) if (!names.Contains(nm)) names.Add(nm);
            foreach (var name in names)
            {
                var uses = new SortedSet<string>(CodePointOrder.It);
                foreach (var d in pile) if (!ReferenceEquals(d, c) && Named(d.Text, name) > 0) uses.Add(d.Path);
                if (Named(c.Text, name) > 1) uses.Add(c.Path);
                o.Add(Hint(name + " is defined at " + c.Path + ":" + c.Line,
                    uses.Count > 0 ? "also named in " + string.Join(", ", uses) : "nothing else in your folder names it", NEXT["unused"]));
            }
        }
        if (ws.Count > 0 && MAKE.Contains(ws[0])) o.Add(Hint("this asks for something made", null, NEXT["made"]));
        return o;
    }

    // ── the door ───────────────────────────────────────────────────────────
    static readonly string NOT_A_ROW = "a row is exactly {path, data, cites, claim}";

    static string? Door(object? prop, bool parsed, ISet<string> served)
    {
        var keys = new[] { "path", "data", "cites", "claim" };
        if (!parsed || prop is not JObj p || p.Count != 4 || !keys.All(p.Has)) return NOT_A_ROW;
        if (p["path"] is not string path || path.Length == 0 || path.StartsWith('/') || path.StartsWith('\\') || path.Split('/').Contains(".."))
            return "a path is plain and relative, inside the box";
        if (p["data"] is not string || p["cites"] is not List<object?>) return "data is text and cites a list";
        if (p["claim"] is not string claim || Blank(claim)) return "a claim says why";
        foreach (var c in (List<object?>)p["cites"]!) if (c is not string cs || !served.Contains(cs)) return "a cite that the last bite didn't serve";
        return null;
    }

    static void ReadAll(Stream f, byte[] buf)
    {
        int got = 0;
        while (got < buf.Length)
        {
            int n = f.Read(buf, got, buf.Length - got);
            if (n == 0) throw new EndOfStreamException();
            got += n;
        }
    }

    /** What the base class library only gained in .NET 7 (a file's Unix mode,
     *  a file made 0600 from the start), and realpath, which it never had.
     *  On .NET 7+ the library's own calls; before it, libc's, so the port runs
     *  back to .NET 5 (checked on 5.0.0). */
    static class Libc
    {
        [System.Runtime.InteropServices.DllImport("libc", SetLastError = true, EntryPoint = "realpath")]
        static extern IntPtr realpath(string path, IntPtr resolved);

        [System.Runtime.InteropServices.DllImport("libc")]
        static extern void free(IntPtr p);

        public static string? RealPath(string path)
        {
            var r = realpath(path, IntPtr.Zero);
            if (r == IntPtr.Zero) return null;
            try { return System.Runtime.InteropServices.Marshal.PtrToStringUTF8(r); } finally { free(r); }
        }

#if NET7_0_OR_GREATER
        public static int Mode(string path) => OperatingSystem.IsWindows() ? 0 : (int)File.GetUnixFileMode(path);

        public static FileStream CreateOwnerOnly(string path)
        {
            var opts = new FileStreamOptions { Mode = FileMode.CreateNew, Access = FileAccess.Write };
            if (!OperatingSystem.IsWindows()) opts.UnixCreateMode = UnixFileMode.UserRead | UnixFileMode.UserWrite;
            return new FileStream(path, opts);
        }
#else
        [System.Runtime.InteropServices.DllImport("libc", SetLastError = true, EntryPoint = "open")]
        static extern int open(string path, int flags, int mode);

        [System.Runtime.InteropServices.DllImport("libc", SetLastError = true, EntryPoint = "stat")]
        static extern int stat(string path, byte[] buf);

        [System.Runtime.InteropServices.DllImport("libc", SetLastError = true, EntryPoint = "__xstat")]
        static extern int xstat(int ver, string path, byte[] buf);

        static bool Mac => System.Runtime.InteropServices.RuntimeInformation.IsOSPlatform(System.Runtime.InteropServices.OSPlatform.OSX);
        static bool Arm64 => System.Runtime.InteropServices.RuntimeInformation.ProcessArchitecture == System.Runtime.InteropServices.Architecture.Arm64;

        /** st_mode from libc's struct stat: at byte 24 on Linux x86-64, 16 on
         *  Linux arm64, 4 (16-bit) on macOS. glibc before 2.33 has no `stat`
         *  symbol, only `__xstat`. */
        public static int Mode(string path)
        {
            if (OperatingSystem.IsWindows()) return 0;
            var buf = new byte[256];
            int rc;
            try { rc = stat(path, buf); }
            catch (EntryPointNotFoundException) { rc = xstat(Arm64 ? 0 : 1, path, buf); }
            if (rc != 0)
            {
                int errno = System.Runtime.InteropServices.Marshal.GetLastWin32Error();
                if (errno == 2) throw new FileNotFoundException(path);
                if (errno == 13) throw new UnauthorizedAccessException(path);
                throw new IOException(path);
            }
            return Mac ? BitConverter.ToUInt16(buf, 4) : BitConverter.ToInt32(buf, Arm64 ? 16 : 24);
        }

        public static FileStream CreateOwnerOnly(string path)
        {
            if (OperatingSystem.IsWindows()) return new FileStream(path, FileMode.CreateNew, FileAccess.Write);
            int flags = Mac ? (0x1 | 0x200 | 0x800) : (0x1 | 0x40 | 0x80); // O_WRONLY | O_CREAT | O_EXCL
            int fd = open(path, flags, 0x180); // 0o600
            if (fd < 0) throw new IOException($"{path} could not be created");
            return new FileStream(new Microsoft.Win32.SafeHandles.SafeFileHandle((IntPtr)fd, true), FileAccess.Write);
        }
#endif
    }

    // ── the record: genesis's, in the one script's format ──────────────────
    sealed class Read
    {
        public readonly List<JObj> Rows = new();
        public readonly List<string> Breaks = new();
    }

    /** str() of a value, as Python prints it in a message. */
    static string PyStr(object? v) => v switch
    {
        null => "None",
        bool b => b ? "True" : "False",
        BigInteger n => n.ToString(CultureInfo.InvariantCulture),
        _ => v.ToString() ?? "",
    };

    static Read ReadBytes(byte[] bytes)
    {
        var r = new Read();
        var data = Utf8.GetString(bytes);
        if (data.Length > 0 && !data.EndsWith('\n'))
        {
            r.Breaks.Add("torn tail: the last line is unterminated; a human looks first");
            return r;
        }
        object? prev = GENESIS;
        var lines = data.Length == 0 ? System.Array.Empty<string>() : data.Substring(0, data.Length - 1).Split('\n');
        for (int i = 0; i < lines.Length; i++)
        {
            object? row;
            try { row = Parser.Loads(lines[i]); } catch (Exception e) when (e is JsonError || e is FormatException || e is OverflowException) { row = null; }
            if (row is not JObj m || !ROW_KEYS.All(m.Has))
            {
                r.Breaks.Add($"line {i}: garbled, not a record row");
                continue;
            }
            var body = m.Copy();
            body.Remove("hash");
            string hash;
            try { hash = H256(Canon(body)); } catch (ArgumentException) { hash = ""; }
            if (!Equals(m["prev"], prev) || !Equals(hash, m["hash"])) r.Breaks.Add($"row {PyStr(m["n"])}: chain broken");
            if (m["n"] is not BigInteger n || n != r.Rows.Count)
            {
                var shown = m["n"] is string sn ? $"'{sn}'" : PyStr(m["n"]);
                r.Breaks.Add($"row {shown}: out of place, it is row {r.Rows.Count}");
            }
            r.Rows.Add(m);
            prev = m["hash"];
        }
        return r;
    }

    /** The record read as kernel.py reads it: without a lock. */
    static Read ReadRecord(string path)
    {
        if (!File.Exists(path)) return new Read();
        using var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        var bytes = new byte[f.Length];
        ReadAll(f, bytes);
        return ReadBytes(bytes);
    }

    [System.Runtime.InteropServices.DllImport("libc", SetLastError = true)]
    static extern int flock(int fd, int operation);
    const int LOCK_EX = 2;

    /** The record, opened for writing under the lock kernel.py takes: a
     *  blocking exclusive flock (libc's own; .NET's lock emulation is off, see
     *  Kernel.csproj, since it would also take a shared one on every read). On
     *  Windows there is none, as kernel.py has none there. */
    static FileStream Locked(string path)
    {
        var f = new FileStream(path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.ReadWrite);
        if (!OperatingSystem.IsWindows() && flock((int)f.SafeFileHandle.DangerousGetHandle(), LOCK_EX) != 0)
        {
            f.Dispose();
            throw new IOException("the record could not be locked");
        }
        return f;
    }

    // A served file's path as a bite row keeps it: HMAC-SHA-256 under the box's
    // place secret, never its name (#424). As kernel.py's place_mark.
    static string PlaceMark(JObj cfg, string path) =>
        Hmac(Convert.FromHexString((string)cfg["place_key"]!), Utf8.GetBytes(path));

    // A box made before places were marked gets its place secret once, under
    // the record's lock, as kernel.py's placed.
    static JObj Placed(string box, JObj cfg)
    {
        if (cfg.Has("place_key")) return cfg;
        using (Locked(System.IO.Path.Combine(box, "record.jsonl")))
        {
            var now = Config(box);
            if (!now.Has("place_key"))
            {
                var secret = new byte[32];
                RandomNumberGenerator.Fill(secret);
                now["place_key"] = Hex(secret);
                var next = System.IO.Path.Combine(box, "kernel.json.new");
                File.WriteAllText(next, DumpsDefault(now, true) + "\n", Utf8);
                File.Move(next, System.IO.Path.Combine(box, "kernel.json"), true);
            }
            return now;
        }
    }

    static JObj Append(string box, string ts, string kind, string who, JObj fields)
    {
        var path = System.IO.Path.Combine(box, "record.jsonl");
        JObj row;
        using (var f = Locked(path))
        {
            var existing = new byte[f.Length];
            ReadAll(f, existing);
            var r = ReadBytes(existing); // the true tail, read under the lock
            if (r.Breaks.Count > 0) throw new IOException(string.Join("; ", r.Breaks));
            bool sealedRow = kind == "seal" && who == "human";
            row = Obj("n", new BigInteger(r.Rows.Count), "kind", kind, "who", who, "family", "kernel",
                "standing", sealedRow ? "sealed" : "unattested", "version", VERSION, "ts", ts);
            var rest = fields.Copy();
            row["where"] = rest.Has("where") ? rest["where"] : null;
            rest.Remove("where");
            foreach (var k in rest.Keys) row[k] = rest[k];
            row["prev"] = r.Rows.Count > 0 ? r.Rows[^1]["hash"] : GENESIS;
            row["hash"] = H256(Canon(row));
            f.Seek(0, SeekOrigin.End);
            var line = Utf8.GetBytes(Canon(row) + "\n");
            f.Write(line);
            f.Flush(true);
        }
        // .NET can't fsync a directory; the first row's name rests on the file system's own journal
        return row;
    }

    // ── the box: theirs ────────────────────────────────────────────────────
    static JObj Config(string box) => (JObj)Parser.Loads(File.ReadAllText(System.IO.Path.Combine(box, "kernel.json"), Utf8))!;

    /** Path.resolve(): absolute, every link resolved as far as the path exists
     *  (libc's realpath on the deepest part that exists, the rest as written). */
    static string Resolved(string p)
    {
        var full = System.IO.Path.GetFullPath(p);
        if (OperatingSystem.IsWindows()) return full;
        var tail = new List<string>();
        var probe = full;
        while (!File.Exists(probe) && !Directory.Exists(probe))
        {
            var parent = System.IO.Path.GetDirectoryName(probe);
            if (parent == null) break;
            tail.Insert(0, System.IO.Path.GetFileName(probe));
            probe = parent;
        }
        var real = Libc.RealPath(probe) ?? probe;
        return tail.Count == 0 ? real : System.IO.Path.Combine(new[] { real }.Concat(tail).ToArray());
    }

    /** Whether the box and what it reads overlap: the box inside a folder it
     * reads, a folder it reads inside the box, or a file a list names inside
     * the box. `ats` are the pile and the sources' places, a list as @FILE. */
    static bool BoxReads(string box, IEnumerable<string> ats)
    {
        foreach (var at in ats)
        {
            if (at.StartsWith('@')) { if (Listed(at.Substring(1)).Any(f => Inside(f, box))) return true; }
            else if (Inside(box, at) || Inside(at, box)) return true;
        }
        return false;
    }
    static bool Inside(string p, string box)
    {
        var a = Resolved(p);
        var b = Resolved(box);
        return a == b || a.StartsWith(b.EndsWith('/') ? b : b + "/", StringComparison.Ordinal);
    }

    /** Whether a box reading `pile` and `srcs` (NAME -> folder or @list, as kernel.json holds them) would read `key` as a passage. */
    static bool InReach(string key, string? pile, IEnumerable<string> srcs)
    {
        var k = Resolved(key);
        if (pile != null && Inside(k, pile)) return true;
        foreach (var at in srcs)
            if (at.StartsWith('@') ? Listed(at.Substring(1)).Contains(k) : Inside(k, at)) return true;
        return false;
    }

    static (byte[]? key, string? why) ReadKey(string file, string box)
    {
        if (Inside(file, box)) return (null, "the key can't live inside the box");
        var reach = false;
        try // a box whose settings can't be read has no key to hide in it
        {
            var cfg = Config(box);
            reach = InReach(file, cfg.Get("pile") as string, cfg.Get("sources") is JObj ss ? ss.Keys.Select(n => (string)ss[n]!).ToList() : new List<string>());
        }
        catch (Exception e) when (e is IOException || e is UnauthorizedAccessException || e is InvalidCastException || e is FormatException) { reach = false; }
        if (reach) return (null, "the key can't live inside a folder the box reads");
        try
        {
            if (!OperatingSystem.IsWindows() && (Libc.Mode(file) & 0x3F) != 0) // 0o077
                return (null, $"{file} is readable beyond its owner; chmod 600 it");
            var hex = Strip(File.ReadAllText(file, Utf8));
            try { return (Convert.FromHexString(hex), null); } catch (FormatException) { return (null, "the key could not be read: ValueError"); }
        }
        catch (FileNotFoundException) { return (null, "the key could not be read: FileNotFoundError"); }
        catch (UnauthorizedAccessException) { return (null, "the key could not be read: PermissionError"); }
        catch (IOException) { return (null, "the key could not be read: OSError"); }
    }

    // ── what the box was made with, pinned on its record (#436) ────────────
    // As kernel.py's, less the key pair this port doesn't have: no `pub` is
    // pinned or checked, and a `move` row signed with one (`sig`) is passed
    // over, as kernel.py passes over a signature no pinned public half proves.
    static readonly byte[] KEY_ID = Encoding.ASCII.GetBytes("willow key id");
    static readonly string[] FOLDERS = { "pile_sha256", "sources_sha256" };
    const string OTHER_KEY = "kernel.json names another key than the one this box was made with";

    /** What the record keeps of a key: an HMAC under it of a fixed text. */
    static string KeyId(byte[] secret) => Hmac(secret, KEY_ID);

    /** Python's bool(x) for a value read from JSON. */
    static bool Truthy(object? o) => o switch
    {
        null => false,
        bool b => b,
        string str => str.Length > 0,
        BigInteger n => !n.IsZero,
        JObj m => m.Count > 0,
        List<object?> l => l.Count > 0,
        _ => true,
    };

    /** The hashes of the folders a box's settings read, as its boot row keeps
     *  them (null where it reads none). */
    static JObj FoldersOf(JObj cfg) => Obj(
        "pile_sha256", cfg.Has("pile") ? H256((string)cfg["pile"]!) : null,
        "sources_sha256", Truthy(cfg.Get("sources")) ? H256(Canon(cfg["sources"])) : null);

    /** A row's folders, {f: r.get(f)}: a missing one is null. */
    static JObj RowFolders(JObj r) => Obj("pile_sha256", r.Get("pile_sha256"), "sources_sha256", r.Get("sources_sha256"));

    /** Python's == for values read from JSON. */
    static bool JEquals(object? a, object? b)
    {
        if (a is JObj x && b is JObj y)
            return x.Count == y.Count && x.Keys.All(k => y.Has(k) && JEquals(x[k], y[k]));
        if (a is List<object?> la && b is List<object?> lb)
            return la.Count == lb.Count && la.Zip(lb).All(t => JEquals(t.First, t.Second));
        return object.Equals(a, b);
    }

    /** What a `move` row is proved over: the folders it moves the box to. */
    static string Moved(JObj r) => "folders:" + H256(Canon(RowFolders(r)));

    /** The file of the secret that proves HMAC seals, while the box names it. */
    static string? HmacAt(JObj cfg) => cfg.Get("key") is string at && at != "" ? at : null;

    /** What the record pins: KeyId and Folders (with FoldersAt, its row), each
     *  only once pinned; Why it can't be told, or null. */
    sealed class Pins
    {
        public string? KeyId;
        public JObj? Folders;
        public object? FoldersAt;
        public string? Why;
    }

    static Pins PinsOf(string box, List<JObj> rows, JObj cfg)
    {
        var pin = new Pins();
        (byte[]? key, string? why)? got = null; // the HMAC secret, read once and only if a row needs it
        foreach (var r in rows)
        {
            var kind = r.Get("kind");
            bool first = r.Get("n") is BigInteger n0 && n0.IsZero;
            if (kind is "pin" || (kind is "boot" && first))
            {
                if (pin.KeyId == null && r.Get("key_id") is string kid) pin.KeyId = kid;
                if (pin.Folders == null && FOLDERS.Any(r.Has))
                {
                    pin.Folders = RowFolders(r);
                    pin.FoldersAt = r.Get("n");
                }
            }
            else if (kind is "move")
            {
                bool? good;
                if (r.Has("sig")) good = false; // no public half is pinned here
                else
                {
                    if (got == null)
                    {
                        var at = HmacAt(cfg);
                        got = at != null ? ReadKey(at, box) : (null, "the box names no key");
                    }
                    if (got.Value.key != null && pin.KeyId != null && KeyId(got.Value.key) != pin.KeyId)
                        got = (null, OTHER_KEY);
                    if (got.Value.key == null) good = null;
                    else
                    {
                        var want = Utf8.GetBytes(Proof(got.Value.key, Moved(r), "move"));
                        var said = Utf8.GetBytes(PyStr(r.Get("proof")));
                        good = want.Length == said.Length && CryptographicOperations.FixedTimeEquals(want, said);
                    }
                }
                if (good == null)
                {
                    pin.Why = $"the box's folders were moved at row {PyStr(r.Get("n"))}, and that is checked with your key: {got!.Value.why}";
                    return pin;
                }
                if (good == true)
                {
                    pin.Folders = RowFolders(r);
                    pin.FoldersAt = r.Get("n");
                }
            }
        }
        return pin;
    }

    /** Why the box's settings aren't what its record pins, or null: other
     *  folders, or with `key` another key. A key that can't be read is not
     *  drift: what reads it says why. */
    static string? Drift(string box, List<JObj> rows, JObj cfg, bool key)
    {
        var pin = PinsOf(box, rows, cfg);
        if (pin.Why != null) return pin.Why;
        if (pin.Folders != null && !JEquals(pin.Folders, FoldersOf(cfg)))
            return $"kernel.json names other folders than the record holds (row {PyStr(pin.FoldersAt)}); if you moved them, run: kernel.py move";
        return KeyDrift(box, cfg, pin, key);
    }

    /** Drift's key: with `key`, the secret kernel.json names against the pinned id. */
    static string? KeyDrift(string box, JObj cfg, Pins pin, bool key)
    {
        var at = key && pin.KeyId != null ? HmacAt(cfg) : null;
        var secret = at != null ? ReadKey(at, box).key : null;
        if (secret != null && KeyId(secret) != pin.KeyId) return OTHER_KEY;
        return null;
    }

    /** A box from before keys and folders were pinned: what it reads now, and
     *  with `key` the key that is proving an act, pinned once, at first use. */
    static void PinFirst(string box, List<JObj> rows, JObj cfg, string ts, bool key)
    {
        var pin = PinsOf(box, rows, cfg);
        var more = new JObj();
        if (pin.Folders == null)
        {
            var now = FoldersOf(cfg);
            foreach (var f in FOLDERS) if (now[f] != null) more[f] = now[f];
        }
        var at = key && pin.KeyId == null ? HmacAt(cfg) : null;
        var secret = at != null ? ReadKey(at, box).key : null;
        if (secret != null) more["key_id"] = KeyId(secret);
        if (more.Count > 0) Append(box, ts, "pin", "kernel", more);
    }

    /** The sources a command line names (NAME=FOLDER or NAME=@LIST): (found,
     *  null), or (null, why not). */
    static (JObj? found, string? why) GivenSources(string? pile, List<string> froms)
    {
        var found = new SortedDictionary<string, string>(CodePointOrder.It);
        foreach (var given in froms)
        {
            var (name, place, why0) = SourceOf(given);
            if (why0 != null) return (null, why0);
            if (found.ContainsKey(name!)) return (null, $"{name}: a source's name is given once");
            var top = pile == null ? null : System.IO.Path.Combine(pile, name!);
            if (top != null && (File.Exists(top) || Directory.Exists(top))) return (null, $"{name}: the pile already holds that name at its top");
            found[name!] = place!;
        }
        if (pile == null && found.Count == 0) return (null, "a box reads a pile folder, sources, or both");
        var srcs = new JObj();
        foreach (var kv in found) srcs[kv.Key] = kv.Value;
        return (srcs, null);
    }

    /** kernel.py's move: their folders, moved, by a row proved with their key.
     *  Moving back to the folders the record holds needs no key. */
    static int Move(string box, string? pile, List<string> froms, string ts)
    {
        var r = ReadRecord(System.IO.Path.Combine(box, "record.jsonl"));
        if (RefusedBreaks(r)) return REFUSED;
        if (pile != null && !Directory.Exists(pile)) { Console.Error.WriteLine($"refused: {pile} is not a folder"); return REFUSED; }
        var (found0, why0) = GivenSources(pile, froms);
        if (why0 != null) { Console.Error.WriteLine($"refused: {why0}"); return REFUSED; }
        var found = found0!;
        var cfg = Config(box);
        var next = cfg.Copy();
        next.Remove("pile");
        next.Remove("sources");
        if (pile != null) next["pile"] = Resolved(pile);
        if (found.Count > 0) next["sources"] = found;
        var given = found.Keys.Select(k => (string)found[k]!).ToList();
        var pileNow = pile == null ? null : Resolved(pile);
        foreach (var kk in new[] { "key", "old_key" })
            if (cfg.Has(kk) && InReach((string)cfg[kk]!, pileNow, given))
            { Console.Error.WriteLine("refused: the key can't live inside a folder the box reads"); return REFUSED; }
        if (BoxReads(box, (pileNow == null ? new List<string>() : new List<string> { pileNow }).Concat(given)))
        { Console.Error.WriteLine("refused: the box can't live inside a folder it reads"); return REFUSED; }
        var target = FoldersOf(next);
        var pin = PinsOf(box, r.Rows, cfg);
        var why = pin.Why;
        if (why == null && pin.Folders != null && JEquals(pin.Folders, target))
        {
            if (!JEquals(next, cfg))
            {
                WriteConfig(box, next);
                Console.WriteLine("ready: this box reads the folders its record holds again");
            }
            else Console.WriteLine("ready: this box already reads these folders");
            return ALIVE;
        }
        why ??= KeyDrift(box, cfg, pin, true);
        var row = new JObj();
        foreach (var f in FOLDERS) if (target[f] != null) row[f] = target[f];
        byte[]? key = null;
        if (why == null) (key, why) = ReadKey((string)cfg["key"]!, box);
        if (why != null) { Console.Error.WriteLine($"refused: {why}"); return REFUSED; }
        PinFirst(box, r.Rows, cfg, ts, true);
        // the row first, as `words` does: settings never say more than the record
        var fields = row.Copy();
        fields["proof"] = Proof(key!, Moved(row), "move");
        var got = Append(box, ts, "move", "human", fields);
        WriteConfig(box, next);
        Console.WriteLine($"moved: this box reads its new folders from now on, row {PyStr(got["n"])} {((string)got["hash"]!).Substring(0, 16)}");
        return ALIVE;
    }

    /** kernel.json, replaced whole, never half written. */
    static void WriteConfig(string box, JObj cfg)
    {
        var next = System.IO.Path.Combine(box, "kernel.json.new");
        File.WriteAllText(next, DumpsDefault(cfg, true) + "\n", Utf8);
        File.Move(next, System.IO.Path.Combine(box, "kernel.json"), true);
    }

    static int Init(string box, string? pile, string key, string ts, string? wl, List<string> froms)
    {
        if (File.Exists(System.IO.Path.Combine(box, "record.jsonl"))) { Console.Error.WriteLine("refused: this box already has a record"); return REFUSED; }
        if (pile != null && !Directory.Exists(pile)) { Console.Error.WriteLine($"refused: {pile} is not a folder"); return REFUSED; }
        var (found0, why0) = GivenSources(pile, froms);
        if (why0 != null) { Console.Error.WriteLine($"refused: {why0}"); return REFUSED; }
        var found = found0!;
        if (Inside(key, box)) { Console.Error.WriteLine("refused: the key can't live inside the box"); return REFUSED; }
        var given = found.Keys.Select(k => (string)found[k]!).ToList();
        if (InReach(key, pile == null ? null : Resolved(pile), given)) { Console.Error.WriteLine("refused: the key can't live inside a folder the box reads"); return REFUSED; }
        if (BoxReads(box, (pile == null ? new List<string>() : new List<string> { Resolved(pile) }).Concat(given)))
        { Console.Error.WriteLine("refused: the box can't live inside a folder it reads"); return REFUSED; }
        if (wl != null && ReadWords(wl, box).why is string why) { Console.Error.WriteLine($"refused: {why}"); return REFUSED; }
        if (!File.Exists(key))
        {
            Directory.CreateDirectory(System.IO.Path.GetDirectoryName(System.IO.Path.GetFullPath(key))!);
            var secret = new byte[32];
            RandomNumberGenerator.Fill(secret);
            using var f = Libc.CreateOwnerOnly(key);
            f.Write(Encoding.ASCII.GetBytes(Hex(secret) + "\n"));
        }
        Directory.CreateDirectory(box);
        var placeSecret = new byte[32];
        RandomNumberGenerator.Fill(placeSecret);
        var cfg = Obj("key", Resolved(key), "place_key", Hex(placeSecret));
        var placed = Obj("loop", "open");
        // the key it is made with, by its id (#436); one that can't be read
        // here is pinned by the first act it proves
        if (ReadKey(key, box).key is byte[] made) placed["key_id"] = KeyId(made);
        if (pile != null)
        {
            cfg["pile"] = Resolved(pile);
            placed["pile_sha256"] = H256((string)cfg["pile"]!);
        }
        if (found.Count > 0)
        {
            cfg["sources"] = found;
            placed["sources_sha256"] = H256(Canon(found));
        }
        if (wl != null) cfg["words"] = Resolved(wl);
        File.WriteAllText(System.IO.Path.Combine(box, "kernel.json"), DumpsDefault(cfg, true) + "\n", Utf8);
        var row = Append(box, ts, "boot", "kernel", placed);
        Console.WriteLine($"ready: record started, row {PyStr(row["n"])} {((string)row["hash"]!).Substring(0, 16)}");
        return ALIVE;
    }

    /** kernel.py's relist: their words list, named after the box was made. The
     *  row first, then the settings; the list it replaced is the one the record
     *  last read through, and the same file edited since is a new list. */
    static int Relist(string box, string wl, string ts)
    {
        var (alias, sha, why) = ReadWords(wl, box);
        if (why != null) { Console.Error.WriteLine("refused: " + why); return REFUSED; }
        var r = ReadRecord(System.IO.Path.Combine(box, "record.jsonl"));
        if (r.Breaks.Count > 0) { Console.Error.WriteLine("refused: the record doesn't verify; nothing was changed"); return REFUSED; }
        var cfg = Config(box);
        var was = cfg.Get("words") as string;
        var named = new List<string>();
        foreach (var row0 in r.Rows)
            if (row0.Get("words_sha256") is string s && s != "") named.Add(s);
        var here = Resolved(wl);
        var same = was == here;
        if (same && (named.Count == 0 || named[named.Count - 1] == sha))
        {
            Console.WriteLine("ready: this box already reads " + was);
            return ALIVE;
        }
        var before = named.Count > 0 ? named[named.Count - 1] : was != null ? ReadWords(was, box).sha : "";
        var row = Append(box, ts, "words", "kernel", Obj("words_sha256", sha, "was_sha256", before));
        if (!same)
        {
            cfg["words"] = here;
            var next = System.IO.Path.Combine(box, "kernel.json.new");
            File.WriteAllText(next, DumpsDefault(cfg, true) + "\n", Utf8);
            File.Move(next, System.IO.Path.Combine(box, "kernel.json"), true);
        }
        var how = same ? "as it is now, edited since it was last read" : "from now on";
        Console.WriteLine($"ready: this box reads {wl} {how} ({alias!.Count} words), row {PyStr(row["n"])} {((string)row["hash"]!).Substring(0, 16)}");
        return ALIVE;
    }

    static Dictionary<string, JObj> Declined(string box, List<JObj> rows) => Sealed(box, rows, new List<string>(), "decline");

    // What waits on the person: each proposal that passed the door, neither
    // sealed nor declined, by subject, its first passing row; `order` gets the
    // subjects in the order first proposed. Counted once a thing to decide
    // (CONST-V-11).
    static Dictionary<string, JObj> Waiting(string box, List<JObj> rows, List<string> order)
    {
        var good = Sealed(box, rows, new List<string>());
        var no = Declined(box, rows);
        var o = new Dictionary<string, JObj>(StringComparer.Ordinal);
        foreach (var r in rows)
            if (r.Get("kind") is "proposal" && r.Get("verdict") is "pass" && r.Get("subject") is string s
                && !good.ContainsKey(s) && !no.ContainsKey(s) && !o.ContainsKey(s))
            { o[s] = r; order.Add(s); }
        return o;
    }

    // Why a suggestion that passed the door isn't offered again, or null: what
    // waits, was sealed or was declined is offered once (CONST-V-11).
    static string? Offered(string box, List<JObj> rows, string subj)
    {
        var ways = new (string Why, Dictionary<string, JObj> Held)[] {
            ("you approved it at row", Sealed(box, rows, new List<string>())),
            ("you declined it at row", Declined(box, rows)),
            ("already waiting on your seal, row", Waiting(box, rows, new List<string>())),
        };
        foreach (var (why, held) in ways)
            if (held.ContainsKey(subj)) return $"{why} {PyStr(held[subj]["n"])}";
        return null;
    }

    static Dictionary<string, JObj> Sealed(string box, List<JObj> rows, List<string> order, string act = "seal")
    {
        var cfg = Config(box);
        var (key, _) = ReadKey((string)cfg["key"]!, box);
        // only the key the record pins proves anything: a key kernel.json
        // names in its place proves nothing (#436)
        var pinned = PinsOf(box, rows, cfg).KeyId;
        if (key != null && pinned != null && KeyId(key) != pinned) key = null;
        var o = new Dictionary<string, JObj>(StringComparer.Ordinal);
        foreach (var r in rows)
        {
            if (r.Get("kind") is string k && k == act && key != null)
            {
                var subj = r.Has("subject") ? r["subject"] : "";
                string? asked = null;
                if (act == "seal" && r.Has("bite_key"))
                {
                    if (r["bite_key"] is not string named) continue;
                    asked = named;
                }
                var want = Utf8.GetBytes(Proof(key, subj as string ?? PyStr(subj), act, asked));
                var got = Utf8.GetBytes(PyStr(r.Has("proof") ? r["proof"] : null));
                if (want.Length == got.Length && CryptographicOperations.FixedTimeEquals(want, got))
                {
                    var s = (string)r["subject"]!;
                    if (!o.ContainsKey(s)) order.Add(s);
                    o[s] = r;
                }
            }
        }
        return o;
    }

    static bool RefusedBreaks(Read r)
    {
        if (r.Breaks.Count == 0) return false;
        Console.Error.WriteLine("refused:\n  " + string.Join("\n  ", r.Breaks));
        return true;
    }

    static string PropFile(string box, string subj) => System.IO.Path.Combine(box, "proposals", subj.Substring(9) + ".json");

    /** The question a proposal was last made under, from the record: the bite its last passing proposal row names (before row `before`, if it is not negative). null when the record names none. */
    static string? ProposedUnder(List<JObj> rows, string subj, int before = -1)
    {
        JObj? last = null;
        foreach (var r in rows)
        {
            if (before >= 0 && I(r["n"]) >= before) break;
            if (r.Get("kind") is "proposal" && r.Get("subject") is string s && s == subj && r.Get("verdict") is "pass") last = r;
        }
        var i = last?.Get("bite_row");
        if (i is not BigInteger bi || bi < 0 || bi >= rows.Count) return null;
        var b = rows[(int)bi];
        return b.Get("kind") is "bite" && b.Get("bite_key") is string key ? key : null;
    }

    /** What a seal stands on: (the proposal, the question it was sealed for, null), or (null, null, why not). The key signed the subject, the hash of the proposal's bytes, so the file is served only while it still hashes to that; and the question is the record's, never a field of the file. */
    static (JObj? Prop, string? Key, string? Why) Standing(string box, List<JObj> rows, string subj, JObj seal)
    {
        JObj prop;
        try
        {
            if (Parser.Loads(File.ReadAllText(PropFile(box, subj), Utf8)) is not JObj o
                || !new[] { "path", "data", "cites", "claim" }.All(k => o.Has(k))) throw new FormatException("not a proposal");
            prop = o;
        }
        catch (Exception) { return (null, null, "is missing or can't be read"); }
        if (SubjectOf(prop) != subj) return (null, null, "is not the bytes that were sealed");
        var key = seal.Has("bite_key") ? seal["bite_key"] as string : ProposedUnder(rows, subj, I(seal["n"]));
        if (key == null) return (null, null, "was made under no question the record names");
        return (prop, key, null);
    }

    static int Bite(string box, string text, string ts)
    {
        var r = ReadRecord(System.IO.Path.Combine(box, "record.jsonl"));
        if (RefusedBreaks(r)) return REFUSED;
        var key = BiteKey(text);
        if (key == null) { Console.Error.WriteLine("refused: a bite with no words"); return REFUSED; }
        // the folders it reads are the ones its record pins (#436)
        if (Drift(box, r.Rows, Config(box), false) is string drifted) { Console.Error.WriteLine($"refused: {drifted}"); return REFUSED; }
        PinFirst(box, r.Rows, Config(box), ts, false);
        var order = new List<string>();
        var sealedRows = Sealed(box, r.Rows, order);
        foreach (var subj in order) // a sealed answer for these words, first
        {
            var (prop, asked, why) = Standing(box, r.Rows, subj, sealedRows[subj]);
            if (why == null && asked == key)
            {
                Append(box, ts, "bite", "kernel", Obj("bite_key", key, "answered_by", subj, "served", new List<object?>()));
                Console.WriteLine(DumpsShown(Obj("state", "sealed", "answer", prop!["data"], "by", subj)));
                return ALIVE;
            }
        }
        var cfg = Placed(box, Config(box));
        var alias = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        string? listed = null;
        if (cfg.Has("words"))
        {
            var (got, sha, why) = ReadWords((string)cfg["words"]!, box);
            if (why != null) { Console.Error.WriteLine($"refused: {why}"); return REFUSED; }
            alias = got!;
            listed = sha;
        }
        var reads = new List<string>();
        if (cfg.Has("pile")) reads.Add((string)cfg["pile"]!);
        if (cfg.Get("sources") is JObj srcs0) foreach (var k in srcs0.Keys) reads.Add((string)srcs0[k]!);
        if (BoxReads(box, reads)) { Console.Error.WriteLine("refused: the box lives inside a folder it reads; lay it again outside"); return REFUSED; }
        var left = new List<string>();
        var (pile0, why1) = PileOfBox(cfg, left);
        if (why1 != null) { Console.Error.WriteLine($"refused: {why1}"); return REFUSED; }
        var pile = pile0!;
        var served = Rank(pile, text, alias);
        var refs = new List<object?>();
        var answers = new List<Chunk>();
        foreach (var c in served)
        {
            bool e = Echo(text, c.Text);
            refs.Add(Obj("id", c.Id, "place", PlaceMark(cfg, c.Path) + ":" + c.Line, "echo", e));
            if (!e) answers.Add(c);
        }
        var biteRow = Obj("bite_key", key, "served", refs);
        if (listed != null) biteRow["words_sha256"] = listed;
        Append(box, ts, "bite", "kernel", biteRow);
        var state = answers.Count > 0 ? "populated" : refs.Count > 0 ? "echo" : "empty";
        var doc = Obj("state", state, "bite_key", key);
        if (left.Count > 0) doc["left_out"] = left.Select(n => (object?)n).ToList(); // links out of what the box reads, named
        var shown = new List<object?>();
        for (int i = 0; i < served.Count; i++)
        {
            var shownRef = (JObj)refs[i]!;
            shown.Add(Obj("id", shownRef["id"], "where", served[i].Path + ":" + served[i].Line, "echo", shownRef["echo"],
                "text", served[i].Text));
        }
        doc["served"] = shown;
        var hints = Look(pile, text, answers.Count > 0 ? served : new List<Chunk>(), alias);
        if (hints.Count > 0) doc["look"] = hints;
        Console.WriteLine(DumpsShown(doc));
        return answers.Count > 0 ? ALIVE : ESCALATE;
    }

    static int Propose(string box, List<string> lines, string ts)
    {
        var r = ReadRecord(System.IO.Path.Combine(box, "record.jsonl"));
        if (RefusedBreaks(r)) return REFUSED;
        var last = Enumerable.Reverse(r.Rows).FirstOrDefault(x => x.Get("kind") is "bite");
        if (last == null) { Console.Error.WriteLine("refused: propose answers a bite; bite first"); return REFUSED; }
        var served = new HashSet<string>(StringComparer.Ordinal);
        if (last.Get("served") is List<object?> sv) foreach (var s in sv) served.Add((string)((JObj)s!)["id"]!);
        for (int i = 0; i < lines.Count; i++)
        {
            object? prop = null;
            bool parsed = true;
            try { prop = Parser.Loads(lines[i]); } catch (Exception e) when (e is JsonError || e is FormatException || e is OverflowException) { parsed = false; }
            var why = Door(prop, parsed, served);
            if (why == null)
                why = Offered(box, ReadRecord(System.IO.Path.Combine(box, "record.jsonl")).Rows, SubjectOf((JObj)prop!));
            if (why == null)
            {
                var p = (JObj)prop!;
                var subj = SubjectOf(p);
                Directory.CreateDirectory(System.IO.Path.Combine(box, "proposals"));
                var kept = p.Copy();
                kept["bite_key"] = last["bite_key"];
                File.WriteAllText(PropFile(box, subj), DumpsDefault(kept, false), Utf8);
                Append(box, ts, "proposal", "kernel", Obj("subject", subj, "verdict", "pass", "bite_row", last["n"]));
                Console.WriteLine($"pass  {subj}  waiting on your seal");
            }
            else
            {
                Append(box, ts, "proposal", "kernel", Obj("verdict", "refused", "line", new BigInteger(i), "why", why));
                Console.WriteLine($"refused  line {i}: {why}");
            }
        }
        // Passing the door is not acceptance: nothing propose reads is an answer
        // until the person seals it (CONST-0-1).
        return ESCALATE;
    }

    static int Seal(string box, string subj, string ts)
    {
        var r = ReadRecord(System.IO.Path.Combine(box, "record.jsonl"));
        if (RefusedBreaks(r)) return REFUSED;
        if (!r.Rows.Any(x => x.Get("kind") is "proposal" && x.Get("subject") is string s && s == subj))
        { Console.Error.WriteLine($"refused: {subj} is not a proposal in this box"); return REFUSED; }
        var no = Declined(box, r.Rows);
        if (no.ContainsKey(subj)) { Console.Error.WriteLine($"refused: you declined {subj} at row {PyStr(no[subj]["n"])}"); return REFUSED; }
        if (Drift(box, r.Rows, Config(box), true) is string drifted) { Console.Error.WriteLine($"refused: {drifted}"); return REFUSED; }
        var (key, why) = ReadKey((string)Config(box)["key"]!, box);
        if (key == null) { Console.Error.WriteLine($"refused: {why}"); return REFUSED; }
        var prop = (JObj)Parser.Loads(File.ReadAllText(PropFile(box, subj), Utf8))!;
        if (SubjectOf(prop) != subj) { Console.Error.WriteLine("refused: the proposal's bytes changed since it was proposed"); return REFUSED; }
        var asked = ProposedUnder(r.Rows, subj); // the question this is the answer to
        if (asked == null) { Console.Error.WriteLine($"refused: the record names no question {subj} was made under"); return REFUSED; }
        PinFirst(box, r.Rows, Config(box), ts, true);
        Append(box, ts, "seal", "human", Obj("subject", subj, "bite_key", asked, "proof", Proof(key, subj, "seal", asked)));
        var outPath = System.IO.Path.Combine(box, "written", (string)prop["path"]!);
        Directory.CreateDirectory(System.IO.Path.GetDirectoryName(outPath)!);
        File.WriteAllText(outPath, (string)prop["data"]!, Utf8);
        Console.WriteLine($"sealed {subj}; written to {System.IO.Path.GetRelativePath(box, outPath)}");
        return ALIVE;
    }

    static int Decline(string box, string subj, string ts)
    {
        var r = ReadRecord(System.IO.Path.Combine(box, "record.jsonl"));
        if (RefusedBreaks(r)) return REFUSED;
        if (!r.Rows.Any(x => x.Get("kind") is "proposal" && x.Get("subject") is string s && s == subj))
        { Console.Error.WriteLine($"refused: {subj} is not a proposal in this box"); return REFUSED; }
        foreach (var (done, said) in new[] { (Sealed(box, r.Rows, new List<string>()), "sealed"), (Declined(box, r.Rows), "declined") })
            if (done.ContainsKey(subj)) { Console.Error.WriteLine($"refused: you {said} {subj} at row {PyStr(done[subj]["n"])}"); return REFUSED; }
        var drifted = Drift(box, r.Rows, Config(box), true);
        var (key, why) = drifted != null ? (null, drifted) : ReadKey((string)Config(box)["key"]!, box);
        if (key == null) { Console.Error.WriteLine($"refused: {why}"); return REFUSED; }
        PinFirst(box, r.Rows, Config(box), ts, true);
        Append(box, ts, "decline", "human", Obj("subject", subj, "proof", Proof(key, subj, "decline")));
        Console.WriteLine($"declined {subj}; it won't be offered again");
        return ALIVE;
    }

    static int Verify(string box)
    {
        var r = ReadRecord(System.IO.Path.Combine(box, "record.jsonl"));
        if (r.Breaks.Count > 0) { Console.WriteLine(string.Join("\n", r.Breaks)); return REFUSED; }
        var order = new List<string>();
        var good = Sealed(box, r.Rows, order);
        var forged = r.Rows.Where(x => x.Get("kind") is "seal" && !(x.Get("subject") is string s && good.ContainsKey(s))).Select(x => PyStr(x["n"])).ToList();
        var no = Declined(box, r.Rows);
        var nos = r.Rows.Where(x => x.Get("kind") is "decline" && !(x.Get("subject") is string s && no.ContainsKey(s))).Select(x => PyStr(x["n"])).ToList();
        var drifted = new List<(string Subj, string Why)>();
        foreach (var subj in order)
        {
            var (prop, _, found) = Standing(box, r.Rows, subj, good[subj]);
            var why = found;
            if (why == null && !object.Equals(prop!.Get("bite_key"), ProposedUnder(r.Rows, subj))) why = "names another question than the record";
            if (why != null) drifted.Add((subj, why));
        }
        var unpinned = Drift(box, r.Rows, Config(box), true);
        if (unpinned != null) Console.WriteLine($"the chain holds; but {unpinned}");
        foreach (var (subj, why) in drifted) Console.WriteLine($"the chain holds; {subj} is sealed, but its proposal file {why}");
        if (forged.Count > 0) Console.WriteLine($"the chain holds; seal rows [{string.Join(", ", forged)}] don't prove under your key");
        if (nos.Count > 0) Console.WriteLine($"the chain holds; decline rows [{string.Join(", ", nos)}] don't prove under your key");
        if (forged.Count > 0 || nos.Count > 0 || drifted.Count > 0 || unpinned != null) return ESCALATE;
        Console.WriteLine($"the chain holds: {r.Rows.Count} rows, {good.Count} sealed");
        return ALIVE;
    }

    static int Out(string box, string ts)
    {
        var r = ReadRecord(System.IO.Path.Combine(box, "record.jsonl"));
        if (RefusedBreaks(r)) return REFUSED;
        var good = Sealed(box, r.Rows, new List<string>());
        // what they declined is not offered again (CONST-V-10), and what waits
        // is counted once (CONST-V-11)
        var waiting = new List<string>();
        Waiting(box, r.Rows, waiting);
        var tip = r.Rows.Count > 0 ? r.Rows[^1]["hash"] : GENESIS;
        Append(box, ts, "out", "kernel", Obj("waiting", new BigInteger(waiting.Count), "tip", tip));
        foreach (var s in waiting) Console.WriteLine($"waiting on your seal: {s}");
        Console.WriteLine($"{r.Rows.Count + 1} rows; {good.Count} sealed; {waiting.Count} waiting");
        return waiting.Count > 0 ? ESCALATE : ALIVE;
    }

    // ── the vectors: every case, answered, for compare.py ──────────────────
    static int Vectors(string casesFile, string resultsFile)
    {
        var c = (JObj)((JObj)Parser.Loads(File.ReadAllText(casesFile, Utf8))!)["cases"]!;
        List<JObj> Part(string k) => L(c[k]).Select(x => (JObj)x!).ToList();
        var res = new JObj();
        res["canon"] = Part("canon").Select(o => { var s = Canon(o["in"]); return (object?)Obj("canon", s, "sha256", H256(s)); }).ToList();
        res["words"] = Part("words").Select(o => { var t = (string)o["text"]!; return (object?)Obj("words", Words(t).Cast<object?>().ToList(), "bite_key", BiteKey(t)); }).ToList();
        var hm = (JObj)c["hmac"]!;
        res["hmac"] = Obj(
            "rfc4231", L(hm["rfc4231"]).Select(x => { var m = (JObj)x!; return (object?)Obj("mac", Hmac(Convert.FromHexString((string)m["key"]!), Convert.FromHexString((string)m["msg"]!))); }).ToList(),
            "seal", L(hm["seal"]).Select(x => { var m = (JObj)x!; return (object?)Obj("proof", Proof(Convert.FromHexString((string)m["key"]!), (string)m["subject"]!, "seal", m.Get("asked") as string)); }).ToList());
        res["html"] = Part("html").Select(o => (object?)Obj("out", HtmlText((string)o["in"]!))).ToList();
        res["holds"] = Part("holds").Select(o => (object?)Obj("out", Holds((string)o["w"]!, L(o["toks"]).Select(x => (string)x!).ToHashSet(StringComparer.Ordinal)))).ToList();
        res["echo"] = Part("echo").Select(o => (object?)Obj("out", Echo((string)o["bite"]!, (string)o["text"]!))).ToList();
        var piles = new List<List<Chunk>>();
        var tmp = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "kernel-vectors-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(tmp);
        try
        {
            int n = 0;
            foreach (var o in Part("chunks"))
            {
                var root = System.IO.Path.Combine(tmp, "pile" + n++);
                Directory.CreateDirectory(root);
                foreach (var f in L(o["pile"]).Select(x => (JObj)x!))
                {
                    var p = System.IO.Path.Combine(new[] { root }.Concat(L(f["parts"]).Select(x => (string)x!)).ToArray());
                    Directory.CreateDirectory(System.IO.Path.GetDirectoryName(p)!);
                    if (f.Has("b64")) File.WriteAllBytes(p, Convert.FromBase64String((string)f["b64"]!));
                    else File.WriteAllBytes(p, Utf8.GetBytes(string.Concat(Enumerable.Repeat((string)f["repeat"]!, I(f["n"]))) + (string)f["then"]!));
                }
                piles.Add(Chunks(root));
            }
        }
        finally { Directory.Delete(tmp, true); }
        res["chunks"] = piles.Select(ch => (object?)Obj("chunks", ch.Select(x => (object?)x.Json()).ToList())).ToList();
        // a case's words list, as the vectors hold it ({} when it has none)
        Dictionary<string, List<string>> AliasOf(JObj o)
        {
            var a = new Dictionary<string, List<string>>(StringComparer.Ordinal);
            if (o.Get("alias") is JObj m) foreach (var w in m.Keys) a[w] = L(m[w]).Select(x => (string)x!).ToList();
            return a;
        }
        res["rank"] = Part("rank").Select(o => (object?)Obj("ids", Rank(piles[I(o["pile"])], (string)o["bite"]!, AliasOf(o)).Select(x => (object?)x.Id).ToList())).ToList();
        res["newest"] = Part("newest").Select(o => (object?)Obj("newest", Newest((string)o["text"]!))).ToList();
        res["stem"] = Part("stem").Select(o => (object?)Obj("stem", Stem((string)o["w"]!))).ToList();
        res["wordlist"] = Part("wordlist").Select(o =>
        {
            var (alias, why) = ParseWords((string)o["text"]!);
            var m = Obj();
            foreach (var (w, ts) in alias) m[w] = ts.Select(x => (object?)x).ToList();
            return (object?)Obj("alias", m, "why", why);
        }).ToList();
        res["look"] = Part("look").Select(o =>
        {
            var pile = piles[I(o["pile"])];
            var served = L(o["served"]).Select(at => pile[I(at)]).ToList();
            return (object?)Obj("look", Look(pile, (string)o["bite"]!, served, AliasOf(o)));
        }).ToList();
        res["door"] = Part("door").Select(o =>
        {
            object? prop = null;
            bool parsed = true;
            try { prop = Parser.Loads((string)o["line"]!); } catch (Exception e) when (e is JsonError || e is FormatException || e is OverflowException) { parsed = false; }
            return (object?)Obj("why", Door(prop, parsed, L(o["served"]).Select(x => (string)x!).ToHashSet(StringComparer.Ordinal)));
        }).ToList();
        res["subject"] = Part("subject").Select(o => (object?)Obj("subject", SubjectOf((JObj)o["prop"]!))).ToList();
        File.WriteAllText(resultsFile, Canon(res) + "\n", Utf8);
        return ALIVE;
    }

    // ── the command line ───────────────────────────────────────────────────
    const string USAGE = "kernel.py: answers questions from your own files. Python 3.9+, stdlib only.\n" +
        "    python kernel.py init    --box DIR --pile FOLDER --key FILE [--words FILE]\n" +
        "    python kernel.py init    --box DIR [--pile FOLDER] --from NAME=FOLDER|NAME=@LIST ... --key FILE\n" +
        "    python kernel.py bite    --box DIR \"your question\"\n" +
        "    python kernel.py propose --box DIR --file SUGGESTIONS.jsonl\n" +
        "    python kernel.py seal    --box DIR proposal:<sha256>\n" +
        "    python kernel.py decline --box DIR proposal:<sha256>\n" +
        "    python kernel.py verify  --box DIR\n" +
        "    python kernel.py out     --box DIR\n" +
        "    python kernel.py words   --box DIR --words FILE\n" +
        "    python kernel.py move    --box DIR [--pile FOLDER] [--from NAME=FOLDER|NAME=@LIST ...]\n" +
        "    python kernel.py test";

    static int Run(string[] argv)
    {
        var dll = typeof(Kernel).Assembly.Location;
        var tables = Environment.GetEnvironmentVariable("KERNEL_TABLES")
            ?? System.IO.Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "vectors", "kernel_tables.json");
        LoadTables(tables);
        VERSION = File.Exists(dll) ? Sha256(File.ReadAllBytes(dll)) : GENESIS;
        if (argv.Length > 0 && argv[0] == "vectors")
        {
            if (argv.Length != 3) { Console.Error.WriteLine("vectors CASES.json RESULTS.json"); return REFUSED; }
            return Vectors(argv[1], argv[2]);
        }
        var verb = argv.Length > 0 ? argv[0] : "";
        var opts = new Dictionary<string, string>(StringComparer.Ordinal);
        var args = new List<string>();
        var froms = new List<string>();
        for (int i = 1; i < argv.Length; i++)
        {
            if (new[] { "--box", "--pile", "--key", "--file", "--now", "--words" }.Contains(argv[i])) opts[argv[i]] = i + 1 < argv.Length ? argv[++i] : "";
            else if (argv[i] == "--from") froms.Add(i + 1 < argv.Length ? argv[++i] : "");
            else args.Add(argv[i]);
        }
        string Opt(string k) => opts.TryGetValue(k, out var v) ? v : "";
        if (Opt("--box") == "") { Console.Error.WriteLine(USAGE); return REFUSED; }
        var box = Opt("--box");
        var ts = Opt("--now") != "" ? Opt("--now") : DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", CultureInfo.InvariantCulture);
        if (verb == "init" && (Opt("--pile") != "" || froms.Count > 0) && !froms.Contains("")
            && (!opts.ContainsKey("--pile") || Opt("--pile") != "") && Opt("--key") != "" && args.Count == 0)
            return Init(box, Opt("--pile") != "" ? Opt("--pile") : null, Opt("--key"), ts, Opt("--words") != "" ? Opt("--words") : null, froms);
        if (!File.Exists(System.IO.Path.Combine(box, "kernel.json"))) { Console.Error.WriteLine("refused: not a kernel box; init first"); return REFUSED; }
        if (verb == "move" && args.Count == 0 && !froms.Contains("") && (!opts.ContainsKey("--pile") || Opt("--pile") != ""))
            return Move(box, Opt("--pile") != "" ? Opt("--pile") : null, froms, ts);
        if (froms.Count > 0) { Console.Error.WriteLine(USAGE); return REFUSED; } // a source is named when the box is made, or moved, only
        if (verb == "words" && Opt("--words") != "" && args.Count == 0) return Relist(box, Opt("--words"), ts);
        if (verb == "bite" && args.Count == 1) return Bite(box, args[0], ts);
        if (verb == "propose" && Opt("--file") != "" && args.Count == 0) return Propose(box, Splitlines(Utf8.GetString(File.ReadAllBytes(Opt("--file")))), ts);
        if (verb == "seal" && args.Count == 1 && args[0].StartsWith("proposal:", StringComparison.Ordinal)) return Seal(box, args[0], ts);
        if (verb == "decline" && args.Count == 1 && args[0].StartsWith("proposal:", StringComparison.Ordinal)) return Decline(box, args[0], ts);
        if (verb == "verify" && args.Count == 0) return Verify(box);
        if (verb == "out" && args.Count == 0) return Out(box, ts);
        Console.Error.WriteLine(USAGE);
        return REFUSED;
    }

    public static int Main(string[] argv)
    {
        var utf8 = new UTF8Encoding(false);
        Console.OutputEncoding = utf8;
        Console.SetOut(new StreamWriter(Console.OpenStandardOutput(), utf8) { AutoFlush = true, NewLine = "\n" });
        Console.SetError(new StreamWriter(Console.OpenStandardError(), utf8) { AutoFlush = true, NewLine = "\n" });
        try { return Run(argv); }
        catch (IOException e) { Console.Error.WriteLine("refused: " + e.Message); return REFUSED; }
    }
}
