/*
 * Kernel.java: kernel.py in Java. JDK 11 or later, the standard library only
 * (checked on JDK 11.0.9 and JDK 15 from 2020, and on JDK 21).
 *
 *   javac -d out Kernel.java
 *   java -cp out Kernel init    --box DIR --pile FOLDER --key FILE
 *   java -cp out Kernel bite    --box DIR "your words"
 *   java -cp out Kernel propose --box DIR --file ROWS.jsonl
 *   java -cp out Kernel seal    --box DIR proposal:<sha256>
 *   java -cp out Kernel verify  --box DIR
 *   java -cp out Kernel out     --box DIR
 *   java -cp out Kernel vectors CASES.json RESULTS.json
 *
 * A port, not a translation to be trusted on its own: it answers
 * ../cases.json, and compare.py holds it to kernel.py byte for byte, both
 * ways (a box written here verifies under kernel.py, and the reverse).
 *
 * The kernel's four patterns are scanners here, not java.util.regex (the same
 * scanners as ../ts/kernel.ts): Java's case folding in a backreference isn't
 * Python's, which the vectors caught on <\u017fcript>...</SCRIPT>.
 *
 * What Python decides that Java decides differently is not retyped here. It
 * is loaded from kernel_tables.json, which gen.py reads out of Python:
 * which code points are word characters, what each lowercases to (and the
 * final-sigma context), what str.strip / str.splitlines / str.isdigit count,
 * the HTML5 entities and html.unescape's invalid-reference tables, and the
 * kernel's constants. So this JVM's Unicode version and regex engine never
 * decide a word. The tables are found at -Dkernel.tables, else
 * $KERNEL_TABLES, else kernel_tables.json in the working directory.
 *
 * Exit codes, the kernel's: 0 a human said it, 42 not enough information to
 * say a human said this was true, 2 refused.
 */

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.math.BigInteger;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class Kernel {
    static final int ALIVE = 0, ESCALATE = 42, REFUSED = 2;

    // ── JSON: Python's json.loads in, the kernel's canon out ────────────────
    /** JSON null, so a Java null never means two things. */
    static final Object NULL = new Object() {
        @Override public String toString() { return "None"; }
    };

    static final class Json {
        private final String s;
        private int i;

        private Json(String s) { this.s = s; }

        /** json.loads: whitespace " \t\n\r" around, one value, nothing after. */
        static Object loads(String text) {
            Json p = new Json(text);
            p.ws();
            Object v = p.value();
            p.ws();
            if (p.i != p.s.length()) throw new IllegalArgumentException("extra data");
            return v;
        }

        private void ws() {
            while (i < s.length() && " \t\n\r".indexOf(s.charAt(i)) >= 0) i++;
        }

        private Object value() {
            if (i >= s.length()) throw new IllegalArgumentException("expecting value");
            char c = s.charAt(i);
            switch (c) {
                case '{': return object();
                case '[': return array();
                case '"': return string();
                default:
            }
            if (s.startsWith("null", i)) { i += 4; return NULL; }
            if (s.startsWith("true", i)) { i += 4; return Boolean.TRUE; }
            if (s.startsWith("false", i)) { i += 5; return Boolean.FALSE; }
            if (s.startsWith("NaN", i)) { i += 3; return Double.NaN; }
            if (s.startsWith("Infinity", i)) { i += 8; return Double.POSITIVE_INFINITY; }
            if (s.startsWith("-Infinity", i)) { i += 9; return Double.NEGATIVE_INFINITY; }
            return number();
        }

        private Object number() {
            Matcher m = NUMBER.matcher(s).region(i, s.length());
            if (!m.lookingAt()) throw new IllegalArgumentException("expecting value");
            i = m.end();
            if (m.group(2) == null && m.group(3) == null) return new BigInteger(m.group(1));
            return Double.parseDouble(m.group());
        }

        private static final Pattern NUMBER =
            Pattern.compile("(-?(?:0|[1-9][0-9]*))(\\.[0-9]+)?([eE][-+]?[0-9]+)?");

        private Map<String, Object> object() {
            i++;
            Map<String, Object> out = new LinkedHashMap<>(); // a repeated key keeps its place, takes the last value
            ws();
            if (i < s.length() && s.charAt(i) == '}') { i++; return out; }
            while (true) {
                ws();
                if (i >= s.length() || s.charAt(i) != '"') throw new IllegalArgumentException("expecting key");
                String k = string();
                ws();
                if (i >= s.length() || s.charAt(i) != ':') throw new IllegalArgumentException("expecting :");
                i++;
                ws();
                out.put(k, value());
                ws();
                if (i < s.length() && s.charAt(i) == ',') { i++; continue; }
                if (i < s.length() && s.charAt(i) == '}') { i++; return out; }
                throw new IllegalArgumentException("expecting , or }");
            }
        }

        private List<Object> array() {
            i++;
            List<Object> out = new ArrayList<>();
            ws();
            if (i < s.length() && s.charAt(i) == ']') { i++; return out; }
            while (true) {
                ws();
                out.add(value());
                ws();
                if (i < s.length() && s.charAt(i) == ',') { i++; continue; }
                if (i < s.length() && s.charAt(i) == ']') { i++; return out; }
                throw new IllegalArgumentException("expecting , or ]");
            }
        }

        private String string() {
            i++; // the opening quote
            StringBuilder b = new StringBuilder();
            while (true) {
                if (i >= s.length()) throw new IllegalArgumentException("unterminated string");
                char c = s.charAt(i++);
                if (c == '"') return b.toString();
                if (c < 0x20) throw new IllegalArgumentException("invalid control character");
                if (c != '\\') { b.append(c); continue; }
                if (i >= s.length()) throw new IllegalArgumentException("unterminated escape");
                char e = s.charAt(i++);
                switch (e) {
                    case '"': b.append('"'); break;
                    case '\\': b.append('\\'); break;
                    case '/': b.append('/'); break;
                    case 'b': b.append('\b'); break;
                    case 'f': b.append('\f'); break;
                    case 'n': b.append('\n'); break;
                    case 'r': b.append('\r'); break;
                    case 't': b.append('\t'); break;
                    case 'u':
                        if (i + 4 > s.length()) throw new IllegalArgumentException("bad \\u escape");
                        b.append((char) Integer.parseInt(s.substring(i, i + 4), 16));
                        i += 4;
                        break;
                    default: throw new IllegalArgumentException("invalid escape");
                }
            }
        }
    }

    /** Code point order, as Python compares str: not UTF-16 unit order. */
    static final Comparator<String> BY_CODE_POINT = (a, b) -> {
        int i = 0, j = 0;
        while (i < a.length() && j < b.length()) {
            int x = a.codePointAt(i), y = b.codePointAt(j);
            if (x != y) return Integer.compare(x, y);
            i += Character.charCount(x);
            j += Character.charCount(y);
        }
        return Integer.compare(a.length() - i, b.length() - j);
    };

    /** Family A, `sorted_compact_utf8`: json.dumps(sort_keys=True,
     *  separators=(",", ":"), ensure_ascii=False). No floats: the kernel's
     *  rows never hold one, and a port must not invent repr(float). */
    static String canon(Object o) {
        StringBuilder b = new StringBuilder();
        dump(o, b, true, false);
        return b.toString();
    }

    /** json.dumps(o, sort_keys=sort) with Python's default separators and
     *  ensure_ascii=True: kernel.json and the proposal files. */
    static String dumpsDefault(Object o, boolean sort) {
        StringBuilder b = new StringBuilder();
        dumpSpaced(o, b, sort);
        return b.toString();
    }

    @SuppressWarnings("unchecked")
    private static void dump(Object o, StringBuilder b, boolean sort, boolean ascii) {
        if (o == NULL || o == null) { b.append("null"); return; }
        if (o instanceof Boolean) { b.append(((Boolean) o) ? "true" : "false"); return; }
        if (o instanceof BigInteger || o instanceof Integer || o instanceof Long) { b.append(o.toString()); return; }
        if (o instanceof String) { quote((String) o, b, ascii); return; }
        if (o instanceof List) {
            b.append('[');
            boolean first = true;
            for (Object v : (List<Object>) o) {
                if (!first) b.append(',');
                first = false;
                dump(v, b, sort, ascii);
            }
            b.append(']');
            return;
        }
        if (o instanceof Map) {
            Map<String, Object> m = (Map<String, Object>) o;
            List<String> keys = new ArrayList<>(m.keySet());
            if (sort) keys.sort(BY_CODE_POINT);
            b.append('{');
            boolean first = true;
            for (String k : keys) {
                if (!first) b.append(',');
                first = false;
                quote(k, b, ascii);
                b.append(':');
                dump(m.get(k), b, sort, ascii);
            }
            b.append('}');
            return;
        }
        throw new IllegalArgumentException("canon refuses " + o.getClass().getSimpleName());
    }

    @SuppressWarnings("unchecked")
    private static void dumpSpaced(Object o, StringBuilder b, boolean sort) {
        if (o instanceof List) {
            b.append('[');
            boolean first = true;
            for (Object v : (List<Object>) o) {
                if (!first) b.append(", ");
                first = false;
                dumpSpaced(v, b, sort);
            }
            b.append(']');
        } else if (o instanceof Map) {
            Map<String, Object> m = (Map<String, Object>) o;
            List<String> keys = new ArrayList<>(m.keySet());
            if (sort) keys.sort(BY_CODE_POINT);
            b.append('{');
            boolean first = true;
            for (String k : keys) {
                if (!first) b.append(", ");
                first = false;
                quote(k, b, true);
                b.append(": ");
                dumpSpaced(m.get(k), b, sort);
            }
            b.append('}');
        } else {
            dump(o, b, sort, true);
        }
    }

    private static void quote(String s, StringBuilder b, boolean ascii) {
        b.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': b.append("\\\""); break;
                case '\\': b.append("\\\\"); break;
                case '\n': b.append("\\n"); break;
                case '\r': b.append("\\r"); break;
                case '\t': b.append("\\t"); break;
                case '\b': b.append("\\b"); break;
                case '\f': b.append("\\f"); break;
                default:
                    if (c < 0x20 || (ascii && c > 0x7e)) b.append(String.format("\\u%04x", (int) c));
                    else b.append(c);
            }
        }
        b.append('"');
    }

    // ── hashing and the seal ────────────────────────────────────────────────
    static String hex(byte[] d) {
        StringBuilder b = new StringBuilder(d.length * 2);
        for (byte x : d) b.append(String.format("%02x", x & 0xff));
        return b.toString();
    }

    static byte[] unhex(String s) {
        if (s.length() % 2 != 0) throw new IllegalArgumentException("odd hex");
        byte[] out = new byte[s.length() / 2];
        for (int i = 0; i < out.length; i++) out[i] = (byte) Integer.parseInt(s.substring(2 * i, 2 * i + 2), 16);
        return out;
    }

    static String h256(String text) { return sha256(text.getBytes(StandardCharsets.UTF_8)); }

    static String sha256(byte[] data) {
        try {
            return hex(MessageDigest.getInstance("SHA-256").digest(data));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    static String hmac(byte[] key, byte[] msg) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            // an empty key is legal HMAC; SecretKeySpec refuses it, so pad one zero byte (same result)
            mac.init(new SecretKeySpec(key.length == 0 ? new byte[1] : key, "HmacSHA256"));
            return hex(mac.doFinal(msg));
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    /** onescript/sign.py hmac_parts(key, "seal", subject). */
    /** A served file's path as a bite row keeps it: HMAC-SHA-256 under the
     *  box's place secret, never its name (#424). As kernel.py's place_mark. */
    static String placeMark(Map<String, Object> cfg, String path) {
        return hmac(unhex((String) cfg.get("place_key")), path.getBytes(StandardCharsets.UTF_8));
    }

    /** A box made before places were marked gets its place secret once, under
     *  the record's lock, as kernel.py's placed. */
    static Map<String, Object> placed(Path box, Map<String, Object> cfg) throws IOException {
        if (cfg.containsKey("place_key")) return cfg;
        try (FileChannel f = FileChannel.open(box.resolve("record.jsonl"), StandardOpenOption.CREATE,
                 StandardOpenOption.WRITE, StandardOpenOption.APPEND);
             FileLock held = f.lock()) {
            assert held.isValid();
            cfg = config(box);
            if (!cfg.containsKey("place_key")) {
                byte[] k = new byte[32];
                new SecureRandom().nextBytes(k);
                cfg.put("place_key", hex(k));
                Path next = box.resolve("kernel.json.new");
                Files.writeString(next, dumpsDefault(cfg, true) + "\n");
                Files.move(next, box.resolve("kernel.json"), java.nio.file.StandardCopyOption.REPLACE_EXISTING,
                    java.nio.file.StandardCopyOption.ATOMIC_MOVE);
            }
        }
        return cfg;
    }

    static String proof(byte[] key, String subject) {
        return proof(key, subject, "seal");
    }

    /** The same over another act: "decline", for the person's No. */
    static String proof(byte[] key, String subject, String act) {
        return proof(key, subject, act, null);
    }

    /** A seal that names the question it answers is proved over that question's key too. */
    static String proof(byte[] key, String subject, String act, String asked) {
        String msg = asked == null ? act + "\u001f" + subject : act + "\u001f" + subject + "\u001f" + asked;
        return hmac(key, msg.getBytes(StandardCharsets.UTF_8));
    }

    // ── the tables: Python's decisions, read out of Python ──────────────────
    static final class Ranges {
        final int[] lo, hi;

        Ranges(List<Object> rs) {
            lo = new int[rs.size()];
            hi = new int[rs.size()];
            for (int i = 0; i < rs.size(); i++) {
                List<?> r = (List<?>) rs.get(i);
                lo[i] = ((BigInteger) r.get(0)).intValue();
                hi[i] = ((BigInteger) r.get(1)).intValue();
            }
        }

        boolean has(int c) {
            int a = 0, z = lo.length - 1;
            while (a <= z) {
                int m = (a + z) >>> 1;
                if (c < lo[m]) z = m - 1;
                else if (c > hi[m]) a = m + 1;
                else return true;
            }
            return false;
        }
    }

    static Ranges WORD, SPACE, DIGIT, CASED, IGNORABLE;
    static Map<Integer, String> LOWER;
    static Set<Integer> LINE_BREAKS, INVALID_CODEPOINTS;
    static Map<String, String> HTML5;
    static Map<Integer, String> INVALID_CHARREFS;
    static Map<Integer, Integer> CCC;
    static Map<Integer, int[]> DECOMP;
    static Map<Long, Integer> COMPOSE;
    static String GENESIS;
    static int TOP, SNIFF, MAX_FILE, MAX_CHUNK, ECHO_RUN, HOLD_NUM, HOLD_DEN;
    static Set<String> FUNCTION, MAKE, ROW_KEYS;
    static Map<String, String> NEXT;
    static String VERSION;

    @SuppressWarnings("unchecked")
    static void loadTables(Path path) throws IOException {
        Map<String, Object> t = (Map<String, Object>) Json.loads(Files.readString(path));
        WORD = new Ranges((List<Object>) t.get("word"));
        SPACE = new Ranges((List<Object>) t.get("space"));
        DIGIT = new Ranges((List<Object>) t.get("digit"));
        Map<String, Object> sigma = (Map<String, Object>) t.get("sigma");
        CASED = new Ranges((List<Object>) sigma.get("cased"));
        IGNORABLE = new Ranges((List<Object>) sigma.get("case_ignorable"));
        LOWER = new HashMap<>();
        for (Map.Entry<String, Object> e : ((Map<String, Object>) t.get("lower")).entrySet())
            LOWER.put(Integer.parseInt(e.getKey()), (String) e.getValue());
        LINE_BREAKS = new HashSet<>();
        for (Object o : (List<Object>) t.get("line_breaks")) LINE_BREAKS.add(((BigInteger) o).intValue());
        HTML5 = new HashMap<>();
        for (Map.Entry<String, Object> e : ((Map<String, Object>) t.get("html5")).entrySet())
            HTML5.put(e.getKey(), (String) e.getValue());
        INVALID_CHARREFS = new HashMap<>();
        for (Map.Entry<String, Object> e : ((Map<String, Object>) t.get("invalid_charrefs")).entrySet())
            INVALID_CHARREFS.put(Integer.parseInt(e.getKey()), (String) e.getValue());
        INVALID_CODEPOINTS = new HashSet<>();
        for (Object o : (List<Object>) t.get("invalid_codepoints")) INVALID_CODEPOINTS.add(((BigInteger) o).intValue());
        Map<String, Object> nfc = (Map<String, Object>) t.get("nfc");
        CCC = new HashMap<>();
        for (Map.Entry<String, Object> e : ((Map<String, Object>) nfc.get("ccc")).entrySet())
            CCC.put(Integer.parseInt(e.getKey()), ((BigInteger) e.getValue()).intValue());
        DECOMP = new HashMap<>();
        for (Map.Entry<String, Object> e : ((Map<String, Object>) nfc.get("decomp")).entrySet())
            DECOMP.put(Integer.parseInt(e.getKey()),
                    ((List<Object>) e.getValue()).stream().mapToInt(o -> ((BigInteger) o).intValue()).toArray());
        COMPOSE = new HashMap<>();
        for (Object o : (List<Object>) nfc.get("compose")) {
            List<Object> p = (List<Object>) o;
            COMPOSE.put(cpPair(((BigInteger) p.get(0)).intValue(), ((BigInteger) p.get(1)).intValue()),
                    ((BigInteger) p.get(2)).intValue());
        }
        Map<String, Object> kc = (Map<String, Object>) t.get("kernel");
        GENESIS = (String) kc.get("GENESIS");
        TOP = ((BigInteger) kc.get("TOP")).intValue();
        SNIFF = ((BigInteger) kc.get("SNIFF")).intValue();
        MAX_FILE = ((BigInteger) kc.get("MAX_FILE")).intValue();
        MAX_CHUNK = ((BigInteger) kc.get("MAX_CHUNK")).intValue();
        ECHO_RUN = ((BigInteger) kc.get("ECHO_RUN")).intValue();
        List<Object> hold = (List<Object>) kc.get("HOLD");
        HOLD_NUM = ((BigInteger) hold.get(0)).intValue();
        HOLD_DEN = ((BigInteger) hold.get(1)).intValue();
        FUNCTION = strings((List<Object>) kc.get("FUNCTION"));
        MAKE = strings((List<Object>) kc.get("MAKE"));
        ROW_KEYS = strings((List<Object>) kc.get("ROW_KEYS"));
        NEXT = new HashMap<>();
        for (Map.Entry<String, Object> e : ((Map<String, Object>) kc.get("NEXT")).entrySet())
            NEXT.put(e.getKey(), (String) e.getValue());

        TAG_FOLD = new HashMap<>();
        for (Map.Entry<String, Object> e : ((Map<String, Object>) t.get("tag_fold")).entrySet()) {
            Set<Integer> cs = new HashSet<>();
            for (Object o : (List<Object>) e.getValue()) cs.add(((BigInteger) o).intValue());
            TAG_FOLD.put(e.getKey().charAt(0), cs);
        }
        TAG_BACKREF = new HashMap<>();
        for (Map.Entry<String, Object> e : ((Map<String, Object>) t.get("tag_backref")).entrySet()) {
            Set<Long> ps = new HashSet<>();
            for (Object o : (List<Object>) e.getValue()) {
                List<Object> pr = (List<Object>) o;
                ps.add(pair(((BigInteger) pr.get(0)).intValue(), ((BigInteger) pr.get(1)).intValue()));
            }
            TAG_BACKREF.put(e.getKey().charAt(0), ps);
        }
    }

    static Map<Character, Set<Integer>> TAG_FOLD;
    static Map<Character, Set<Long>> TAG_BACKREF;

    static long pair(int a, int b) { return ((long) a << 32) | (b & 0xffffffffL); }


    private static Set<String> strings(List<Object> xs) {
        Set<String> out = new HashSet<>();
        for (Object o : xs) out.add((String) o);
        return out;
    }

    // ── str, as Python has it ───────────────────────────────────────────────
    static int[] cps(String s) { return s.codePoints().toArray(); }

    static String fromCps(int[] a, int from, int to) { return new String(a, from, to - from); }

    static int len(String s) { return s.codePointCount(0, s.length()); }

    /** str.lower: the table, and U+03A3 by CPython's final-sigma context. */
    static String lower(String s) {
        int[] a = cps(s);
        StringBuilder b = new StringBuilder(s.length());
        for (int i = 0; i < a.length; i++) {
            int c = a[i];
            if (c == 0x03A3) {
                b.append(finalSigma(a, i) ? "ς" : "σ");
            } else {
                String l = LOWER.get(c);
                if (l != null) b.append(l);
                else b.appendCodePoint(c);
            }
        }
        return b.toString();
    }

    private static long cpPair(int a, int b) { return ((long) a << 21) | b; }

    private static int ccc(int c) { return CCC.getOrDefault(c, 0); }

    /** unicodedata.normalize("NFC"): decompose, put marks in canonical order,
     * compose, by gen.py's tables, so this JVM's Unicode version never decides. */
    static int[] nfc(int[] a) {
        List<Integer> d = new ArrayList<>(a.length);
        for (int c : a) {
            if (c >= 0xAC00 && c <= 0xD7A3) {
                int s = c - 0xAC00;
                d.add(0x1100 + s / 588);
                d.add(0x1161 + s % 588 / 28);
                if (s % 28 != 0) d.add(0x11A7 + s % 28);
            } else if (DECOMP.containsKey(c)) {
                for (int x : DECOMP.get(c)) d.add(x);
            } else {
                d.add(c);
            }
        }
        for (int i = 1; i < d.size(); i++)
            for (int j = i; j > 0 && ccc(d.get(j)) != 0 && ccc(d.get(j - 1)) > ccc(d.get(j)); j--)
                d.set(j - 1, d.set(j, d.get(j - 1)));
        List<Integer> out = new ArrayList<>(d.size());
        int st = -1;
        for (int c : d) {
            int cc = ccc(c);
            if (st >= 0) {
                int last = ccc(out.get(out.size() - 1));
                if (out.size() - 1 == st || (last != 0 && last < cc)) {
                    int s = out.get(st);
                    if (s >= 0x1100 && s < 0x1113 && c >= 0x1161 && c < 0x1176) {
                        out.set(st, 0xAC00 + ((s - 0x1100) * 21 + c - 0x1161) * 28);
                        continue;
                    }
                    if (s >= 0xAC00 && s <= 0xD7A3 && (s - 0xAC00) % 28 == 0 && c >= 0x11A8 && c <= 0x11C2) {
                        out.set(st, s + c - 0x11A7);
                        continue;
                    }
                    Integer p = COMPOSE.get(cpPair(s, c));
                    if (p != null) {
                        out.set(st, p);
                        continue;
                    }
                }
            }
            if (cc == 0) st = out.size();
            out.add(c);
        }
        return out.stream().mapToInt(Integer::intValue).toArray();
    }

    private static boolean finalSigma(int[] a, int i) {
        int j = i - 1;
        while (j >= 0 && IGNORABLE.has(a[j])) j--;
        if (j < 0 || !CASED.has(a[j])) return false;
        j = i + 1;
        while (j < a.length && IGNORABLE.has(a[j])) j++;
        return j == a.length || !CASED.has(a[j]);
    }

    /** str.strip() == "" */
    static boolean blank(String s) {
        return s.codePoints().allMatch(SPACE::has);
    }

    /** str.strip() */
    static String strip(String s) {
        int[] a = cps(s);
        int i = 0, j = a.length;
        while (i < j && SPACE.has(a[i])) i++;
        while (j > i && SPACE.has(a[j - 1])) j--;
        return fromCps(a, i, j);
    }

    /** str.splitlines(): "\r\n" is one break; no terminators kept. */
    static List<String> splitlines(String s) {
        List<String> out = new ArrayList<>();
        int[] a = cps(s);
        int start = 0, i = 0;
        while (i < a.length) {
            int c = a[i];
            if (LINE_BREAKS.contains(c)) {
                out.add(fromCps(a, start, i));
                i += (c == '\r' && i + 1 < a.length && a[i + 1] == '\n') ? 2 : 1;
                start = i;
            } else {
                i++;
            }
        }
        if (start < a.length) out.add(fromCps(a, start, a.length));
        return out;
    }

    static String take(String s, int n) {
        int[] a = cps(s);
        return a.length <= n ? s : fromCps(a, 0, n);
    }

    // ── words and the bite key: onescript/words.py ──────────────────────────
    static List<String> words(String text) {
        List<String> out = new ArrayList<>();
        StringBuilder cur = new StringBuilder();
        for (int c : nfc(cps(lower(text)))) {
            if (WORD.has(c)) {
                cur.appendCodePoint(c);
            } else if (cur.length() > 0) {
                out.add(cur.toString());
                cur.setLength(0);
            }
        }
        if (cur.length() > 0) out.add(cur.toString());
        return out;
    }

    static String biteKey(String text) {
        List<String> ws = words(text);
        return ws.isEmpty() ? null : h256(String.join(" ", ws));
    }

    @SuppressWarnings("unchecked")
    static String subjectOf(Map<String, Object> prop) {
        Map<String, Object> four = new LinkedHashMap<>();
        for (String k : new String[] {"path", "data", "cites", "claim"}) four.put(k, prop.get(k));
        return "proposal:" + h256(canon(four));
    }

    // ── the pile ────────────────────────────────────────────────────────────
    // ── the scanners: the kernel's regular expressions, by hand (as in ../ts/kernel.ts) ──
    /** Python's \w: a word character or "_". */
    static boolean isW(int c) { return c == '_' || WORD.has(c); }

    private static int at(int[] a, int i) { return i < a.length ? a[i] : -1; }

    /** " " and one newline for each the match held: line numbers still point home. */
    private static String kept(int[] a, int from, int to) {
        int n = 0;
        for (int i = from; i < to; i++) if (a[i] == '\n') n++;
        return " " + "\n".repeat(n);
    }

    /** `<(script|style)\b.*?</\1\s*>|<!--.*?-->` under re.S | re.I, at `i` (a "<"):
     *  the name folds as re.I folds it (tag_fold); the closing name equals the
     *  opening one as re.I's backreference compares (tag_backref). */
    static int hiddenAt(int[] a, int i) {
        for (String name : new String[] {"script", "style"}) {
            int n = name.length();
            boolean ok = i + 1 + n <= a.length;
            for (int k = 0; ok && k < n; k++) ok = TAG_FOLD.get(name.charAt(k)).contains(a[i + 1 + k]);
            if (!ok) continue;
            int e = i + 1 + n;
            if (e < a.length && isW(a[e])) continue; // \b
            for (int k = e; k + 1 < a.length; k++) {
                if (a[k] != '<' || a[k + 1] != '/') continue;
                boolean same = k + 2 + n <= a.length;
                for (int x = 0; same && x < n; x++)
                    same = TAG_BACKREF.get(name.charAt(x)).contains(pair(a[i + 1 + x], a[k + 2 + x]));
                if (!same) continue;
                int p = k + 2 + n;
                while (p < a.length && SPACE.has(a[p])) p++;
                if (p < a.length && a[p] == '>') return p + 1;
            }
        }
        if (at(a, i + 1) == '!' && at(a, i + 2) == '-' && at(a, i + 3) == '-')
            for (int k = i + 4; k + 2 < a.length; k++) if (a[k] == '-' && a[k + 1] == '-' && a[k + 2] == '>') return k + 3;
        return -1;
    }

    static String hidden(String text) {
        int[] a = cps(text);
        StringBuilder b = new StringBuilder();
        int i = 0;
        while (i < a.length) {
            int m = a[i] == '<' ? hiddenAt(a, i) : -1;
            if (m >= 0) {
                b.append(kept(a, i, m));
                i = m;
            } else {
                b.appendCodePoint(a[i++]);
            }
        }
        return b.toString();
    }

    /** `<[^>]*>` */
    static String tags(String text) {
        int[] a = cps(text);
        StringBuilder b = new StringBuilder();
        int i = 0;
        while (i < a.length) {
            if (a[i] == '<') {
                int q = -1;
                for (int k = i + 1; k < a.length; k++) if (a[k] == '>') { q = k; break; }
                if (q >= 0) {
                    b.append(kept(a, i, q + 1));
                    i = q + 1;
                    continue;
                }
            }
            b.appendCodePoint(a[i++]);
        }
        return b.toString();
    }

    private static boolean isDec(int c) { return c >= '0' && c <= '9'; }

    private static boolean isHex(int c) { return isDec(c) || (c >= 'A' && c <= 'F') || (c >= 'a' && c <= 'f'); }

    private static final Set<Integer> NAME_STOP = Set.of((int) '\t', (int) '\n', (int) '\f', (int) ' ', (int) '<', (int) '&', (int) '#', (int) ';');

    /** html.unescape: `&(#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)`. */
    static String unescape(String s) {
        if (s.indexOf('&') < 0) return s;
        int[] a = cps(s);
        StringBuilder b = new StringBuilder();
        int i = 0;
        while (i < a.length) {
            if (a[i] != '&') {
                b.appendCodePoint(a[i++]);
                continue;
            }
            int j = i + 1;
            if (at(a, j) == '#') {
                if (isDec(at(a, j + 1))) {
                    j += 1;
                    while (j < a.length && isDec(a[j])) j++;
                } else if ((at(a, j + 1) == 'x' || at(a, j + 1) == 'X') && isHex(at(a, j + 2))) {
                    j += 2;
                    while (j < a.length && isHex(a[j])) j++;
                } else {
                    b.append('&');
                    i++;
                    continue;
                }
            } else {
                while (j < a.length && j - (i + 1) < 32 && !NAME_STOP.contains(a[j])) j++;
                if (j == i + 1) {
                    b.append('&');
                    i++;
                    continue;
                }
            }
            if (at(a, j) == ';') j++;
            b.append(charref(fromCps(a, i + 1, j)));
            i = j;
        }
        return b.toString();
    }

    private static final String[] KEYWORDS = {"def", "function", "sub", "class", "func", "fn"};

    private static boolean identHead(int c) { return c == '_' || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z'); }

    private static boolean identTail(int c) { return identHead(c) || isDec(c); }

    /** re.findall of `\b(?:def|function|sub|class|func|fn)\s+([A-Za-z_][A-Za-z0-9_]*)`. */
    static List<String> defines(String text) {
        int[] a = cps(text);
        List<String> out = new ArrayList<>();
        int p = 0;
        outer:
        while (p < a.length) {
            if (p == 0 || !isW(a[p - 1])) {
                for (String kw : KEYWORDS) {
                    int k = 0;
                    while (k < kw.length() && at(a, p + k) == kw.charAt(k)) k++;
                    if (k < kw.length()) continue;
                    int q = p + kw.length(), s0 = q;
                    while (q < a.length && SPACE.has(a[q])) q++;
                    if (q == s0 || !(q < a.length && identHead(a[q]))) continue;
                    int start = q;
                    while (q < a.length && identTail(a[q])) q++;
                    out.add(fromCps(a, start, q));
                    p = q;
                    continue outer;
                }
            }
            p++;
        }
        return out;
    }

    /** How many times `\bname\b` occurs (name is an identifier: \w all through). */
    static int named(String text, String name) {
        int[] a = cps(text), b = cps(name);
        int n = 0, p = 0;
        while (p + b.length <= a.length) {
            int k = 0;
            while (k < b.length && a[p + k] == b[k]) k++;
            if (k == b.length && (p == 0 || !isW(a[p - 1])) && (p + b.length == a.length || !isW(a[p + b.length]))) {
                n++;
                p += b.length;
            } else {
                p++;
            }
        }
        return n;
    }

    private static String charref(String s) {
        if (s.charAt(0) == '#') {
            String digits = s.charAt(1) == 'x' || s.charAt(1) == 'X' ? s.substring(2) : s.substring(1);
            while (digits.endsWith(";")) digits = digits.substring(0, digits.length() - 1);
            BigInteger num = new BigInteger(digits, s.charAt(1) == 'x' || s.charAt(1) == 'X' ? 16 : 10);
            if (num.compareTo(BigInteger.valueOf(0x10FFFF)) > 0) return "�";
            int n = num.intValue();
            if (INVALID_CHARREFS.containsKey(n)) return INVALID_CHARREFS.get(n);
            if (n >= 0xD800 && n <= 0xDFFF) return "�";
            if (INVALID_CODEPOINTS.contains(n)) return "";
            return new String(Character.toChars(n));
        }
        if (HTML5.containsKey(s)) return HTML5.get(s);
        int[] a = cps(s);
        for (int x = a.length - 1; x > 1; x--) {
            String head = fromCps(a, 0, x);
            if (HTML5.containsKey(head)) return HTML5.get(head) + fromCps(a, x, a.length);
        }
        return "&" + s;
    }

    static String htmlText(String text) {
        return unescape(tags(hidden(text)));
    }

    /** kernel.py's stem: an English word's plain form; only words of ASCII letters. */
    static String stem(String w) {
        if (w.length() < 3) return w;
        for (int i = 0; i < w.length(); i++) {
            char c = w.charAt(i);
            if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'))) return w;
        }
        String s = w;
        int n = s.length();
        if (n > 4 && (s.endsWith("ies") || s.endsWith("ied"))) s = s.substring(0, n - 3) + "y";
        else if (n > 4 && s.endsWith("ing")) s = s.substring(0, n - 3);
        else if (n > 3 && s.endsWith("ed") && !s.endsWith("eed")) s = s.substring(0, n - 2);
        else if (n > 3 && s.endsWith("s") && !s.endsWith("ss")) s = s.substring(0, n - 1);
        n = s.length();
        if (n > 3 && s.charAt(n - 1) == s.charAt(n - 2) && "aeiouls".indexOf(s.charAt(n - 1)) < 0) s = s.substring(0, --n);
        if (n > 2 && s.endsWith("e")) s = s.substring(0, n - 1);
        return s;
    }

    /** kernel.py's forms: words, and each one's plain form. */
    static Set<String> forms(List<String> ws) {
        Set<String> out = new HashSet<>(ws);
        for (String w : ws) out.add(stem(w));
        return out;
    }

    static boolean holds(String w, Set<String> toks) {
        if (toks.contains(w) || toks.contains(stem(w))) return true;
        if (len(w) < 4 || !w.codePoints().anyMatch(DIGIT::has)) return false;
        for (String t : toks) if (t.endsWith(w) || t.startsWith(w)) return true;
        return false;
    }

    static boolean echo(String bite, String text) {
        List<String> ws = words(bite), ts = words(text);
        int n = Math.min(ws.size(), ECHO_RUN);
        if (n < 3) return false;
        Set<List<String>> runs = new HashSet<>();
        for (int i = 0; i + n <= ts.size(); i++) runs.add(ts.subList(i, i + n));
        for (int i = 0; i + n <= ws.size(); i++) if (runs.contains(ws.subList(i, i + n))) return true;
        return false;
    }

    static final class Chunk {
        final String path, text, id;
        String source; // a source's name, which places it and is no word of it (CONST-VI-9)
        final int line;

        Chunk(String path, int line, String text) {
            this.path = path;
            this.line = line;
            this.text = text;
            this.id = h256(text);
        }

        Map<String, Object> json() {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("path", path);
            m.put("line", BigInteger.valueOf(line));
            m.put("text", text);
            m.put("id", id);
            return m;
        }
    }

    /** A chunk's path as its own folder names it: a source's name is no word of it. */
    static String ownPath(Chunk c) { return c.source == null ? c.path : c.path.substring(c.source.length() + 1); }

    /** Path.rglob("*"), sorted as Python sorts paths: by their parts. */
    private static void walk(Path dir, List<String> parts, List<List<String>> out) throws IOException {
        try (DirectoryStream<Path> ds = Files.newDirectoryStream(dir)) {
            for (Path p : ds) {
                List<String> mine = new ArrayList<>(parts);
                mine.add(p.getFileName().toString());
                out.add(mine);
                if (Files.isDirectory(p, LinkOption.NOFOLLOW_LINKS)) walk(p, mine, out);
            }
        }
    }

    static final Comparator<List<String>> BY_PARTS = (a, b) -> {
        for (int i = 0; i < Math.min(a.size(), b.size()); i++) {
            int c = BY_CODE_POINT.compare(a.get(i), b.get(i));
            if (c != 0) return c;
        }
        return Integer.compare(a.size(), b.size());
    };

    static String suffix(String name) {
        int i = name.lastIndexOf('.');
        return (i > 0 && i < name.length() - 1) ? name.substring(i) : "";
    }

    /** One file's paragraphs, as chunks cuts them; none when the kernel doesn't read it. */
    static List<Chunk> chunked(Path p, String relPath, String name) {
        List<Chunk> out = new ArrayList<>();
        String text;
        try {
            if (!Files.isRegularFile(p) || Files.size(p) > MAX_FILE) return out;
            byte[] raw = Files.readAllBytes(p);
            boolean nul = false;
            for (int i = 0; i < Math.min(raw.length, SNIFF); i++) nul |= raw[i] == 0;
            if (nul) return out;
            text = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(raw)).toString();
        } catch (IOException e) {
            return out;
        }
        String suf = suffix(name).toLowerCase(java.util.Locale.ROOT);
        if (suf.equals(".html") || suf.equals(".htm")) text = htmlText(text);
        List<String> lines = new ArrayList<>(splitlines(text));
        lines.add("");
        List<String> para = new ArrayList<>();
        int start = 1, size = 0;
        for (int i = 1; i <= lines.size(); i++) {
            String line = lines.get(i - 1);
            if (!para.isEmpty() && (blank(line) || size + len(line) > MAX_CHUNK)) {
                out.add(new Chunk(relPath, start, String.join("\n", para)));
                para.clear();
                size = 0;
            }
            if (!blank(line)) {
                if (para.isEmpty()) start = i;
                para.add(take(line, MAX_CHUNK));
                size += len(para.get(para.size() - 1)) + 1;
            }
        }
        return out;
    }

    static List<Chunk> chunks(Path pile) throws IOException { return chunks(pile, List.of()); }

    /** os.path.samefile: one file by two paths (a link, a hard link); false when either is not there. */
    static boolean sameFile(Path a, Path b) {
        try {
            return Files.isSameFile(a, b);
        } catch (IOException | RuntimeException e) {
            return false;
        }
    }

    static boolean anySame(Path p, List<Path> skip) {
        for (Path k : skip) if (sameFile(p, k)) return true;
        return false;
    }

    /** Whether p really is under one of roots, links followed to the end. */
    static boolean liesIn(Path p, List<Path> roots) {
        for (Path r : roots) if (inside(p, r)) return true;
        return false;
    }

    static List<Chunk> chunks(Path pile, List<Path> skip) throws IOException {
        return chunks(pile, skip, List.of(), null);
    }

    /** A link to a file is read only when the file it comes to lies under pile or one of the folders in
     *  inside; one that goes out is left out, and its name is added to left when it is given. */
    static List<Chunk> chunks(Path pile, List<Path> skip, List<Path> inside, List<String> left) throws IOException {
        List<Path> roots = new ArrayList<>();
        roots.add(pile);
        roots.addAll(inside);
        List<List<String>> all = new ArrayList<>();
        walk(pile, new ArrayList<>(), all);
        all.sort(BY_PARTS);
        List<Chunk> out = new ArrayList<>();
        for (List<String> rel : all) {
            Path p = pile;
            for (String part : rel) p = p.resolve(part);
            if (!Files.isRegularFile(p)) continue;
            boolean hidden = false;
            for (String part : rel) hidden |= part.startsWith(".");
            if (hidden || anySame(p, skip)) continue;
            if (Files.isSymbolicLink(p) && !liesIn(p, roots)) {
                if (left != null) left.add(String.join("/", rel));
                continue;
            }
            out.addAll(chunked(p, String.join("/", rel), rel.get(rel.size() - 1)));
        }
        return out;
    }

    // ── sources: the person's files, read where they are kept (CONST-VI-9) ──
    /** One line of a list: the line, the path as written made whole with no link followed, the file it comes to. */
    static final class Entry {
        final String line;
        final Path lex, real;

        Entry(String line, Path lex, Path real) { this.line = line; this.lex = lex; this.real = real; }
    }

    /** The files a list names, in its order. */
    static List<Entry> entries(Path lst) throws IOException {
        List<Entry> out = new ArrayList<>();
        Path dir = resolved(lst).getParent();
        for (String raw : splitlines(Files.readString(lst))) {
            String line = strip(raw);
            if (!line.isEmpty() && !line.startsWith("#")) {
                Path f = Path.of(line);
                f = f.isAbsolute() ? f : dir.resolve(f);
                out.add(new Entry(line, f.toAbsolutePath().normalize(), resolved(f)));
            }
        }
        return out;
    }

    /** The files a list names, in its order, each once. */
    static List<Path> listed(Path lst) throws IOException {
        List<Path> out = new ArrayList<>();
        for (Entry e : entries(lst)) if (!out.contains(e.real)) out.add(e.real);
        return out;
    }

    static List<Chunk> listChunks(Path lst, List<Path> skip) throws IOException {
        return listChunks(lst, skip, List.of(), null);
    }

    /** A file named by a link, or by a path through one, is read only when it really lies under the folder
     *  that holds the name or one of the folders in inside; one that goes out is left out, and its line is
     *  added to left when it is given. */
    static List<Chunk> listChunks(Path lst, List<Path> skip, List<Path> inside, List<String> left) throws IOException {
        List<Path> files = new ArrayList<>();
        for (Entry e : entries(lst)) {
            if (!e.real.equals(e.lex) && !anySame(e.real, skip)) {
                List<Path> roots = new ArrayList<>();
                roots.add(e.lex.getParent());
                roots.addAll(inside);
                if (!liesIn(e.real, roots)) {
                    if (left != null && Files.isRegularFile(e.real)) left.add(e.line);
                    continue;
                }
            }
            if (!files.contains(e.real)) files.add(e.real);
        }
        List<Chunk> out = new ArrayList<>();
        if (files.isEmpty()) return out;
        Path root = files.get(0).getParent();
        for (Path f : files) {
            while (!f.getParent().startsWith(root)) root = root.getParent();
        }
        List<Map.Entry<List<String>, Path>> rels = new ArrayList<>();
        for (Path f : files) {
            List<String> parts = new ArrayList<>();
            for (Path x : root.relativize(f)) parts.add(x.toString());
            rels.add(Map.entry(parts, f));
        }
        rels.sort((x, y) -> BY_PARTS.compare(x.getKey(), y.getKey()));
        for (Map.Entry<List<String>, Path> e : rels) {
            boolean hidden = false;
            for (String part : e.getKey()) hidden |= part.startsWith(".");
            if (!hidden && !anySame(e.getValue(), skip)) out.addAll(chunked(e.getValue(), String.join("/", e.getKey()), e.getKey().get(e.getKey().size() - 1)));
        }
        return out;
    }

    /** Everything the box reads: its pile folder, then each source in name order, as NAME/path. */
    static List<Chunk> pileOfBox(Map<String, Object> cfg) throws IOException { return pileOfBox(cfg, null); }

    @SuppressWarnings("unchecked")
    static List<Chunk> pileOfBox(Map<String, Object> cfg, List<String> left) throws IOException {
        List<Path> skip = new ArrayList<>(); // their keys, never passages
        for (String k : new String[] {"key", "old_key"}) if (cfg.containsKey(k)) skip.add(Path.of((String) cfg.get(k)));
        List<Path> here = new ArrayList<>(); // the folders the box reads
        if (cfg.containsKey("pile")) here.add(Path.of((String) cfg.get("pile")));
        Map<String, Object> given = (Map<String, Object>) cfg.getOrDefault("sources", new HashMap<String, Object>());
        for (Object v : given.values()) if (!((String) v).startsWith("@")) here.add(Path.of((String) v));
        List<Chunk> out = cfg.containsKey("pile") ? chunks(Path.of((String) cfg.get("pile")), skip, here, left) : new ArrayList<>();
        Set<String> tops = new HashSet<>();
        for (Chunk c : out) tops.add(c.path.split("/", -1)[0]);
        Map<String, Object> srcs = (Map<String, Object>) cfg.getOrDefault("sources", new HashMap<String, Object>());
        List<String> names = new ArrayList<>(srcs.keySet());
        names.sort(BY_CODE_POINT);
        for (String name : names) {
            if (tops.contains(name))
                throw new IllegalArgumentException("the source " + name + " has the name of a file or folder at the top of the pile");
            String at = (String) srcs.get(name);
            List<String> gone = new ArrayList<>();
            List<Chunk> part = at.startsWith("@") ? listChunks(Path.of(at.substring(1)), skip, here, gone) : chunks(Path.of(at), skip, here, gone);
            if (left != null) for (String n : gone) left.add(name + "/" + n);
            for (Chunk c : part) {
                Chunk x = new Chunk(name + "/" + c.path, c.line, c.text);
                x.source = name;
                out.add(x);
            }
        }
        return out;
    }

    /** NAME=FOLDER or NAME=@LIST as {name, where}, or {null, why}. */
    static String[] sourceOf(String given) throws IOException {
        int eq = given.indexOf('=');
        String name = eq < 0 ? given : given.substring(0, eq);
        String at = eq < 0 ? "" : given.substring(eq + 1);
        if (eq < 0 || name.isEmpty() || at.isEmpty() || at.equals("@"))
            return new String[] {null, given + ": a source is NAME=FOLDER or NAME=@LIST"};
        if (name.contains("/") || name.contains("\\") || name.startsWith("."))
            return new String[] {null, name + ": a source's name is plain, no / and not starting with ."};
        Path where = Path.of(at.startsWith("@") ? at.substring(1) : at);
        if (at.startsWith("@")) {
            if (!Files.isRegularFile(where)) return new String[] {null, where + ": a list of files is a file, and isn't there"};
            List<Path> gone = new ArrayList<>();
            for (Path f : listed(where)) if (!Files.isRegularFile(f)) gone.add(f);
            if (!gone.isEmpty())
                return new String[] {null, where + " names " + gone.size() + " file" + (gone.size() == 1 ? "" : "s")
                    + " that aren't there, the first " + gone.get(0)};
            return new String[] {name, "@" + resolved(where)};
        }
        if (!Files.isDirectory(where)) return new String[] {null, where + " is not a folder"};
        return new String[] {name, resolved(where).toString()};
    }

    /** An exact rational, for the rank's scores. */
    static final class Q implements Comparable<Q> {
        final BigInteger n, d;

        Q(BigInteger n, BigInteger d) {
            BigInteger g = n.gcd(d);
            this.n = g.signum() == 0 ? n : n.divide(g);
            this.d = g.signum() == 0 ? d : d.divide(g);
        }

        Q plus(Q o) { return new Q(n.multiply(o.d).add(o.n.multiply(d)), d.multiply(o.d)); }

        @Override public int compareTo(Q o) { return n.multiply(o.d).compareTo(o.n.multiply(d)); }
    }

    /** kernel.py's parse_words: their words list as {their word: the folder's words}, or why not. */
    static Object[] parseWords(String text) {
        Map<String, List<String>> out = new LinkedHashMap<>();
        List<String> lines = splitlines(text);
        for (int n = 1; n <= lines.size(); n++) {
            String s = strip(lines.get(n - 1));
            if (s.isEmpty() || s.startsWith("#")) continue;
            int eq = s.indexOf('=');
            String left = eq < 0 ? s : s.substring(0, eq), right = eq < 0 ? "" : s.substring(eq + 1);
            List<List<String>> theirs = new ArrayList<>();
            for (String x : right.split(",", -1)) theirs.add(words(x));
            boolean bad = eq < 0 || words(left).size() != 1;
            for (List<String> t : theirs) if (t.size() != 1) bad = true;
            if (bad)
                return new Object[] {new LinkedHashMap<String, List<String>>(),
                    "words list line " + n + ": one word = one or more words, a comma between"};
            String her = words(left).get(0);
            List<String> mine = out.computeIfAbsent(her, x -> new ArrayList<>());
            for (List<String> t : theirs) if (!t.get(0).equals(her) && !mine.contains(t.get(0))) mine.add(t.get(0));
        }
        Map<String, List<String>> res = new LinkedHashMap<>();
        for (Map.Entry<String, List<String>> e : out.entrySet()) {
            if (e.getValue().isEmpty()) continue;
            List<String> v = new ArrayList<>(e.getValue());
            v.sort(BY_CODE_POINT);
            res.put(e.getKey(), v);
        }
        return new Object[] {res, null};
    }

    /** kernel.py's read_words: [the list, its SHA-256, why not], kept like the key. */
    @SuppressWarnings("unchecked")
    static Object[] readWords(Path path, Path box) {
        if (inside(path, box)) return new Object[] {null, "", "the words list can't live inside the box"};
        try {
            try {
                for (PosixFilePermission x : Files.getPosixFilePermissions(path))
                    if (x.name().startsWith("GROUP") || x.name().startsWith("OTHERS"))
                        return new Object[] {null, "", path + " is readable beyond its owner; chmod 600 it"};
            } catch (UnsupportedOperationException e) {
                // not POSIX: as kernel.py, no mode check
            }
            byte[] raw = Files.readAllBytes(path);
            String text;
            try {
                text = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
                    .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT)
                    .decode(java.nio.ByteBuffer.wrap(raw)).toString();
            } catch (java.nio.charset.CharacterCodingException e) {
                return new Object[] {null, "", "the words list could not be read: UnicodeDecodeError"};
            }
            Object[] got = parseWords(text);
            if (got[1] != null) return new Object[] {null, "", got[1]};
            return new Object[] {got[0], hex(MessageDigest.getInstance("SHA-256").digest(raw)), null};
        } catch (IOException e) {
            return new Object[] {null, "", "the words list could not be read: " + pyErr(e)};
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** A case's words list, as the vectors hold it ({} when it has none). */
    @SuppressWarnings("unchecked")
    static Map<String, List<String>> aliasOf(Map<String, Object> m) {
        Map<String, List<String>> out = new LinkedHashMap<>();
        Object a = m.get("alias");
        if (a instanceof Map)
            for (Map.Entry<String, Object> e : ((Map<String, Object>) a).entrySet()) {
                List<String> v = new ArrayList<>();
                for (Object x : (List<Object>) e.getValue()) v.add((String) x);
                out.put(e.getKey(), v);
            }
        return out;
    }

    /** Their word holds where it, or a word their list reads it as, does. */
    static boolean heldBy(String w, Set<String> toks, Map<String, List<String>> alias) {
        if (holds(w, toks)) return true;
        for (String x : alias.getOrDefault(w, List.of())) if (holds(x, toks)) return true;
        return false;
    }

    /** How many ASCII digits run from {@code i}. */
    static int digits(String t, int i) {
        int j = i;
        while (j < t.length() && t.charAt(j) >= '0' && t.charAt(j) <= '9') j++;
        return Math.max(0, j - i);
    }

    static String date(String y, String m, String d) {
        boolean ok = (y.startsWith("19") || y.startsWith("20"))
                && m.compareTo("01") >= 0 && m.compareTo("12") <= 0
                && d.compareTo("01") >= 0 && d.compareTo("31") <= 0;
        if (ok && m.equals("02")) {
            int n = Integer.parseInt(y);
            ok = d.compareTo(n % 4 == 0 && (n % 100 != 0 || n % 400 == 0) ? "29" : "28") <= 0;
        } else if (ok && (m.equals("04") || m.equals("06") || m.equals("09") || m.equals("11"))) {
            ok = d.compareTo("30") <= 0;
        }
        return ok ? y + m + d : "";
    }

    /** kernel.py's newest: the latest ISO or compact date written in t, or "". */
    /** kernel.py's _day_month: a/b/y read only when it can't be misread. */
    static String dayMonth(String a, String b, String y) {
        int x = Integer.parseInt(a), z = Integer.parseInt(b);
        if (x == z || (x > 12 && z <= 12)) return date(y, String.format(java.util.Locale.ROOT, "%02d", z), String.format(java.util.Locale.ROOT, "%02d", x));
        if (z > 12 && x <= 12) return date(y, String.format(java.util.Locale.ROOT, "%02d", x), String.format(java.util.Locale.ROOT, "%02d", z));
        return "";
    }

    static String newest(String t) {
        String best = "";
        int i = 0, n;
        while (i < t.length()) {
            n = digits(t, i);
            if (n == 0) { i++; continue; }
            String got = "";
            if (n == 8) {
                got = date(t.substring(i, i + 4), t.substring(i + 4, i + 6), t.substring(i + 6, i + 8));
            } else if (n == 4 && i + 4 < t.length() && t.charAt(i + 4) == '-' && digits(t, i + 5) == 2
                    && i + 7 < t.length() && t.charAt(i + 7) == '-' && digits(t, i + 8) == 2) {
                got = date(t.substring(i, i + 4), t.substring(i + 5, i + 7), t.substring(i + 8, i + 10));
                if (!got.isEmpty()) n = 10;
            } else if (n <= 2 && i + n < t.length() && (t.charAt(i + n) == '/' || t.charAt(i + n) == '.')) {
                char sep = t.charAt(i + n);
                int m = digits(t, i + n + 1), j = i + n + 1 + m;
                if (m >= 1 && m <= 2 && j < t.length() && t.charAt(j) == sep && digits(t, j + 1) == 4) {
                    got = dayMonth(t.substring(i, i + n), t.substring(i + n + 1, j), t.substring(j + 1, j + 5));
                    if (!got.isEmpty()) n = j + 5 - i;
                }
            }
            if (got.compareTo(best) > 0) best = got;
            i += n;
        }
        return best;
    }

    /** kernel.py's dates: each chunk's date, carried down its file; 0 for none. */
    static int[] dates(List<Chunk> pile) {
        int[] out = new int[pile.size()];
        String path = null, cur = "";
        for (int i = 0; i < pile.size(); i++) {
            Chunk c = pile.get(i);
            if (!c.path.equals(path)) { path = c.path; cur = newest(ownPath(c)); }
            String t = newest(c.text);
            if (t.compareTo(cur) > 0) cur = t;
            out[i] = cur.isEmpty() ? 0 : Integer.parseInt(cur);
        }
        return out;
    }

    static List<Chunk> rank(List<Chunk> pile, String bite, Map<String, List<String>> alias) {
        Set<String> want = new LinkedHashSet<>(words(bite));
        want.removeAll(FUNCTION);
        if (want.isEmpty()) return new ArrayList<>();
        List<Chunk> heldC = new ArrayList<>();
        List<Set<String>> heldH = new ArrayList<>();
        List<Integer> heldD = new ArrayList<>();
        int[] when = dates(pile);
        for (int k = 0; k < pile.size(); k++) {
            Chunk c = pile.get(k);
            List<String> both = new ArrayList<>(words(c.text));
            both.addAll(words(ownPath(c))); // a folder's name is the person's word too
            Set<String> toks = forms(both);
            Set<String> h = new HashSet<>();
            for (String w : want) if (heldBy(w, toks, alias)) h.add(w);
            if ((long) h.size() * HOLD_DEN >= (long) HOLD_NUM * want.size()) {
                heldC.add(c);
                heldH.add(h);
                heldD.add(when[k]);
            }
        }
        Map<String, Integer> df = new HashMap<>();
        for (String w : want) {
            int n = 0;
            for (Set<String> h : heldH) if (h.contains(w)) n++;
            df.put(w, n);
        }
        List<Object[]> scored = new ArrayList<>();
        for (int i = 0; i < heldC.size(); i++) {
            Set<String> h = heldH.get(i);
            if (h.isEmpty()) continue;
            Q s = new Q(BigInteger.ZERO, BigInteger.ONE);
            for (String w : h) s = s.plus(new Q(BigInteger.ONE, BigInteger.valueOf(df.get(w))));
            scored.add(new Object[] {s, heldC.get(i), heldD.get(i)});
        }
        Map<String, Integer> copies = new HashMap<>();
        for (Chunk c : pile) copies.merge(c.id, 1, Integer::sum);
        scored.sort((x, y) -> {
            int c = ((Q) y[0]).compareTo((Q) x[0]);
            if (c != 0) return c;
            // what was said once before what is said every week
            c = Integer.compare(copies.get(((Chunk) x[1]).id), copies.get(((Chunk) y[1]).id));
            if (c != 0) return c;
            int dx = (Integer) x[2], dy = (Integer) y[2];
            if (dx != dy) return Integer.compare(dy, dx);
            Chunk a = (Chunk) x[1], b = (Chunk) y[1];
            c = BY_CODE_POINT.compare(a.path, b.path);
            if (c != 0) return c;
            // a log grows downward: on one date, the later line is the newer one
            return dx != 0 ? Integer.compare(b.line, a.line) : Integer.compare(a.line, b.line);
        });
        List<Chunk> out = new ArrayList<>();
        Set<String> shown = new HashSet<>(); // one id, one place
        for (Object[] s : scored) {
            if (out.size() == TOP) break;
            Chunk c = (Chunk) s[1];
            if (shown.add(c.id)) out.add(c);
        }
        return out;
    }

    static List<Map<String, Object>> look(List<Chunk> pile, String bite, List<Chunk> served,
            Map<String, List<String>> alias) {
        List<Map<String, Object>> out = new ArrayList<>();
        List<String> ws = words(bite);
        List<String> want = new ArrayList<>();
        for (String w : new LinkedHashSet<>(ws)) if (!FUNCTION.contains(w)) want.add(w);
        if (want.isEmpty()) out.add(hint("every word is a common one: name the thing you mean", null, null));
        Set<String> every = new HashSet<>();
        for (Chunk c : pile) {
            every.addAll(forms(words(c.text)));
            every.addAll(forms(words(ownPath(c))));
        }
        List<String> absent = new ArrayList<>();
        for (String w : want) if (!heldBy(w, every, alias)) absent.add(w);
        for (String w : want) { // said, so a match their list made is never taken for theirs
            if (holds(w, every)) continue;
            List<String> read = new ArrayList<>();
            for (String x : alias.getOrDefault(w, List.of())) if (holds(x, every)) read.add(x);
            if (!read.isEmpty())
                out.add(hint("read " + w + " as " + String.join(", ", read) + ", from your words list", null, null));
        }
        if (!absent.isEmpty())
            out.add(hint("no file in your folder has " + String.join(", ", absent),
                "it may be called something else there", NEXT.get("other words")));
        for (Chunk c : served) {
            for (String name : new LinkedHashSet<>(defines(c.text))) {
                TreeSet<String> uses = new TreeSet<>(BY_CODE_POINT);
                for (Chunk d : pile) if (d != c && named(d.text, name) > 0) uses.add(d.path);
                if (named(c.text, name) > 1) uses.add(c.path);
                out.add(hint(name + " is defined at " + c.path + ":" + c.line,
                    uses.isEmpty() ? "nothing else in your folder names it" : "also named in " + String.join(", ", uses),
                    NEXT.get("unused")));
            }
        }
        if (!ws.isEmpty() && MAKE.contains(ws.get(0))) out.add(hint("this asks for something made", null, NEXT.get("made")));
        return out;
    }

    private static Map<String, Object> hint(String why, String where, String next) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("why", why);
        if (where != null) m.put("where", where);
        if (next != null) m.put("next", next);
        return m;
    }

    // ── the door ────────────────────────────────────────────────────────────
    @SuppressWarnings("unchecked")
    static String door(Object prop, Set<String> served) {
        Set<String> keys = Set.of("path", "data", "cites", "claim");
        if (!(prop instanceof Map) || !((Map<String, Object>) prop).keySet().equals(keys))
            return "a row is exactly {path, data, cites, claim}";
        Map<String, Object> p = (Map<String, Object>) prop;
        Object path = p.get("path");
        if (!(path instanceof String) || ((String) path).isEmpty()
            || ((String) path).startsWith("/") || ((String) path).startsWith("\\")
            || Arrays.asList(((String) path).split("/", -1)).contains(".."))
            return "a path is plain and relative, inside the box";
        if (!(p.get("data") instanceof String) || !(p.get("cites") instanceof List))
            return "data is text and cites a list";
        if (!(p.get("claim") instanceof String) || blank((String) p.get("claim")))
            return "a claim says why";
        for (Object c : (List<Object>) p.get("cites"))
            if (!(c instanceof String) || !served.contains(c)) return "a cite that the last bite didn't serve";
        return null;
    }

    // ── the record: genesis's, in the one script's format ───────────────────
    static final class Read {
        final List<Map<String, Object>> rows = new ArrayList<>();
        final List<String> breaks = new ArrayList<>();
    }

    @SuppressWarnings("unchecked")
    static Read read(Path path) throws IOException {
        Read r = new Read();
        if (!Files.exists(path)) return r;
        String data;
        try {
            data = StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(Files.readAllBytes(path))).toString();
        } catch (CharacterCodingException e) {
            throw new IOException("the record is not UTF-8");
        }
        if (!data.isEmpty() && !data.endsWith("\n")) {
            r.breaks.add("torn tail: the last line is unterminated; a human looks first");
            return r;
        }
        String prev = GENESIS;
        String[] lines = data.isEmpty() ? new String[0] : data.substring(0, data.length() - 1).split("\n", -1);
        for (int i = 0; i < lines.length; i++) {
            Object row;
            try {
                row = Json.loads(lines[i]);
            } catch (RuntimeException e) {
                row = null;
            }
            if (!(row instanceof Map) || !((Map<String, Object>) row).keySet().containsAll(ROW_KEYS)) {
                r.breaks.add("line " + i + ": garbled, not a record row");
                continue;
            }
            Map<String, Object> m = (Map<String, Object>) row;
            Map<String, Object> body = new LinkedHashMap<>(m);
            body.remove("hash");
            String hash;
            try {
                hash = h256(canon(body));
            } catch (IllegalArgumentException e) {
                hash = "";
            }
            if (!Objects.equals(m.get("prev"), prev) || !Objects.equals(hash, m.get("hash")))
                r.breaks.add("row " + pyStr(m.get("n")) + ": chain broken");
            Object n = m.get("n");
            if (!(n instanceof BigInteger) || !n.equals(BigInteger.valueOf(r.rows.size())))
                r.breaks.add("row " + pyRepr(n) + ": out of place, it is row " + r.rows.size());
            r.rows.add(m);
            prev = m.get("hash") instanceof String ? (String) m.get("hash") : String.valueOf(m.get("hash"));
        }
        return r;
    }

    private static String pyRepr(Object o) {
        if (o instanceof String) return "'" + o + "'";
        if (o instanceof Boolean) return ((Boolean) o) ? "True" : "False";
        return String.valueOf(o);
    }

    static Map<String, Object> append(Path box, String ts, String kind, String who, Map<String, Object> fields)
        throws IOException {
        Path path = box.resolve("record.jsonl");
        Map<String, Object> row;
        try (FileChannel f = FileChannel.open(path, StandardOpenOption.CREATE, StandardOpenOption.WRITE,
                 StandardOpenOption.APPEND);
             FileLock held = f.lock()) {
            assert held.isValid();
            Read r = read(path); // the true tail, read under the lock
            if (!r.breaks.isEmpty()) throw new IOException(String.join("; ", r.breaks));
            boolean sealed = kind.equals("seal") && who.equals("human");
            row = new LinkedHashMap<>();
            row.put("n", BigInteger.valueOf(r.rows.size()));
            row.put("kind", kind);
            row.put("who", who);
            row.put("family", "kernel");
            row.put("standing", sealed ? "sealed" : "unattested");
            row.put("version", VERSION);
            row.put("ts", ts);
            Map<String, Object> rest = new LinkedHashMap<>(fields);
            row.put("where", rest.containsKey("where") ? rest.remove("where") : NULL);
            row.putAll(rest);
            row.put("prev", r.rows.isEmpty() ? GENESIS : r.rows.get(r.rows.size() - 1).get("hash"));
            row.put("hash", h256(canon(row)));
            f.write(ByteBuffer.wrap((canon(row) + "\n").getBytes(StandardCharsets.UTF_8)));
            f.force(true);
        }
        if (((BigInteger) row.get("n")).intValue() == 0) { // the new name survives a crash
            try (FileChannel d = FileChannel.open(box, StandardOpenOption.READ)) {
                d.force(true);
            } catch (IOException | UnsupportedOperationException e) {
                // a directory that can't be opened here: as kernel.py without O_DIRECTORY
            }
        }
        return row;
    }

    static Map<String, Object> fields(Object... kv) {
        Map<String, Object> m = new LinkedHashMap<>();
        for (int i = 0; i < kv.length; i += 2) m.put((String) kv[i], kv[i + 1] == null ? NULL : kv[i + 1]);
        return m;
    }

    // ── the box: theirs ─────────────────────────────────────────────────────
    @SuppressWarnings("unchecked")
    static Map<String, Object> config(Path box) throws IOException {
        return (Map<String, Object>) Json.loads(Files.readString(box.resolve("kernel.json")));
    }

    /** Path.resolve(): absolute, symlinks resolved as far as the path exists. */
    static Path resolved(Path p) {
        Path abs = p.toAbsolutePath().normalize();
        Path probe = abs;
        List<String> tail = new ArrayList<>();
        while (probe != null && !Files.exists(probe)) {
            tail.add(0, probe.getFileName().toString());
            probe = probe.getParent();
        }
        try {
            Path real = probe == null ? abs.getRoot() : probe.toRealPath();
            for (String t : tail) real = real.resolve(t);
            return real;
        } catch (IOException e) {
            return abs;
        }
    }

    /** Whether the box and what it reads overlap: the box inside a folder it
     * reads, a folder it reads inside the box, or a file a list names inside
     * the box. `ats` are the pile and the sources' places, a list as @FILE. */
    static boolean boxReads(Path box, List<String> ats) {
        for (String at : ats) {
            if (at.startsWith("@")) {
                try {
                    for (Path f : listed(Path.of(at.substring(1)))) if (inside(f, box)) return true;
                } catch (IOException e) {
                    // a list not readable now is read as nothing
                }
            } else if (inside(box, Path.of(at)) || inside(Path.of(at), box)) return true;
        }
        return false;
    }

    static boolean inside(Path p, Path box) { return resolved(p).startsWith(resolved(box)); }

    static final class Key {
        final byte[] key;
        final String why;

        Key(byte[] key, String why) { this.key = key; this.why = why; }
    }

    /** Whether a box reading `pile` and `srcs` (NAME -> folder or @list, as kernel.json holds them) would read `key` as a passage. */
    static boolean inReach(Path key, String pile, Map<String, ?> srcs) {
        Path k = resolved(key);
        if (pile != null && inside(k, Path.of(pile))) return true;
        for (Object v : srcs.values()) {
            String at = (String) v;
            try {
                if (at.startsWith("@") ? listed(Path.of(at.substring(1))).contains(k) : inside(k, Path.of(at))) return true;
            } catch (IOException e) {
                // a list that can't be read names nothing
            }
        }
        return false;
    }

    @SuppressWarnings("unchecked")
    static Key readKey(Path path, Path box) {
        if (inside(path, box)) return new Key(null, "the key can't live inside the box");
        boolean reach = false;
        try { // a box whose settings can't be read has no key to hide in it
            Map<String, Object> cfg = config(box);
            reach = inReach(path, (String) cfg.get("pile"), (Map<String, Object>) cfg.getOrDefault("sources", new HashMap<String, Object>()));
        } catch (IOException | RuntimeException e) {
            reach = false;
        }
        if (reach) return new Key(null, "the key can't live inside a folder the box reads");
        try {
            try {
                Set<PosixFilePermission> perms = Files.getPosixFilePermissions(path);
                for (PosixFilePermission x : perms)
                    if (x.name().startsWith("GROUP") || x.name().startsWith("OTHERS"))
                        return new Key(null, path + " is readable beyond its owner; chmod 600 it");
            } catch (UnsupportedOperationException e) {
                // not POSIX: as kernel.py, no mode check
            }
            return new Key(unhex(strip(Files.readString(path))), null);
        } catch (IOException e) {
            return new Key(null, "the key could not be read: " + pyErr(e));
        } catch (RuntimeException e) {
            return new Key(null, "the key could not be read: ValueError");
        }
    }

    private static String pyErr(IOException e) {
        if (e instanceof java.nio.file.NoSuchFileException) return "FileNotFoundError";
        if (e instanceof java.nio.file.AccessDeniedException) return "PermissionError";
        return "OSError";
    }

    // ── what the box was made with, pinned on its record (#436) ─────────────
    // As kernel.py's, less the key pair this port doesn't have: no `pub` is
    // pinned or checked, and a `move` row signed with one (`sig`) is passed
    // over, as kernel.py passes over a signature no pinned public half proves.
    static final byte[] KEY_ID = "willow key id".getBytes(StandardCharsets.UTF_8);
    static final String[] FOLDERS = {"pile_sha256", "sources_sha256"};
    static final String OTHER_KEY = "kernel.json names another key than the one this box was made with";

    /** What the record keeps of a key: an HMAC under it of a fixed text. */
    static String keyId(byte[] secret) { return hmac(secret, KEY_ID); }

    /** The hashes of the folders a box's settings read, as its boot row keeps
     *  them (NULL where it reads none). */
    static Map<String, Object> foldersOf(Map<String, Object> cfg) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("pile_sha256", cfg.containsKey("pile") ? h256((String) cfg.get("pile")) : NULL);
        out.put("sources_sha256", truthy(cfg.get("sources")) ? h256(canon(cfg.get("sources"))) : NULL);
        return out;
    }

    /** Python's bool(x) for a value read from JSON. */
    @SuppressWarnings("unchecked")
    static boolean truthy(Object o) {
        if (o == null || o == NULL) return false;
        if (o instanceof Boolean) return (Boolean) o;
        if (o instanceof String) return !((String) o).isEmpty();
        if (o instanceof BigInteger) return ((BigInteger) o).signum() != 0;
        if (o instanceof Map) return !((Map<String, Object>) o).isEmpty();
        if (o instanceof List) return !((List<Object>) o).isEmpty();
        return true;
    }

    /** A row's folders, {f: r.get(f)}: a missing one is NULL. */
    static Map<String, Object> rowFolders(Map<String, Object> r) {
        Map<String, Object> out = new LinkedHashMap<>();
        for (String f : FOLDERS) out.put(f, r.containsKey(f) ? r.get(f) : NULL);
        return out;
    }

    /** What a `move` row is proved over: the folders it moves the box to. */
    static String moved(Map<String, Object> r) { return "folders:" + h256(canon(rowFolders(r))); }

    /** The file of the secret that proves HMAC seals, while the box names it. */
    static Path hmacAt(Map<String, Object> cfg) {
        Object at = cfg.get("key");
        return at instanceof String && !((String) at).isEmpty() ? Path.of((String) at) : null;
    }

    /** What the record pins: keyId and folders (with foldersAt, its row), each
     *  only once pinned; why it can't be told, or null. */
    static final class Pins {
        String keyId;
        Map<String, Object> folders;
        Object foldersAt;
        String why;
    }

    static Pins pins(Path box, List<Map<String, Object>> rows, Map<String, Object> cfg) {
        Pins pin = new Pins();
        Key[] got = {null}; // the HMAC secret, read once and only if a row needs it
        for (Map<String, Object> r : rows) {
            Object kind = r.get("kind");
            boolean first = r.get("n") instanceof BigInteger && ((BigInteger) r.get("n")).signum() == 0;
            if ("pin".equals(kind) || ("boot".equals(kind) && first)) {
                if (pin.keyId == null && r.get("key_id") instanceof String) pin.keyId = (String) r.get("key_id");
                if (pin.folders == null && (r.containsKey(FOLDERS[0]) || r.containsKey(FOLDERS[1]))) {
                    pin.folders = rowFolders(r);
                    pin.foldersAt = r.get("n");
                }
            } else if ("move".equals(kind)) {
                Boolean good;
                if (r.containsKey("sig")) {
                    good = false; // no public half is pinned here
                } else {
                    if (got[0] == null) {
                        Path at = hmacAt(cfg);
                        got[0] = at != null ? readKey(at, box) : new Key(null, "the box names no key");
                    }
                    if (got[0].key != null && pin.keyId != null && !keyId(got[0].key).equals(pin.keyId))
                        got[0] = new Key(null, OTHER_KEY);
                    if (got[0].key == null) {
                        good = null;
                    } else {
                        good = MessageDigest.isEqual(proof(got[0].key, moved(r), "move").getBytes(StandardCharsets.UTF_8),
                            pyStr(r.containsKey("proof") ? r.get("proof") : NULL).getBytes(StandardCharsets.UTF_8));
                    }
                }
                if (good == null) {
                    pin.why = "the box's folders were moved at row " + r.get("n")
                        + ", and that is checked with your key: " + got[0].why;
                    return pin;
                }
                if (good) {
                    pin.folders = rowFolders(r);
                    pin.foldersAt = r.get("n");
                }
            }
        }
        return pin;
    }

    /** Why the box's settings aren't what its record pins, or null: other
     *  folders, or with `key` another key. A key that can't be read is not
     *  drift: what reads it says why. */
    static String drift(Path box, List<Map<String, Object>> rows, Map<String, Object> cfg, boolean key) {
        Pins pin = pins(box, rows, cfg);
        if (pin.why != null) return pin.why;
        if (pin.folders != null && !pin.folders.equals(foldersOf(cfg)))
            return "kernel.json names other folders than the record holds (row " + pin.foldersAt
                + "); if you moved them, run: kernel.py move";
        return keyDrift(box, cfg, pin, key);
    }

    /** drift's key: with `key`, the secret kernel.json names against the pinned id. */
    static String keyDrift(Path box, Map<String, Object> cfg, Pins pin, boolean key) {
        Path at = key && pin.keyId != null ? hmacAt(cfg) : null;
        byte[] secret = at != null ? readKey(at, box).key : null;
        if (secret != null && !keyId(secret).equals(pin.keyId)) return OTHER_KEY;
        return null;
    }

    /** A box from before keys and folders were pinned: what it reads now, and
     *  with `key` the key that is proving an act, pinned once, at first use. */
    static void pinFirst(Path box, List<Map<String, Object>> rows, Map<String, Object> cfg, String ts, boolean key)
        throws IOException {
        Pins pin = pins(box, rows, cfg);
        Map<String, Object> more = new LinkedHashMap<>();
        if (pin.folders == null)
            for (Map.Entry<String, Object> e : foldersOf(cfg).entrySet())
                if (e.getValue() != NULL) more.put(e.getKey(), e.getValue());
        Path at = key && pin.keyId == null ? hmacAt(cfg) : null;
        byte[] secret = at != null ? readKey(at, box).key : null;
        if (secret != null) more.put("key_id", keyId(secret));
        if (!more.isEmpty()) append(box, ts, "pin", "kernel", more);
    }

    /** The sources a command line names (NAME=FOLDER or NAME=@LIST):
     *  {found, null}, or {null, why not}. */
    static Object[] givenSources(Path pile, List<String> froms) throws IOException {
        java.util.TreeMap<String, Object> found = new java.util.TreeMap<>(BY_CODE_POINT);
        for (String given : froms) {
            String[] got = sourceOf(given);
            if (got[0] == null) return new Object[] {null, got[1]};
            if (found.containsKey(got[0])) return new Object[] {null, got[0] + ": a source's name is given once"};
            if (pile != null && Files.exists(pile.resolve(got[0])))
                return new Object[] {null, got[0] + ": the pile already holds that name at its top"};
            found.put(got[0], got[1]);
        }
        if (pile == null && found.isEmpty()) return new Object[] {null, "a box reads a pile folder, sources, or both"};
        return new Object[] {found, null};
    }

    /** kernel.py's move: their folders, moved, by a row proved with their key.
     *  Moving back to the folders the record holds needs no key. */
    @SuppressWarnings("unchecked")
    static int move(Path box, Path pile, List<String> froms, String ts) throws IOException {
        Read r = read(box.resolve("record.jsonl"));
        if (refusedBreaks(r)) return REFUSED;
        if (pile != null && !Files.isDirectory(pile)) {
            System.err.println("refused: " + pile + " is not a folder");
            return REFUSED;
        }
        Object[] given = givenSources(pile, froms);
        if (given[1] != null) {
            System.err.println("refused: " + given[1]);
            return REFUSED;
        }
        Map<String, Object> found = (Map<String, Object>) given[0];
        Map<String, Object> cfg = config(box);
        Map<String, Object> next = new LinkedHashMap<>(cfg);
        next.remove("pile");
        next.remove("sources");
        if (pile != null) next.put("pile", resolved(pile).toString());
        if (!found.isEmpty()) next.put("sources", found);
        String rp = pile != null ? resolved(pile).toString() : null;
        for (String kk : List.of("key", "old_key")) {
            if (cfg.containsKey(kk) && inReach(Path.of((String) cfg.get(kk)), rp, found)) {
                System.err.println("refused: the key can't live inside a folder the box reads");
                return REFUSED;
            }
        }
        List<String> ats = new ArrayList<>();
        if (rp != null) ats.add(rp);
        for (Object v : found.values()) ats.add((String) v);
        if (boxReads(box, ats)) {
            System.err.println("refused: the box can't live inside a folder it reads");
            return REFUSED;
        }
        Map<String, Object> target = foldersOf(next);
        Pins pin = pins(box, r.rows, cfg);
        String why = pin.why;
        if (why == null && target.equals(pin.folders)) {
            if (!next.equals(cfg)) {
                writeConfig(box, next);
                System.out.println("ready: this box reads the folders its record holds again");
            } else {
                System.out.println("ready: this box already reads these folders");
            }
            return ALIVE;
        }
        if (why == null) why = keyDrift(box, cfg, pin, true);
        Map<String, Object> row = new LinkedHashMap<>();
        for (Map.Entry<String, Object> e : target.entrySet())
            if (e.getValue() != NULL) row.put(e.getKey(), e.getValue());
        Key k = null;
        if (why == null) {
            k = readKey(Path.of((String) cfg.get("key")), box);
            why = k.why;
        }
        if (why != null) {
            System.err.println("refused: " + why);
            return REFUSED;
        }
        pinFirst(box, r.rows, cfg, ts, true);
        // the row first, as `words` does: settings never say more than the record
        Map<String, Object> f = new LinkedHashMap<>(row);
        f.put("proof", proof(k.key, moved(row), "move"));
        Map<String, Object> got = append(box, ts, "move", "human", f);
        writeConfig(box, next);
        System.out.println("moved: this box reads its new folders from now on, row " + got.get("n") + " "
            + ((String) got.get("hash")).substring(0, 16));
        return ALIVE;
    }

    /** kernel.json, replaced whole, never half written. */
    static void writeConfig(Path box, Map<String, Object> cfg) throws IOException {
        Path next = box.resolve("kernel.json.new");
        Files.writeString(next, dumpsDefault(cfg, true) + "\n");
        Files.move(next, box.resolve("kernel.json"), java.nio.file.StandardCopyOption.REPLACE_EXISTING,
            java.nio.file.StandardCopyOption.ATOMIC_MOVE);
    }

    static int init(Path box, Path pile, Path key, String ts, Path wl, List<String> froms) throws IOException {
        if (Files.exists(box.resolve("record.jsonl"))) {
            System.err.println("refused: this box already has a record");
            return REFUSED;
        }
        if (pile != null && !Files.isDirectory(pile)) {
            System.err.println("refused: " + pile + " is not a folder");
            return REFUSED;
        }
        Object[] given = givenSources(pile, froms);
        if (given[1] != null) {
            System.err.println("refused: " + given[1]);
            return REFUSED;
        }
        @SuppressWarnings("unchecked")
        Map<String, Object> found = (Map<String, Object>) given[0];
        if (inside(key, box)) {
            System.err.println("refused: the key can't live inside the box");
            return REFUSED;
        }
        if (inReach(key, pile != null ? resolved(pile).toString() : null, found)) {
            System.err.println("refused: the key can't live inside a folder the box reads");
            return REFUSED;
        }
        List<String> ats = new ArrayList<>();
        if (pile != null) ats.add(resolved(pile).toString());
        for (Object v : found.values()) ats.add((String) v);
        if (boxReads(box, ats)) {
            System.err.println("refused: the box can't live inside a folder it reads");
            return REFUSED;
        }
        if (wl != null) {
            Object why = readWords(wl, box)[2];
            if (why != null) {
                System.err.println("refused: " + why);
                return REFUSED;
            }
        }
        if (!Files.exists(key)) {
            if (key.toAbsolutePath().getParent() != null) Files.createDirectories(key.toAbsolutePath().getParent());
            byte[] k = new byte[32];
            new SecureRandom().nextBytes(k);
            try {
                Files.createFile(key, PosixFilePermissions.asFileAttribute(PosixFilePermissions.fromString("rw-------")));
            } catch (UnsupportedOperationException e) {
                Files.createFile(key);
            }
            Files.writeString(key, hex(k) + "\n");
        }
        Files.createDirectories(box);
        Map<String, Object> cfg = new LinkedHashMap<>();
        Map<String, Object> placed = new LinkedHashMap<>();
        placed.put("loop", "open");
        // the key it is made with, by its id (#436); one that can't be read
        // here is pinned by the first act it proves
        byte[] secret = readKey(key, box).key;
        if (secret != null) placed.put("key_id", keyId(secret));
        if (pile != null) {
            cfg.put("pile", resolved(pile).toString());
            placed.put("pile_sha256", h256((String) cfg.get("pile")));
        }
        cfg.put("key", resolved(key).toString());
        byte[] pk = new byte[32];
        new SecureRandom().nextBytes(pk);
        cfg.put("place_key", hex(pk));
        if (!found.isEmpty()) {
            cfg.put("sources", found);
            placed.put("sources_sha256", h256(canon(found)));
        }
        if (wl != null) cfg.put("words", resolved(wl).toString());
        Files.writeString(box.resolve("kernel.json"), dumpsDefault(cfg, true) + "\n");
        Map<String, Object> row = append(box, ts, "boot", "kernel", placed);
        System.out.println("ready: record started, row " + row.get("n") + " "
            + ((String) row.get("hash")).substring(0, 16));
        return ALIVE;
    }

    /** kernel.py's relist: their words list, named after the box was made. The
     *  row first, then the settings; the list it replaced is the one the record
     *  last read through, and the same file edited since is a new list. */
    @SuppressWarnings("unchecked")
    static int relist(Path box, Path wl, String ts) throws IOException {
        Object[] got = readWords(wl, box);
        if (got[2] != null) {
            System.err.println("refused: " + got[2]);
            return REFUSED;
        }
        String sha = (String) got[1];
        Read r = read(box.resolve("record.jsonl"));
        if (!r.breaks.isEmpty()) {
            System.err.println("refused: the record doesn't verify; nothing was changed");
            return REFUSED;
        }
        Map<String, Object> cfg = config(box);
        Object was = cfg.get("words");
        List<String> named = new ArrayList<>();
        for (Map<String, Object> row : r.rows)
            if (row.get("words_sha256") instanceof String && !((String) row.get("words_sha256")).isEmpty())
                named.add((String) row.get("words_sha256"));
        String here = resolved(wl).toString();
        boolean same = here.equals(was);
        if (same && (named.isEmpty() || named.get(named.size() - 1).equals(sha))) {
            System.out.println("ready: this box already reads " + was);
            return ALIVE;
        }
        String before = !named.isEmpty() ? named.get(named.size() - 1)
            : was instanceof String ? (String) readWords(Path.of((String) was), box)[1] : "";
        Map<String, Object> fields = new LinkedHashMap<>();
        fields.put("words_sha256", sha);
        fields.put("was_sha256", before);
        Map<String, Object> row = append(box, ts, "words", "kernel", fields);
        if (!same) {
            cfg.put("words", here);
            Path next = box.resolve("kernel.json.new");
            Files.writeString(next, dumpsDefault(cfg, true) + "\n");
            Files.move(next, box.resolve("kernel.json"), java.nio.file.StandardCopyOption.REPLACE_EXISTING,
                java.nio.file.StandardCopyOption.ATOMIC_MOVE);
        }
        System.out.println("ready: this box reads " + wl + " "
            + (same ? "as it is now, edited since it was last read" : "from now on")
            + " (" + ((Map<String, Object>) got[0]).size() + " words), row " + row.get("n") + " "
            + ((String) row.get("hash")).substring(0, 16));
        return ALIVE;
    }

    @SuppressWarnings("unchecked")
    static Map<String, Map<String, Object>> sealed(Path box, List<Map<String, Object>> rows) throws IOException {
        return sealed(box, rows, "seal");
    }

    static Map<String, Map<String, Object>> declined(Path box, List<Map<String, Object>> rows) throws IOException {
        return sealed(box, rows, "decline");
    }

    // What waits on the person: each proposal that passed the door, neither
    // sealed nor declined, by subject, its first passing row, in the order
    // first proposed. Counted once a thing to decide (CONST-V-11).
    static Map<String, Map<String, Object>> waiting(Path box, List<Map<String, Object>> rows) throws IOException {
        Map<String, Map<String, Object>> good = sealed(box, rows), no = declined(box, rows);
        Map<String, Map<String, Object>> out = new LinkedHashMap<>();
        for (Map<String, Object> r : rows)
            if ("proposal".equals(r.get("kind")) && "pass".equals(r.get("verdict"))) {
                Object s = r.get("subject");
                if (!good.containsKey(s) && !no.containsKey(s) && !out.containsKey(s)) out.put((String) s, r);
            }
        return out;
    }

    // Why a suggestion that passed the door isn't offered again, or null: what
    // waits, was sealed or was declined is offered once (CONST-V-11).
    static String offered(Path box, List<Map<String, Object>> rows, String subj) throws IOException {
        Map<String, Map<String, Object>> held = sealed(box, rows);
        if (held.containsKey(subj)) return "you approved it at row " + held.get(subj).get("n");
        held = declined(box, rows);
        if (held.containsKey(subj)) return "you declined it at row " + held.get(subj).get("n");
        held = waiting(box, rows);
        if (held.containsKey(subj)) return "already waiting on your seal, row " + held.get(subj).get("n");
        return null;
    }

    @SuppressWarnings("unchecked")
    static Map<String, Map<String, Object>> sealed(Path box, List<Map<String, Object>> rows, String act) throws IOException {
        Map<String, Object> cfg = config(box);
        Key k = readKey(Path.of((String) cfg.get("key")), box);
        // only the key the record pins proves anything: a key kernel.json
        // names in its place proves nothing (#436)
        String pinned = pins(box, rows, cfg).keyId;
        if (k.key != null && pinned != null && !keyId(k.key).equals(pinned)) k = new Key(null, OTHER_KEY);
        Map<String, Map<String, Object>> out = new LinkedHashMap<>();
        for (Map<String, Object> r : rows) {
            if (act.equals(r.get("kind")) && k.key != null) {
                Object subj = r.containsKey("subject") ? r.get("subject") : "";
                String asked = null;
                if (act.equals("seal") && r.containsKey("bite_key")) {
                    if (!(r.get("bite_key") instanceof String)) continue;
                    asked = (String) r.get("bite_key");
                }
                String want = proof(k.key, subj instanceof String ? (String) subj : String.valueOf(subj), act, asked);
                Object got = r.containsKey("proof") ? r.get("proof") : NULL;
                if (MessageDigest.isEqual(want.getBytes(StandardCharsets.UTF_8),
                        pyStr(got).getBytes(StandardCharsets.UTF_8)))
                    out.put((String) r.get("subject"), r);
            }
        }
        return out;
    }

    private static String pyStr(Object o) {
        if (o == NULL) return "None";
        if (o instanceof Boolean) return ((Boolean) o) ? "True" : "False";
        return String.valueOf(o);
    }

    private static boolean refusedBreaks(Read r) {
        if (r.breaks.isEmpty()) return false;
        StringBuilder b = new StringBuilder("refused:");
        for (String x : r.breaks) b.append("\n  ").append(x);
        System.err.println(b);
        return true;
    }

    private static Path propFile(Path box, String subj) { return box.resolve("proposals").resolve(subj.substring(9) + ".json"); }

    /** The question a proposal was last made under, from the record: the bite its last passing proposal row names (before row `before`, if it is not negative). null when the record names none. */
    static String proposedUnder(List<Map<String, Object>> rows, String subj, int before) {
        Map<String, Object> last = null;
        for (Map<String, Object> r : rows) {
            if (before >= 0 && ((BigInteger) r.get("n")).intValue() >= before) break;
            if ("proposal".equals(r.get("kind")) && subj.equals(r.get("subject")) && "pass".equals(r.get("verdict"))) last = r;
        }
        Object i = last == null ? null : last.get("bite_row");
        if (!(i instanceof BigInteger) || ((BigInteger) i).signum() < 0
                || ((BigInteger) i).compareTo(BigInteger.valueOf(rows.size())) >= 0) return null;
        Map<String, Object> b = rows.get(((BigInteger) i).intValue());
        Object key = "bite".equals(b.get("kind")) ? b.get("bite_key") : null;
        return key instanceof String ? (String) key : null;
    }

    /** What a seal stands on: {the proposal, the question it was sealed for, null}, or {null, null, why not}. The key signed the subject, the hash of the proposal's bytes, so the file is served only while it still hashes to that; and the question is the record's, never a field of the file. */
    @SuppressWarnings("unchecked")
    static Object[] standing(Path box, List<Map<String, Object>> rows, String subj, Map<String, Object> seal) {
        Map<String, Object> prop;
        try {
            prop = (Map<String, Object>) Json.loads(Files.readString(propFile(box, subj)));
            for (String k : new String[] {"path", "data", "cites", "claim"})
                if (!prop.containsKey(k)) throw new IllegalArgumentException(k);
            if (!subjectOf(prop).equals(subj)) return new Object[] {null, null, "is not the bytes that were sealed"};
        } catch (IOException | RuntimeException e) {
            return new Object[] {null, null, "is missing or can't be read"};
        }
        String key = seal.containsKey("bite_key")
                ? (seal.get("bite_key") instanceof String ? (String) seal.get("bite_key") : null)
                : proposedUnder(rows, subj, ((BigInteger) seal.get("n")).intValue());
        if (key == null) return new Object[] {null, null, "was made under no question the record names"};
        return new Object[] {prop, key, null};
    }

    @SuppressWarnings("unchecked")
    static int bite(Path box, String text, String ts) throws IOException {
        Read r = read(box.resolve("record.jsonl"));
        if (refusedBreaks(r)) return REFUSED;
        String key = biteKey(text);
        if (key == null) {
            System.err.println("refused: a bite with no words");
            return REFUSED;
        }
        // the folders it reads are the ones its record pins (#436)
        String drifted = drift(box, r.rows, config(box), false);
        if (drifted != null) {
            System.err.println("refused: " + drifted);
            return REFUSED;
        }
        pinFirst(box, r.rows, config(box), ts, false);
        for (Map.Entry<String, Map<String, Object>> sealedRow : sealed(box, r.rows).entrySet()) { // a sealed answer for these words, first
            String subj = sealedRow.getKey();
            Object[] st = standing(box, r.rows, subj, sealedRow.getValue());
            if (st[2] == null && key.equals(st[1])) {
                Map<String, Object> prop = (Map<String, Object>) st[0];
                append(box, ts, "bite", "kernel", fields("bite_key", key, "answered_by", subj, "served", new ArrayList<>()));
                Map<String, Object> doc = new LinkedHashMap<>();
                doc.put("state", "sealed");
                doc.put("answer", prop.get("data"));
                doc.put("by", subj);
                System.out.println(dumpsSpacedUtf8(doc));
                return ALIVE;
            }
        }
        Map<String, Object> cfg = placed(box, config(box));
        Map<String, List<String>> alias = new LinkedHashMap<>();
        Map<String, Object> listed = new LinkedHashMap<>();
        if (cfg.containsKey("words")) {
            Object[] got = readWords(Path.of((String) cfg.get("words")), box);
            if (got[2] != null) {
                System.err.println("refused: " + got[2]);
                return REFUSED;
            }
            alias = (Map<String, List<String>>) got[0];
            listed.put("words_sha256", got[1]);
        }
        List<String> reads = new ArrayList<>();
        if (cfg.containsKey("pile")) reads.add((String) cfg.get("pile"));
        for (Object v : ((Map<String, Object>) cfg.getOrDefault("sources", new HashMap<String, Object>())).values()) reads.add((String) v);
        if (boxReads(box, reads)) {
            System.err.println("refused: the box lives inside a folder it reads; lay it again outside");
            return REFUSED;
        }
        List<Chunk> pile;
        List<String> left = new ArrayList<>();
        try {
            pile = pileOfBox(cfg, left);
        } catch (IllegalArgumentException e) {
            System.err.println("refused: " + e.getMessage());
            return REFUSED;
        }
        List<Chunk> served = rank(pile, text, alias);
        List<Object> refs = new ArrayList<>();
        List<Chunk> answers = new ArrayList<>();
        for (Chunk c : served) {
            boolean e = echo(text, c.text);
            refs.add(fields("id", c.id, "place", placeMark(cfg, c.path) + ":" + c.line, "echo", e));
            if (!e) answers.add(c);
        }
        Map<String, Object> biteRow = fields("bite_key", key, "served", refs);
        biteRow.putAll(listed);
        append(box, ts, "bite", "kernel", biteRow);
        String state = !answers.isEmpty() ? "populated" : !refs.isEmpty() ? "echo" : "empty";
        Map<String, Object> doc = new LinkedHashMap<>();
        doc.put("state", state);
        doc.put("bite_key", key);
        if (!left.isEmpty()) doc.put("left_out", new ArrayList<Object>(left)); // links out of what the box reads, named
        List<Object> shown = new ArrayList<>();
        for (int i = 0; i < served.size(); i++) {
            Map<String, Object> ref = (Map<String, Object>) refs.get(i);
            Chunk c = served.get(i);
            shown.add(fields("id", ref.get("id"), "where", c.path + ":" + c.line, "echo", ref.get("echo"),
                "text", c.text));
        }
        doc.put("served", shown);
        List<Map<String, Object>> hints = look(pile, text, answers.isEmpty() ? new ArrayList<>() : served, alias);
        if (!hints.isEmpty()) doc.put("look", hints);
        System.out.println(dumpsSpacedUtf8(doc));
        return answers.isEmpty() ? ESCALATE : ALIVE;
    }

    /** json.dumps(doc, ensure_ascii=False): what the person reads. */
    static String dumpsSpacedUtf8(Object o) {
        // the spaced form with non-ASCII kept: re-quote the ascii form's escapes is
        // lossy, so dump directly
        StringBuilder b = new StringBuilder();
        spacedUtf8(o, b);
        return b.toString();
    }

    @SuppressWarnings("unchecked")
    private static void spacedUtf8(Object o, StringBuilder b) {
        if (o instanceof List) {
            b.append('[');
            boolean first = true;
            for (Object v : (List<Object>) o) {
                if (!first) b.append(", ");
                first = false;
                spacedUtf8(v, b);
            }
            b.append(']');
        } else if (o instanceof Map) {
            b.append('{');
            boolean first = true;
            for (Map.Entry<String, Object> e : ((Map<String, Object>) o).entrySet()) {
                if (!first) b.append(", ");
                first = false;
                quote(e.getKey(), b, false);
                b.append(": ");
                spacedUtf8(e.getValue(), b);
            }
            b.append('}');
        } else {
            dump(o, b, false, false);
        }
    }

    @SuppressWarnings("unchecked")
    static int propose(Path box, List<String> lines, String ts) throws IOException {
        Read r = read(box.resolve("record.jsonl"));
        if (refusedBreaks(r)) return REFUSED;
        Map<String, Object> last = null;
        for (int i = r.rows.size() - 1; i >= 0; i--)
            if ("bite".equals(r.rows.get(i).get("kind"))) { last = r.rows.get(i); break; }
        if (last == null) {
            System.err.println("refused: propose answers a bite; bite first");
            return REFUSED;
        }
        Set<String> served = new HashSet<>();
        Object sv = last.get("served");
        if (sv instanceof List) for (Object s : (List<Object>) sv) served.add((String) ((Map<String, Object>) s).get("id"));
        for (int i = 0; i < lines.size(); i++) {
            Object prop;
            try {
                prop = Json.loads(lines.get(i));
            } catch (RuntimeException e) {
                prop = null;
            }
            String why = door(prop, served);
            if (why == null)
                why = offered(box, read(box.resolve("record.jsonl")).rows, subjectOf((Map<String, Object>) prop));
            if (why == null) {
                Map<String, Object> p = (Map<String, Object>) prop;
                String subj = subjectOf(p);
                Files.createDirectories(box.resolve("proposals"));
                Map<String, Object> kept = new LinkedHashMap<>(p);
                kept.put("bite_key", last.get("bite_key"));
                Files.writeString(propFile(box, subj), dumpsDefault(kept, false));
                append(box, ts, "proposal", "kernel", fields("subject", subj, "verdict", "pass", "bite_row", last.get("n")));
                System.out.println("pass  " + subj + "  waiting on your seal");
            } else {
                append(box, ts, "proposal", "kernel", fields("verdict", "refused", "line", BigInteger.valueOf(i), "why", why));
                System.out.println("refused  line " + i + ": " + why);
            }
        }
        // Passing the door is not acceptance: nothing propose reads is an answer
        // until the person seals it (CONST-0-1).
        return ESCALATE;
    }

    @SuppressWarnings("unchecked")
    static int seal(Path box, String subj, String ts) throws IOException {
        Read r = read(box.resolve("record.jsonl"));
        if (refusedBreaks(r)) return REFUSED;
        boolean known = false;
        for (Map<String, Object> row : r.rows)
            known |= "proposal".equals(row.get("kind")) && subj.equals(row.get("subject"));
        if (!known) {
            System.err.println("refused: " + subj + " is not a proposal in this box");
            return REFUSED;
        }
        Map<String, Map<String, Object>> no = declined(box, r.rows);
        if (no.containsKey(subj)) {
            System.err.println("refused: you declined " + subj + " at row " + no.get(subj).get("n"));
            return REFUSED;
        }
        String why = drift(box, r.rows, config(box), true);
        if (why != null) {
            System.err.println("refused: " + why);
            return REFUSED;
        }
        Key k = readKey(Path.of((String) config(box).get("key")), box);
        if (k.key == null) {
            System.err.println("refused: " + k.why);
            return REFUSED;
        }
        Map<String, Object> prop = (Map<String, Object>) Json.loads(Files.readString(propFile(box, subj)));
        if (!subjectOf(prop).equals(subj)) {
            System.err.println("refused: the proposal's bytes changed since it was proposed");
            return REFUSED;
        }
        String asked = proposedUnder(r.rows, subj, -1); // the question this is the answer to
        if (asked == null) {
            System.err.println("refused: the record names no question " + subj + " was made under");
            return REFUSED;
        }
        pinFirst(box, r.rows, config(box), ts, true);
        append(box, ts, "seal", "human", fields("subject", subj, "bite_key", asked, "proof", proof(k.key, subj, "seal", asked)));
        Path out = box.resolve("written").resolve((String) prop.get("path"));
        Files.createDirectories(out.getParent());
        Files.writeString(out, (String) prop.get("data"));
        System.out.println("sealed " + subj + "; written to " + box.relativize(out));
        return ALIVE;
    }

    static int decline(Path box, String subj, String ts) throws IOException {
        Read r = read(box.resolve("record.jsonl"));
        if (refusedBreaks(r)) return REFUSED;
        boolean known = false;
        for (Map<String, Object> row : r.rows)
            known |= "proposal".equals(row.get("kind")) && subj.equals(row.get("subject"));
        if (!known) {
            System.err.println("refused: " + subj + " is not a proposal in this box");
            return REFUSED;
        }
        Map<String, Map<String, Object>> yes = sealed(box, r.rows), no = declined(box, r.rows);
        if (yes.containsKey(subj)) {
            System.err.println("refused: you sealed " + subj + " at row " + yes.get(subj).get("n"));
            return REFUSED;
        }
        if (no.containsKey(subj)) {
            System.err.println("refused: you declined " + subj + " at row " + no.get(subj).get("n"));
            return REFUSED;
        }
        String why = drift(box, r.rows, config(box), true);
        Key k = why != null ? new Key(null, why) : readKey(Path.of((String) config(box).get("key")), box);
        if (k.key == null) {
            System.err.println("refused: " + k.why);
            return REFUSED;
        }
        pinFirst(box, r.rows, config(box), ts, true);
        append(box, ts, "decline", "human", fields("subject", subj, "proof", proof(k.key, subj, "decline")));
        System.out.println("declined " + subj + "; it won't be offered again");
        return ALIVE;
    }

    @SuppressWarnings("unchecked")
    static int verify(Path box) throws IOException {
        Read r = read(box.resolve("record.jsonl"));
        if (!r.breaks.isEmpty()) {
            System.out.println(String.join("\n", r.breaks));
            return REFUSED;
        }
        Map<String, Map<String, Object>> good = sealed(box, r.rows);
        List<String> forged = new ArrayList<>();
        for (Map<String, Object> row : r.rows)
            if ("seal".equals(row.get("kind")) && !good.containsKey(row.get("subject"))) forged.add(String.valueOf(row.get("n")));
        Map<String, Map<String, Object>> no = declined(box, r.rows);
        List<String> nos = new ArrayList<>();
        for (Map<String, Object> row : r.rows)
            if ("decline".equals(row.get("kind")) && !no.containsKey(row.get("subject"))) nos.add(String.valueOf(row.get("n")));
        List<String[]> drifted = new ArrayList<>();
        for (Map.Entry<String, Map<String, Object>> sealedRow : good.entrySet()) {
            String subj = sealedRow.getKey();
            Object[] st = standing(box, r.rows, subj, sealedRow.getValue());
            Object why = st[2];
            if (why == null && !Objects.equals(((Map<String, Object>) st[0]).get("bite_key"), proposedUnder(r.rows, subj, -1)))
                why = "names another question than the record";
            if (why != null) drifted.add(new String[] {subj, (String) why});
        }
        String unpinned = drift(box, r.rows, config(box), true);
        if (unpinned != null) System.out.println("the chain holds; but " + unpinned);
        for (String[] d : drifted) System.out.println("the chain holds; " + d[0] + " is sealed, but its proposal file " + d[1]);
        if (!forged.isEmpty())
            System.out.println("the chain holds; seal rows [" + String.join(", ", forged) + "] don't prove under your key");
        if (!nos.isEmpty())
            System.out.println("the chain holds; decline rows [" + String.join(", ", nos) + "] don't prove under your key");
        if (!forged.isEmpty() || !nos.isEmpty() || !drifted.isEmpty() || unpinned != null) return ESCALATE;
        System.out.println("the chain holds: " + r.rows.size() + " rows, " + good.size() + " sealed");
        return ALIVE;
    }

    static int out(Path box, String ts) throws IOException {
        Read r = read(box.resolve("record.jsonl"));
        if (refusedBreaks(r)) return REFUSED;
        Map<String, Map<String, Object>> good = sealed(box, r.rows);
        // what they declined is not offered again (CONST-V-10), and what waits
        // is counted once (CONST-V-11)
        List<String> waiting = new ArrayList<>(waiting(box, r.rows).keySet());
        Object tip = r.rows.isEmpty() ? GENESIS : r.rows.get(r.rows.size() - 1).get("hash");
        append(box, ts, "out", "kernel", fields("waiting", BigInteger.valueOf(waiting.size()), "tip", tip));
        for (String s : waiting) System.out.println("waiting on your seal: " + s);
        System.out.println((r.rows.size() + 1) + " rows; " + good.size() + " sealed; " + waiting.size() + " waiting");
        return waiting.isEmpty() ? ALIVE : ESCALATE;
    }

    // ── the vectors: every case, answered, for compare.py ───────────────────
    @SuppressWarnings("unchecked")
    static int vectors(Path cases, Path results) throws IOException {
        Map<String, Object> doc = (Map<String, Object>) Json.loads(Files.readString(cases));
        Map<String, Object> c = (Map<String, Object>) doc.get("cases");
        Map<String, Object> out = new LinkedHashMap<>();

        List<Object> canonOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("canon")) {
            String s = canon(((Map<String, Object>) o).get("in"));
            canonOut.add(fields("canon", s, "sha256", h256(s)));
        }
        out.put("canon", canonOut);

        List<Object> wordsOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("words")) {
            String t = (String) ((Map<String, Object>) o).get("text");
            wordsOut.add(fields("words", new ArrayList<Object>(words(t)), "bite_key", biteKey(t)));
        }
        out.put("words", wordsOut);

        Map<String, Object> hm = (Map<String, Object>) c.get("hmac");
        List<Object> rfc = new ArrayList<>(), seals = new ArrayList<>();
        for (Object o : (List<Object>) hm.get("rfc4231")) {
            Map<String, Object> m = (Map<String, Object>) o;
            rfc.add(fields("mac", hmac(unhex((String) m.get("key")), unhex((String) m.get("msg")))));
        }
        for (Object o : (List<Object>) hm.get("seal")) {
            Map<String, Object> m = (Map<String, Object>) o;
            seals.add(fields("proof", proof(unhex((String) m.get("key")), (String) m.get("subject"), "seal",
                    m.containsKey("asked") ? (String) m.get("asked") : null)));
        }
        out.put("hmac", fields("rfc4231", rfc, "seal", seals));

        List<Object> htmlOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("html")) htmlOut.add(fields("out", htmlText((String) ((Map<String, Object>) o).get("in"))));
        out.put("html", htmlOut);

        List<Object> holdsOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("holds")) {
            Map<String, Object> m = (Map<String, Object>) o;
            Set<String> toks = new HashSet<>();
            for (Object t : (List<Object>) m.get("toks")) toks.add((String) t);
            holdsOut.add(fields("out", holds((String) m.get("w"), toks)));
        }
        out.put("holds", holdsOut);

        List<Object> echoOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("echo")) {
            Map<String, Object> m = (Map<String, Object>) o;
            echoOut.add(fields("out", echo((String) m.get("bite"), (String) m.get("text"))));
        }
        out.put("echo", echoOut);

        List<List<Chunk>> piles = new ArrayList<>();
        List<Object> chunksOut = new ArrayList<>();
        Path tmp = Files.createTempDirectory("kernel-vectors");
        try {
            int n = 0;
            for (Object o : (List<Object>) c.get("chunks")) {
                Path root = tmp.resolve("pile" + n++);
                Files.createDirectories(root);
                for (Object f : (List<Object>) ((Map<String, Object>) o).get("pile")) {
                    Map<String, Object> fm = (Map<String, Object>) f;
                    Path p = root;
                    for (Object part : (List<Object>) fm.get("parts")) p = p.resolve((String) part);
                    Files.createDirectories(p.getParent());
                    if (fm.containsKey("b64")) {
                        Files.write(p, Base64.getDecoder().decode((String) fm.get("b64")));
                    } else {
                        String body = ((String) fm.get("repeat")).repeat(((BigInteger) fm.get("n")).intValue()) + fm.get("then");
                        Files.write(p, body.getBytes(StandardCharsets.UTF_8));
                    }
                }
                List<Chunk> ch = chunks(root);
                piles.add(ch);
                List<Object> js = new ArrayList<>();
                for (Chunk x : ch) js.add(x.json());
                chunksOut.add(fields("chunks", js));
            }
        } finally {
            deleteTree(tmp);
        }
        out.put("chunks", chunksOut);

        List<Object> rankOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("rank")) {
            Map<String, Object> m = (Map<String, Object>) o;
            List<Object> ids = new ArrayList<>();
            for (Chunk x : rank(piles.get(((BigInteger) m.get("pile")).intValue()), (String) m.get("bite"), aliasOf(m))) ids.add(x.id);
            rankOut.add(fields("ids", ids));
        }
        out.put("rank", rankOut);

        List<Object> newestOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("newest"))
            newestOut.add(fields("newest", newest((String) ((Map<String, Object>) o).get("text"))));
        out.put("newest", newestOut);

        List<Object> wordlistOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("wordlist")) {
            Object[] got = parseWords((String) ((Map<String, Object>) o).get("text"));
            wordlistOut.add(fields("alias", got[0], "why", got[1] == null ? NULL : got[1]));
        }
        out.put("wordlist", wordlistOut);

        List<Object> stemOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("stem"))
            stemOut.add(fields("stem", stem((String) ((Map<String, Object>) o).get("w"))));
        out.put("stem", stemOut);

        List<Object> lookOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("look")) {
            Map<String, Object> m = (Map<String, Object>) o;
            List<Chunk> pile = piles.get(((BigInteger) m.get("pile")).intValue());
            List<Chunk> served = new ArrayList<>();
            for (Object at : (List<Object>) m.get("served")) served.add(pile.get(((BigInteger) at).intValue()));
            lookOut.add(fields("look", new ArrayList<Object>(look(pile, (String) m.get("bite"), served, aliasOf(m)))));
        }
        out.put("look", lookOut);

        List<Object> doorOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("door")) {
            Map<String, Object> m = (Map<String, Object>) o;
            Object prop;
            try {
                prop = Json.loads((String) m.get("line"));
            } catch (RuntimeException e) {
                prop = null;
            }
            Set<String> served = new HashSet<>();
            for (Object s : (List<Object>) m.get("served")) served.add((String) s);
            doorOut.add(fields("why", door(prop, served)));
        }
        out.put("door", doorOut);

        List<Object> subjOut = new ArrayList<>();
        for (Object o : (List<Object>) c.get("subject"))
            subjOut.add(fields("subject", subjectOf((Map<String, Object>) ((Map<String, Object>) o).get("prop"))));
        out.put("subject", subjOut);

        Files.writeString(results, canon(out) + "\n");
        return ALIVE;
    }

    static void deleteTree(Path p) throws IOException {
        if (Files.isDirectory(p, LinkOption.NOFOLLOW_LINKS)) {
            try (DirectoryStream<Path> ds = Files.newDirectoryStream(p)) {
                for (Path x : ds) deleteTree(x);
            }
        }
        Files.deleteIfExists(p);
    }

    // ── the command line ────────────────────────────────────────────────────
    static String now() {
        return ZonedDateTime.now(ZoneOffset.UTC).format(DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'"));
    }

    static final String USAGE = "kernel.py: answers questions from your own files. Python 3.9+, stdlib only.\n" +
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

    static Path tablesPath() {
        String p = System.getProperty("kernel.tables");
        if (p == null) p = System.getenv("KERNEL_TABLES");
        return Path.of(p == null ? "kernel_tables.json" : p);
    }

    static String selfVersion() {
        try (InputStream in = Kernel.class.getResourceAsStream("Kernel.class")) {
            if (in == null) return GENESIS;
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            in.transferTo(b);
            return sha256(b.toByteArray());
        } catch (IOException e) {
            return GENESIS;
        }
    }

    static int main2(String[] argv) throws IOException {
        loadTables(tablesPath());
        VERSION = selfVersion();
        if (argv.length >= 1 && argv[0].equals("vectors")) {
            if (argv.length != 3) {
                System.err.println("vectors CASES.json RESULTS.json");
                return REFUSED;
            }
            return vectors(Path.of(argv[1]), Path.of(argv[2]));
        }
        String verb = argv.length > 0 ? argv[0] : "";
        Map<String, String> opts = new HashMap<>();
        List<String> args = new ArrayList<>();
        List<String> froms = new ArrayList<>();
        for (int i = 1; i < argv.length; i++) {
            String a = argv[i];
            if (List.of("--box", "--pile", "--key", "--file", "--now", "--words").contains(a)) {
                opts.put(a, i + 1 < argv.length ? argv[++i] : "");
            } else if (a.equals("--from")) {
                froms.add(i + 1 < argv.length ? argv[++i] : "");
            } else {
                args.add(a);
            }
        }
        if (opts.getOrDefault("--box", "").isEmpty()) {
            System.err.println(USAGE);
            return REFUSED;
        }
        Path box = Path.of(opts.get("--box"));
        String ts = opts.getOrDefault("--now", "");
        if (ts.isEmpty()) ts = now();
        if (verb.equals("init") && (!opts.getOrDefault("--pile", "").isEmpty() || !froms.isEmpty())
            && !froms.contains("") && (!opts.containsKey("--pile") || !opts.get("--pile").isEmpty())
            && !opts.getOrDefault("--key", "").isEmpty() && args.isEmpty())
            return init(box, opts.getOrDefault("--pile", "").isEmpty() ? null : Path.of(opts.get("--pile")),
                Path.of(opts.get("--key")), ts,
                opts.getOrDefault("--words", "").isEmpty() ? null : Path.of(opts.get("--words")), froms);
        if (!Files.exists(box.resolve("kernel.json"))) {
            System.err.println("refused: not a kernel box; init first");
            return REFUSED;
        }
        if (verb.equals("move") && args.isEmpty() && !froms.contains("")
            && (!opts.containsKey("--pile") || !opts.get("--pile").isEmpty()))
            return move(box, opts.getOrDefault("--pile", "").isEmpty() ? null : Path.of(opts.get("--pile")), froms, ts);
        if (!froms.isEmpty()) { // a source is named when the box is made, or moved, only
            System.err.println(USAGE);
            return REFUSED;
        }
        if (verb.equals("words") && !opts.getOrDefault("--words", "").isEmpty() && args.isEmpty())
            return relist(box, Path.of(opts.get("--words")), ts);
        if (verb.equals("bite") && args.size() == 1) return bite(box, args.get(0), ts);
        if (verb.equals("propose") && !opts.getOrDefault("--file", "").isEmpty() && args.isEmpty())
            return propose(box, splitlines(Files.readString(Path.of(opts.get("--file")))), ts);
        if (verb.equals("seal") && args.size() == 1 && args.get(0).startsWith("proposal:")) return seal(box, args.get(0), ts);
        if (verb.equals("decline") && args.size() == 1 && args.get(0).startsWith("proposal:")) return decline(box, args.get(0), ts);
        if (verb.equals("verify") && args.isEmpty()) return verify(box);
        if (verb.equals("out") && args.isEmpty()) return out(box, ts);
        System.err.println(USAGE);
        return REFUSED;
    }

    public static void main(String[] argv) {
        int code;
        try {
            code = main2(argv);
        } catch (IOException e) {
            System.err.println("refused: " + e.getMessage());
            code = REFUSED;
        }
        System.out.flush();
        System.exit(code);
    }
}
