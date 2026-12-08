/*
 * kernel.ts: kernel.py in TypeScript. Node 14 or later, its standard library
 * only (checked on Node 14.15.0 and 15.0.0, built by TypeScript 4.0.5, all
 * from 2020, and on Node 22 built by TypeScript 5.9; for a TypeScript before
 * 4.5, build with --target ES2020).
 *
 *   npm install && npx tsc            (builds dist/kernel.js)
 *   node dist/kernel.js init    --box DIR --pile FOLDER --key FILE
 *   node dist/kernel.js bite    --box DIR "your words"
 *   node dist/kernel.js propose --box DIR --file ROWS.jsonl
 *   node dist/kernel.js seal    --box DIR proposal:<sha256>
 *   node dist/kernel.js verify  --box DIR
 *   node dist/kernel.js out     --box DIR
 *   node dist/kernel.js move    --box DIR [--pile FOLDER] [--from NAME=FOLDER|NAME=@LIST ...]
 *   node dist/kernel.js vectors CASES.json RESULTS.json
 *
 * A port held to ../cases.json by ../compare.py, byte for byte and both ways
 * (its boxes verify under kernel.py, and kernel.py's under it).
 *
 * The kernel's four patterns are not regular expressions here (a page's hidden
 * script/style/comment spans, its tags, its character references, and a
 * definition's name) are small scanners here, written from Python's rules,
 * so this file can be followed line by line into a language whose regex
 * engine has no lookbehind or backreference (Go, Rust) or no astral code
 * points in a class (.NET). What Python decides that JavaScript decides
 * differently comes from vectors/kernel_tables.json, read out of Python by
 * gen.py: word characters, lowercasing and the final sigma, strip,
 * splitlines, isdigit, the HTML5 entities, and how re.I folds the letters
 * of "script" and "style". The tables are found at $KERNEL_TABLES, else
 * ../../vectors/kernel_tables.json from dist/..
 *
 * Strings are handled as code points throughout: JavaScript's are UTF-16,
 * Python's are code points, and every length, slice and comparison here is
 * Python's.
 *
 * Exit codes, the kernel's: 0 a human said it, 42 not enough information to
 * say a human said this was true, 2 refused.
 */

import * as crypto from "crypto";
import * as fs from "fs";
import * as os from "os";
import * as path from "path";
import { TextDecoder } from "util"; // global since Node 11, but typed in util until much later

const ALIVE = 0;
const ESCALATE = 42;
const REFUSED = 2;

// ── JSON: Python's json.loads in, the kernel's canon out ───────────────────
/** JSON values as Python has them: objects keep their order (a Map), integers
 *  are exact (bigint), other numbers are floats (number), null is null. */
type J = null | boolean | bigint | number | string | J[] | JMap;
type JMap = Map<string, J>;

class JsonError extends Error {}

function loads(text: string): J {
  let i = 0;
  const s = text;
  const ws = () => {
    while (i < s.length && " \t\n\r".includes(s[i])) i++;
  };
  const value = (): J => {
    if (i >= s.length) throw new JsonError("expecting value");
    const c = s[i];
    if (c === "{") return object();
    if (c === "[") return array();
    if (c === '"') return str();
    for (const [lit, v] of [
      ["null", null],
      ["true", true],
      ["false", false],
      ["NaN", NaN],
      ["Infinity", Infinity],
      ["-Infinity", -Infinity],
    ] as [string, J][]) {
      if (s.startsWith(lit, i)) {
        i += lit.length;
        return v;
      }
    }
    return number();
  };
  const number = (): J => {
    const m = /^(-?(?:0|[1-9][0-9]*))(\.[0-9]+)?([eE][-+]?[0-9]+)?/.exec(s.slice(i));
    if (!m) throw new JsonError("expecting value");
    i += m[0].length;
    if (m[2] === undefined && m[3] === undefined) return BigInt(m[1]);
    return Number(m[0]);
  };
  const object = (): JMap => {
    i++;
    const out: JMap = new Map(); // a repeated key keeps its place, takes the last value
    ws();
    if (s[i] === "}") {
      i++;
      return out;
    }
    for (;;) {
      ws();
      if (s[i] !== '"') throw new JsonError("expecting key");
      const k = str();
      ws();
      if (s[i] !== ":") throw new JsonError("expecting :");
      i++;
      ws();
      out.set(k, value());
      ws();
      if (s[i] === ",") {
        i++;
        continue;
      }
      if (s[i] === "}") {
        i++;
        return out;
      }
      throw new JsonError("expecting , or }");
    }
  };
  const array = (): J[] => {
    i++;
    const out: J[] = [];
    ws();
    if (s[i] === "]") {
      i++;
      return out;
    }
    for (;;) {
      ws();
      out.push(value());
      ws();
      if (s[i] === ",") {
        i++;
        continue;
      }
      if (s[i] === "]") {
        i++;
        return out;
      }
      throw new JsonError("expecting , or ]");
    }
  };
  const str = (): string => {
    i++;
    let b = "";
    for (;;) {
      if (i >= s.length) throw new JsonError("unterminated string");
      const c = s[i++];
      if (c === '"') return b;
      if (c.charCodeAt(0) < 0x20) throw new JsonError("invalid control character");
      if (c !== "\\") {
        b += c;
        continue;
      }
      const e = s[i++];
      const simple: Record<string, string> = { '"': '"', "\\": "\\", "/": "/", b: "\b", f: "\f", n: "\n", r: "\r", t: "\t" };
      if (e in simple) b += simple[e];
      else if (e === "u") {
        const h = s.slice(i, i + 4);
        if (!/^[0-9a-fA-F]{4}$/.test(h)) throw new JsonError("bad \\u escape");
        b += String.fromCharCode(parseInt(h, 16));
        i += 4;
      } else throw new JsonError("invalid escape");
    }
  };
  ws();
  const v = value();
  ws();
  if (i !== s.length) throw new JsonError("extra data");
  return v;
}

/** Code point order, as Python compares str: not UTF-16 unit order. */
function byCodePoint(a: string, b: string): number {
  const x = Array.from(a);
  const y = Array.from(b);
  for (let i = 0; i < Math.min(x.length, y.length); i++) {
    const p = x[i].codePointAt(0)!;
    const q = y[i].codePointAt(0)!;
    if (p !== q) return p < q ? -1 : 1;
  }
  return x.length - y.length;
}

function quote(s: string, ascii: boolean): string {
  let b = '"';
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    const ch = s[i];
    if (ch === '"') b += '\\"';
    else if (ch === "\\") b += "\\\\";
    else if (ch === "\n") b += "\\n";
    else if (ch === "\r") b += "\\r";
    else if (ch === "\t") b += "\\t";
    else if (ch === "\b") b += "\\b";
    else if (ch === "\f") b += "\\f";
    else if (c < 0x20 || (ascii && c > 0x7e)) b += "\\u" + c.toString(16).padStart(4, "0");
    else b += ch;
  }
  return b + '"';
}

/** json.dumps: `sort` keys by code point, `sep` [item, key] separators,
 *  `ascii` for ensure_ascii. No floats: kernel rows never hold one. */
function dumps(o: J, sort: boolean, sep: [string, string], ascii: boolean): string {
  if (o === null) return "null";
  if (typeof o === "boolean") return o ? "true" : "false";
  if (typeof o === "bigint") return o.toString();
  if (typeof o === "number") throw new Error("canon refuses a float");
  if (typeof o === "string") return quote(o, ascii);
  if (Array.isArray(o)) return "[" + o.map((v) => dumps(v, sort, sep, ascii)).join(sep[0]) + "]";
  const keys = Array.from(o.keys());
  if (sort) keys.sort(byCodePoint);
  return "{" + keys.map((k) => quote(k, ascii) + sep[1] + dumps(o.get(k)!, sort, sep, ascii)).join(sep[0]) + "}";
}

/** Family A, `sorted_compact_utf8`. */
const canon = (o: J) => dumps(o, true, [",", ":"], false);
/** json.dumps(o) with Python's defaults: kernel.json, the proposal files. */
const dumpsDefault = (o: J, sort: boolean) => dumps(o, sort, [", ", ": "], true);
/** json.dumps(o, ensure_ascii=False): what the person reads. */
const dumpsShown = (o: J) => dumps(o, false, [", ", ": "], false);

const obj = (...kv: [string, J][]): JMap => new Map(kv);

// ── hashing and the seal ───────────────────────────────────────────────────
const sha256 = (data: Buffer | string) => crypto.createHash("sha256").update(data).digest("hex");
const h256 = (text: string) => sha256(Buffer.from(text, "utf8"));
const hmac = (key: Buffer, msg: Buffer) => crypto.createHmac("sha256", key).update(msg).digest("hex");
/** A served file's path as a bite row keeps it: HMAC-SHA-256 under the box's
 *  place secret, never its name (#424). As kernel.py's place_mark. */
const placeMark = (cfg: JMap, p: string) => hmac(Buffer.from(cfg.get("place_key") as string, "hex"), Buffer.from(p, "utf8"));
/** onescript/sign.py hmac_parts(key, "seal", subject). */
/** A seal that names the question it answers (`asked`) is proved over that question's key too. */
const proof = (key: Buffer, subject: string, act = "seal", asked: string | null = null) =>
  hmac(key, Buffer.from(asked === null ? act + "\x1f" + subject : act + "\x1f" + subject + "\x1f" + asked, "utf8"));

// ── the tables: Python's decisions, read out of Python ─────────────────────
class Ranges {
  lo: number[];
  hi: number[];
  constructor(rs: J) {
    const list = rs as J[];
    this.lo = list.map((r) => Number((r as J[])[0] as bigint));
    this.hi = list.map((r) => Number((r as J[])[1] as bigint));
  }
  has(c: number): boolean {
    let a = 0;
    let z = this.lo.length - 1;
    while (a <= z) {
      const m = (a + z) >>> 1;
      if (c < this.lo[m]) z = m - 1;
      else if (c > this.hi[m]) a = m + 1;
      else return true;
    }
    return false;
  }
}

interface Tables {
  word: Ranges;
  space: Ranges;
  digit: Ranges;
  cased: Ranges;
  ignorable: Ranges;
  lower: Map<number, string>;
  lineBreaks: Set<number>;
  html5: Map<string, string>;
  invalidCharrefs: Map<number, string>;
  invalidCodepoints: Set<number>;
  ccc: Map<number, number>;
  decomp: Map<number, number[]>;
  compose: Map<number, number>; // a * 0x200000 + b -> composed
  tagFold: Map<string, Set<number>>;
  tagBackref: Map<string, Set<string>>; // "a,b" pairs
  GENESIS: string;
  TOP: number;
  SNIFF: number;
  MAX_FILE: number;
  MAX_CHUNK: number;
  ECHO_RUN: number;
  HOLD: [bigint, bigint];
  FUNCTION: Set<string>;
  MAKE: Set<string>;
  NEXT: Map<string, string>;
  ROW_KEYS: string[];
}

let T: Tables;
let VERSION = "";

function loadTables(file: string): void {
  const t = loads(fs.readFileSync(file, "utf8")) as JMap;
  const kc = t.get("kernel") as JMap;
  const sigma = t.get("sigma") as JMap;
  const num = (v: J) => Number(v as bigint);
  const strs = (v: J) => (v as J[]).map((x) => x as string);
  const tagFold = new Map<string, Set<number>>();
  for (const [k, v] of t.get("tag_fold") as JMap) tagFold.set(k, new Set((v as J[]).map(num)));
  const tagBackref = new Map<string, Set<string>>();
  for (const [k, v] of t.get("tag_backref") as JMap)
    tagBackref.set(k, new Set((v as J[]).map((p) => (p as J[]).map(num).join(","))));
  const hold = kc.get("HOLD") as J[];
  const nfc = t.get("nfc") as JMap;
  T = {
    word: new Ranges(t.get("word")!),
    space: new Ranges(t.get("space")!),
    digit: new Ranges(t.get("digit")!),
    cased: new Ranges(sigma.get("cased")!),
    ignorable: new Ranges(sigma.get("case_ignorable")!),
    lower: new Map(Array.from(t.get("lower") as JMap).map(([k, v]) => [Number(k), v as string])),
    lineBreaks: new Set((t.get("line_breaks") as J[]).map(num)),
    html5: new Map(Array.from(t.get("html5") as JMap).map(([k, v]) => [k, v as string])),
    invalidCharrefs: new Map(Array.from(t.get("invalid_charrefs") as JMap).map(([k, v]) => [Number(k), v as string])),
    invalidCodepoints: new Set((t.get("invalid_codepoints") as J[]).map(num)),
    ccc: new Map(Array.from(nfc.get("ccc") as JMap).map(([k, v]) => [Number(k), num(v)])),
    decomp: new Map(Array.from(nfc.get("decomp") as JMap).map(([k, v]) => [Number(k), (v as J[]).map(num)])),
    compose: new Map((nfc.get("compose") as J[]).map((p) => (p as J[]).map(num)).map(([a, b, c]) => [a * 0x200000 + b, c])),
    tagFold,
    tagBackref,
    GENESIS: kc.get("GENESIS") as string,
    TOP: num(kc.get("TOP")!),
    SNIFF: num(kc.get("SNIFF")!),
    MAX_FILE: num(kc.get("MAX_FILE")!),
    MAX_CHUNK: num(kc.get("MAX_CHUNK")!),
    ECHO_RUN: num(kc.get("ECHO_RUN")!),
    HOLD: [hold[0] as bigint, hold[1] as bigint],
    FUNCTION: new Set(strs(kc.get("FUNCTION")!)),
    MAKE: new Set(strs(kc.get("MAKE")!)),
    NEXT: new Map(Array.from(kc.get("NEXT") as JMap).map(([k, v]) => [k, v as string])),
    ROW_KEYS: strs(kc.get("ROW_KEYS")!),
  };
}

// ── str, as Python has it ──────────────────────────────────────────────────
const cps = (s: string): number[] => Array.from(s, (ch) => ch.codePointAt(0)!);
const fromCps = (a: number[], from = 0, to = a.length): string => {
  let out = "";
  for (let i = from; i < to; i++) out += String.fromCodePoint(a[i]);
  return out;
};
const len = (s: string) => Array.from(s).length;
/** Python's \w: a word character or "_". */
const isW = (c: number) => c === 0x5f || T.word.has(c);

/** str.lower: the table, and U+03A3 by CPython's final-sigma context. */
function lower(s: string): string {
  const a = cps(s);
  let b = "";
  for (let i = 0; i < a.length; i++) {
    const c = a[i];
    if (c === 0x03a3) b += finalSigma(a, i) ? "ς" : "σ";
    else b += T.lower.get(c) ?? String.fromCodePoint(c);
  }
  return b;
}

const ccc = (c: number) => T.ccc.get(c) ?? 0;

/** unicodedata.normalize("NFC"): decompose, put marks in canonical order,
 * compose, by gen.py's tables, so this engine's Unicode version never decides. */
function nfc(a: number[]): number[] {
  const d: number[] = [];
  for (const c of a) {
    if (c >= 0xac00 && c <= 0xd7a3) {
      const s = c - 0xac00;
      d.push(0x1100 + Math.floor(s / 588), 0x1161 + Math.floor((s % 588) / 28));
      if (s % 28) d.push(0x11a7 + (s % 28));
    } else d.push(...(T.decomp.get(c) ?? [c]));
  }
  for (let i = 1; i < d.length; i++)
    for (let j = i; j > 0 && ccc(d[j]) && ccc(d[j - 1]) > ccc(d[j]); j--) [d[j - 1], d[j]] = [d[j], d[j - 1]];
  const out: number[] = [];
  let st = -1;
  for (const c of d) {
    const cc = ccc(c);
    if (st >= 0) {
      const last = ccc(out[out.length - 1]);
      if (out.length - 1 === st || (last && last < cc)) {
        const s = out[st];
        if (s >= 0x1100 && s < 0x1113 && c >= 0x1161 && c < 0x1176) {
          out[st] = 0xac00 + ((s - 0x1100) * 21 + c - 0x1161) * 28;
          continue;
        }
        if (s >= 0xac00 && s <= 0xd7a3 && (s - 0xac00) % 28 === 0 && c >= 0x11a8 && c <= 0x11c2) {
          out[st] = s + c - 0x11a7;
          continue;
        }
        const p = T.compose.get(s * 0x200000 + c);
        if (p !== undefined) {
          out[st] = p;
          continue;
        }
      }
    }
    if (cc === 0) st = out.length;
    out.push(c);
  }
  return out;
}

function finalSigma(a: number[], i: number): boolean {
  let j = i - 1;
  while (j >= 0 && T.ignorable.has(a[j])) j--;
  if (j < 0 || !T.cased.has(a[j])) return false;
  j = i + 1;
  while (j < a.length && T.ignorable.has(a[j])) j++;
  return j === a.length || !T.cased.has(a[j]);
}

/** str.strip() == "" */
const blank = (s: string) => cps(s).every((c) => T.space.has(c));

/** str.strip() */
function strip(s: string): string {
  const a = cps(s);
  let i = 0;
  let j = a.length;
  while (i < j && T.space.has(a[i])) i++;
  while (j > i && T.space.has(a[j - 1])) j--;
  return fromCps(a, i, j);
}

/** str.splitlines(): "\r\n" is one break; no terminators kept. */
function splitlines(s: string): string[] {
  const a = cps(s);
  const out: string[] = [];
  let start = 0;
  let i = 0;
  while (i < a.length) {
    const c = a[i];
    if (T.lineBreaks.has(c)) {
      out.push(fromCps(a, start, i));
      i += c === 13 && a[i + 1] === 10 ? 2 : 1;
      start = i;
    } else i++;
  }
  if (start < a.length) out.push(fromCps(a, start));
  return out;
}

const take = (s: string, n: number) => {
  const a = Array.from(s);
  return a.length <= n ? s : a.slice(0, n).join("");
};

// ── words and the bite key: onescript/words.py ─────────────────────────────
function words(text: string): string[] {
  const out: string[] = [];
  let cur = "";
  for (const c of nfc(cps(lower(text)))) {
    if (T.word.has(c)) cur += String.fromCodePoint(c);
    else if (cur) {
      out.push(cur);
      cur = "";
    }
  }
  if (cur) out.push(cur);
  return out;
}

function biteKey(text: string): string | null {
  const ws = words(text);
  return ws.length ? h256(ws.join(" ")) : null;
}

function subjectOf(prop: JMap): string {
  const four = obj(...(["path", "data", "cites", "claim"].map((k) => [k, prop.get(k) ?? null]) as [string, J][]));
  return "proposal:" + h256(canon(four));
}

// ── the scanners: the kernel's regular expressions, by hand ────────────────
const NL = 10;
const lt = 0x3c;
const gtC = 0x3e;

/** " " and one newline for each the match held: line numbers still point home. */
function kept(a: number[], from: number, to: number): string {
  let n = 0;
  for (let i = from; i < to; i++) if (a[i] === NL) n++;
  return " " + "\n".repeat(n);
}

/** `<(script|style)\b.*?</\1\s*>|<!--.*?-->` under re.S | re.I, matched at
 *  `i` (a "<"): the end of the match, or -1. The name's letters fold as re.I
 *  folds them (tag_fold); the closing name must equal the opening one as re.I's
 *  backreference compares (tag_backref); `\b` is "not a \w next"; `.*?` is the
 *  first closing tag that fits. */
function hiddenAt(a: number[], i: number): number {
  for (const name of ["script", "style"]) {
    const n = name.length;
    let ok = i + 1 + n <= a.length;
    for (let k = 0; ok && k < n; k++) ok = T.tagFold.get(name[k])!.has(a[i + 1 + k]);
    if (!ok) continue;
    const e = i + 1 + n;
    if (e < a.length && isW(a[e])) continue; // \b
    for (let k = e; k + 1 < a.length; k++) {
      if (a[k] !== lt || a[k + 1] !== 0x2f) continue;
      let same = k + 2 + n <= a.length;
      for (let x = 0; same && x < n; x++) same = T.tagBackref.get(name[x])!.has(a[i + 1 + x] + "," + a[k + 2 + x]);
      if (!same) continue;
      let p = k + 2 + n;
      while (p < a.length && T.space.has(a[p])) p++;
      if (p < a.length && a[p] === gtC) return p + 1;
    }
  }
  if (a[i + 1] === 0x21 && a[i + 2] === 0x2d && a[i + 3] === 0x2d) {
    for (let k = i + 4; k + 2 < a.length; k++) if (a[k] === 0x2d && a[k + 1] === 0x2d && a[k + 2] === gtC) return k + 3;
  }
  return -1;
}

function hidden(text: string): string {
  const a = cps(text);
  let out = "";
  let i = 0;
  while (i < a.length) {
    const m = a[i] === lt ? hiddenAt(a, i) : -1;
    if (m >= 0) {
      out += kept(a, i, m);
      i = m;
    } else out += String.fromCodePoint(a[i++]);
  }
  return out;
}

/** `<[^>]*>` */
function tags(text: string): string {
  const a = cps(text);
  let out = "";
  let i = 0;
  while (i < a.length) {
    if (a[i] === lt) {
      const q = a.indexOf(gtC, i + 1);
      if (q >= 0) {
        out += kept(a, i, q + 1);
        i = q + 1;
        continue;
      }
    }
    out += String.fromCodePoint(a[i++]);
  }
  return out;
}

const isDec = (c: number) => c >= 0x30 && c <= 0x39;
const isHex = (c: number) => isDec(c) || (c >= 0x41 && c <= 0x46) || (c >= 0x61 && c <= 0x66);
const NAME_STOP = new Set([9, 10, 12, 0x20, 0x3c, 0x26, 0x23, 0x3b]); // \t \n \f space < & # ;

/** html.unescape: `&(#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)`,
 *  each reference replaced as CPython's _replace_charref does. */
function unescape(s: string): string {
  if (!s.includes("&")) return s;
  const a = cps(s);
  let out = "";
  let i = 0;
  while (i < a.length) {
    if (a[i] !== 0x26) {
      out += String.fromCodePoint(a[i++]);
      continue;
    }
    let j = i + 1;
    if (a[j] === 0x23) {
      if (isDec(a[j + 1] ?? -1)) {
        j += 1;
        while (j < a.length && isDec(a[j])) j++;
      } else if ((a[j + 1] === 0x78 || a[j + 1] === 0x58) && isHex(a[j + 2] ?? -1)) {
        j += 2;
        while (j < a.length && isHex(a[j])) j++;
      } else {
        out += "&";
        i++;
        continue;
      }
    } else {
      while (j < a.length && j - (i + 1) < 32 && !NAME_STOP.has(a[j])) j++;
      if (j === i + 1) {
        out += "&";
        i++;
        continue;
      }
    }
    if (a[j] === 0x3b) j++;
    out += charref(fromCps(a, i + 1, j));
    i = j;
  }
  return out;
}

function charref(s: string): string {
  if (s[0] === "#") {
    const hex = s[1] === "x" || s[1] === "X";
    const digits = (hex ? s.slice(2) : s.slice(1)).replace(/;$/, "");
    const big = BigInt(hex ? "0x" + digits : digits);
    if (big > 0x10ffffn) return "�";
    const n = Number(big);
    if (T.invalidCharrefs.has(n)) return T.invalidCharrefs.get(n)!;
    if (n >= 0xd800 && n <= 0xdfff) return "�";
    if (T.invalidCodepoints.has(n)) return "";
    return String.fromCodePoint(n);
  }
  if (T.html5.has(s)) return T.html5.get(s)!;
  const a = cps(s);
  for (let x = a.length - 1; x > 1; x--) {
    const head = fromCps(a, 0, x);
    if (T.html5.has(head)) return T.html5.get(head)! + fromCps(a, x);
  }
  return "&" + s;
}

const htmlText = (text: string) => unescape(tags(hidden(text)));

const KEYWORDS = ["def", "function", "sub", "class", "func", "fn"];
const identHead = (c: number) => c === 0x5f || (c >= 0x41 && c <= 0x5a) || (c >= 0x61 && c <= 0x7a);
const identTail = (c: number) => identHead(c) || isDec(c);

/** re.findall of `\b(?:def|function|sub|class|func|fn)\s+([A-Za-z_][A-Za-z0-9_]*)`. */
function defines(text: string): string[] {
  const a = cps(text);
  const out: string[] = [];
  let p = 0;
  outer: while (p < a.length) {
    if (p === 0 || !isW(a[p - 1])) {
      for (const kw of KEYWORDS) {
        let k = 0;
        while (k < kw.length && a[p + k] === kw.charCodeAt(k)) k++;
        if (k < kw.length) continue;
        let q = p + kw.length;
        const s0 = q;
        while (q < a.length && T.space.has(a[q])) q++;
        if (q === s0 || !(q < a.length && identHead(a[q]))) continue;
        const start = q;
        while (q < a.length && identTail(a[q])) q++;
        out.push(fromCps(a, start, q));
        p = q;
        continue outer;
      }
    }
    p++;
  }
  return out;
}

/** How many times `\bname\b` occurs (name is an identifier: \w all through). */
function named(text: string, name: string): number {
  const a = cps(text);
  const b = cps(name);
  let n = 0;
  let p = 0;
  while (p + b.length <= a.length) {
    let k = 0;
    while (k < b.length && a[p + k] === b[k]) k++;
    if (k === b.length && (p === 0 || !isW(a[p - 1])) && (p + b.length === a.length || !isW(a[p + b.length]))) {
      n++;
      p += b.length;
    } else p++;
  }
  return n;
}

// ── the pile ───────────────────────────────────────────────────────────────
/** kernel.py's stem: an English word's plain form; only words of ASCII letters. */
function stem(w: string): string {
  if (w.length < 3 || !/^[A-Za-z]+$/.test(w)) return w;
  let s = w;
  let n = s.length;
  if (n > 4 && (s.endsWith("ies") || s.endsWith("ied"))) s = s.slice(0, n - 3) + "y";
  else if (n > 4 && s.endsWith("ing")) s = s.slice(0, n - 3);
  else if (n > 3 && s.endsWith("ed") && !s.endsWith("eed")) s = s.slice(0, n - 2);
  else if (n > 3 && s.endsWith("s") && !s.endsWith("ss")) s = s.slice(0, n - 1);
  n = s.length;
  if (n > 3 && s[n - 1] === s[n - 2] && !"aeiouls".includes(s[n - 1])) s = s.slice(0, --n);
  if (n > 2 && s.endsWith("e")) s = s.slice(0, n - 1);
  return s;
}

/** kernel.py's forms: words, and each one's plain form. */
function forms(ws: string[]): Set<string> {
  const out = new Set(ws);
  for (const w of ws) out.add(stem(w));
  return out;
}

function holds(w: string, toks: Set<string>): boolean {
  if (toks.has(w) || toks.has(stem(w))) return true;
  if (len(w) < 4 || !cps(w).some((c) => T.digit.has(c))) return false;
  for (const t of toks) if (t.endsWith(w) || t.startsWith(w)) return true;
  return false;
}

function echo(bite: string, text: string): boolean {
  const ws = words(bite);
  const ts = words(text);
  const n = Math.min(ws.length, T.ECHO_RUN);
  if (n < 3) return false;
  const runs = new Set<string>();
  for (let i = 0; i + n <= ts.length; i++) runs.add(JSON.stringify(ts.slice(i, i + n)));
  for (let i = 0; i + n <= ws.length; i++) if (runs.has(JSON.stringify(ws.slice(i, i + n)))) return true;
  return false;
}

interface Chunk {
  path: string;
  line: number;
  text: string;
  id: string;
  source?: string;
}

const chunkJson = (c: Chunk): J => obj(["path", c.path], ["line", BigInt(c.line)], ["text", c.text], ["id", c.id]);

/** Path.rglob("*"), every entry, by parts. */
function walk(dir: string, parts: string[], out: string[][]): void {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const mine = [...parts, e.name];
    out.push(mine);
    if (e.isDirectory()) walk(path.join(dir, e.name), mine, out);
  }
}

function byParts(a: string[], b: string[]): number {
  for (let i = 0; i < Math.min(a.length, b.length); i++) {
    const c = byCodePoint(a[i], b[i]);
    if (c) return c;
  }
  return a.length - b.length;
}

function suffix(name: string): string {
  const i = name.lastIndexOf(".");
  return i > 0 && i < name.length - 1 ? name.slice(i) : "";
}

/** UTF-8, strictly, as Python's bytes.decode: a BOM is kept as a character. */
const UTF8 = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });

/** One file's paragraphs, as chunks cuts them; none when the kernel doesn't read it. */
function chunked(p: string, relPath: string, name: string): Chunk[] {
  let text: string;
  try {
    const st = fs.statSync(p);
    if (!st.isFile() || st.size > T.MAX_FILE) return [];
    const raw = fs.readFileSync(p);
    if (raw.subarray(0, T.SNIFF).includes(0)) return [];
    text = UTF8.decode(raw);
  } catch {
    return [];
  }
  if ([".html", ".htm"].includes(suffix(name).toLowerCase())) text = htmlText(text);
  const out: Chunk[] = [];
  const lines = [...splitlines(text), ""];
  let para: string[] = [];
  let start = 1;
  let size = 0;
  lines.forEach((line, k) => {
    const i = k + 1;
    if (para.length && (blank(line) || size + len(line) > T.MAX_CHUNK)) {
      const body = para.join("\n");
      out.push({ path: relPath, line: start, text: body, id: h256(body) });
      para = [];
      size = 0;
    }
    if (!blank(line)) {
      if (!para.length) start = i;
      para.push(take(line, T.MAX_CHUNK));
      size += len(para[para.length - 1]) + 1;
    }
  });
  return out;
}

/** os.path.samefile: one file by two paths (a link, a hard link); false when either is not there. */
function sameFile(a: string, b: string): boolean {
  try {
    const x = fs.statSync(a);
    const y = fs.statSync(b);
    return x.ino === y.ino && x.dev === y.dev;
  } catch {
    return false;
  }
}

/** Whether p really is under one of roots, links followed to the end. */
const liesIn = (p: string, roots: string[]) => roots.some((r) => inside(p, r));

const isLink = (p: string) => {
  try {
    return fs.lstatSync(p).isSymbolicLink();
  } catch {
    return false;
  }
};

/**
 * A link to a file is read only when the file it comes to lies under pile or one of the folders in
 * inside; one that goes out is left out, and its name is added to left when it is given.
 */
function chunks(pile: string, skip: string[] = [], within: string[] = [], left?: string[]): Chunk[] {
  const roots = [pile, ...within];
  const all: string[][] = [];
  walk(pile, [], all);
  all.sort(byParts);
  const out: Chunk[] = [];
  for (const rel of all) {
    const p = path.join(pile, ...rel);
    let st: fs.Stats;
    try {
      st = fs.statSync(p);
    } catch {
      continue;
    }
    if (!st.isFile() || rel.some((part) => part.startsWith("."))) continue;
    if (skip.some((k) => sameFile(p, k))) continue;
    if (isLink(p) && !liesIn(p, roots)) {
      left?.push(rel.join("/"));
      continue;
    }
    out.push(...chunked(p, rel.join("/"), rel[rel.length - 1]));
  }
  return out;
}

// ── sources: the person's files, read where they are kept (CONST-VI-9) ─────
/** One line of a list: the line, the path as written made whole with no link followed, the file it comes to. */
interface Entry {
  line: string;
  lex: string;
  real: string;
}

/** The files a list names, in its order. */
function entries(lst: string): Entry[] {
  const out: Entry[] = [];
  for (const raw of splitlines(UTF8.decode(fs.readFileSync(lst)))) {
    const line = strip(raw);
    if (line && !line.startsWith("#")) {
      const f = path.isAbsolute(line) ? line : path.join(path.dirname(resolved(lst)), line);
      out.push({ line, lex: path.resolve(f), real: resolved(f) });
    }
  }
  return out;
}

/** The files a list names, in its order, each once. */
function listed(lst: string): string[] {
  const out: string[] = [];
  for (const e of entries(lst)) if (!out.includes(e.real)) out.push(e.real);
  return out;
}

const isFile = (p: string) => {
  try {
    return fs.statSync(p).isFile();
  } catch {
    return false;
  }
};

/** os.path.commonpath of absolute paths, part by part. */
function commonPath(ps: string[]): string {
  const split = ps.map((p) => p.split(path.sep));
  const first = split[0];
  let n = 0;
  while (n < first.length && split.every((s) => s[n] === first[n])) n++;
  return first.slice(0, n).join(path.sep) || path.sep;
}

/**
 * A file named by a link, or by a path through one, is read only when it really lies under the folder that
 * holds the name or one of the folders in within; one that goes out is left out, and its line is added to
 * left when it is given.
 */
function listChunks(lst: string, skip: string[] = [], within: string[] = [], left?: string[]): Chunk[] {
  const files: string[] = [];
  for (const e of entries(lst)) {
    if (e.real !== e.lex && !skip.some((k) => sameFile(e.real, k)) && !liesIn(e.real, [path.dirname(e.lex), ...within])) {
      if (isFile(e.real)) left?.push(e.line);
      continue;
    }
    if (!files.includes(e.real)) files.push(e.real);
  }
  if (!files.length) return [];
  const root = commonPath(files.map((f) => path.dirname(f)));
  const rels = files.map((f) => [path.relative(root, f).split(path.sep), f] as [string[], string]);
  rels.sort((a, b) => byParts(a[0], b[0]));
  const out: Chunk[] = [];
  for (const [rel, f] of rels) {
    if (!rel.some((part) => part.startsWith(".")) && !skip.some((k) => sameFile(f, k)))
      out.push(...chunked(f, rel.join("/"), rel[rel.length - 1]));
  }
  return out;
}

/** Everything the box reads: its pile folder, then each source in name order, each as NAME/path. */
/** Whether the box and what it reads overlap: the box inside a folder it
 * reads, a folder it reads inside the box, or a file a list names inside the
 * box. `ats` are the pile and the sources' places, a list as @FILE. */
function boxReads(box: string, ats: string[]): boolean {
  return ats.some((at) => {
    if (at.startsWith("@")) {
      try {
        return listed(at.slice(1)).some((f) => inside(f, box));
      } catch {
        return false; // a list not readable now is read as nothing
      }
    }
    return inside(box, at) || inside(at, box);
  });
}

function pileOfBox(cfg: JMap, left?: string[]): Chunk[] {
  const skip = ["key", "old_key"].filter((k) => cfg.has(k)).map((k) => cfg.get(k) as string); // their keys, never passages
  const given = (cfg.get("sources") as JMap | undefined) ?? new Map<string, J>();
  const here = [
    ...(cfg.has("pile") ? [cfg.get("pile") as string] : []),
    ...[...given.values()].map((v) => v as string).filter((v) => !v.startsWith("@")),
  ]; // the folders the box reads
  const out: Chunk[] = cfg.has("pile") ? chunks(cfg.get("pile") as string, skip, here, left) : [];
  const tops = new Set(out.map((c) => c.path.split("/")[0]));
  const srcs = (cfg.get("sources") as JMap | undefined) ?? new Map<string, J>();
  for (const name of [...srcs.keys()].sort(byCodePoint)) {
    if (tops.has(name)) throw new Error(`the source ${name} has the name of a file or folder at the top of the pile`);
    const at = srcs.get(name) as string;
    const gone: string[] = [];
    const part = at.startsWith("@") ? listChunks(at.slice(1), skip, here, gone) : chunks(at, skip, here, gone);
    left?.push(...gone.map((n) => `${name}/${n}`));
    out.push(...part.map((c) => ({ ...c, path: `${name}/${c.path}`, source: name })));
  }
  return out;
}

/** NAME=FOLDER or NAME=@LIST as [name, where], or why not. */
function sourceOf(given: string): [string, string] | string {
  const eq = given.indexOf("=");
  const name = eq < 0 ? given : given.slice(0, eq);
  const at = eq < 0 ? "" : given.slice(eq + 1);
  if (eq < 0 || !name || at === "" || at === "@") return `${given}: a source is NAME=FOLDER or NAME=@LIST`;
  if (name.includes("/") || name.includes("\\") || name.startsWith(".")) return `${name}: a source's name is plain, no / and not starting with .`;
  const where = at.startsWith("@") ? at.slice(1) : at;
  if (at.startsWith("@")) {
    if (!isFile(where)) return `${where}: a list of files is a file, and isn't there`;
    const gone = listed(where).filter((f) => !isFile(f));
    if (gone.length) return `${where} names ${gone.length} file${gone.length === 1 ? "" : "s"} that aren't there, the first ${gone[0]}`;
    return [name, "@" + resolved(where)];
  }
  if (!fs.existsSync(where) || !fs.statSync(where).isDirectory()) return `${where} is not a folder`;
  return [name, resolved(where)];
}

/** An exact rational, for the rank's scores. */
type Q = [bigint, bigint];
const gcd = (a: bigint, b: bigint): bigint => (b === 0n ? (a < 0n ? -a : a) : gcd(b, a % b));
const qAdd = (x: Q, y: Q): Q => {
  const n = x[0] * y[1] + y[0] * x[1];
  const d = x[1] * y[1];
  const g = gcd(n, d) || 1n;
  return [n / g, d / g];
};
const qCmp = (x: Q, y: Q) => {
  const l = x[0] * y[1];
  const r = y[0] * x[1];
  return l < r ? -1 : l > r ? 1 : 0;
};

type Alias = Map<string, string[]>;
const WORDS_BAD = ": one word = one or more words, a comma between";

/** kernel.py's parse_words: their words list as {their word: the folder's words}, or why not. */
function parseWords(text: string): [Alias, string | null] {
  const out: Alias = new Map();
  const lines = splitlines(text);
  for (let n = 1; n <= lines.length; n++) {
    const s = strip(lines[n - 1]);
    if (!s || s.startsWith("#")) continue;
    const eq = s.indexOf("=");
    const left = eq < 0 ? s : s.slice(0, eq);
    const right = eq < 0 ? "" : s.slice(eq + 1);
    const theirs = right.split(",").map((x) => words(x));
    if (eq < 0 || words(left).length !== 1 || theirs.some((t) => t.length !== 1))
      return [new Map(), `words list line ${n}${WORDS_BAD}`];
    const her = words(left)[0];
    if (!out.has(her)) out.set(her, []);
    const mine = out.get(her)!;
    for (const [t] of theirs) if (t !== her && !mine.includes(t)) mine.push(t);
  }
  const res: Alias = new Map();
  for (const [w, ts] of out) if (ts.length) res.set(w, [...ts].sort(byCodePoint));
  return [res, null];
}

/** kernel.py's read_words: [the list, its SHA-256, why not], kept like the key. */
function readWords(file: string, box: string): [Alias | null, string, string | null] {
  if (inside(file, box)) return [null, "", "the words list can't live inside the box"];
  try {
    if (process.platform !== "win32" && fs.statSync(file).mode & 0o077)
      return [null, "", `${file} is readable beyond its owner; chmod 600 it`];
    const raw = fs.readFileSync(file);
    let text: string;
    try {
      text = UTF8.decode(raw);
    } catch {
      return [null, "", "the words list could not be read: UnicodeDecodeError"];
    }
    const [alias, why] = parseWords(text);
    if (why !== null) return [null, "", why];
    return [alias, crypto.createHash("sha256").update(raw).digest("hex"), null];
  } catch (e) {
    return [null, "", `the words list could not be read: ${pyErrName(e)}`];
  }
}

/** Their word holds where it, or a word their list reads it as, does. */
function heldBy(w: string, toks: Set<string>, alias: Alias): boolean {
  return holds(w, toks) || (alias.get(w) ?? []).some((x) => holds(x, toks));
}

/** How many ASCII digits run from i. */
function digits(t: string, i: number): number {
  let j = i;
  while (j < t.length && t[j] >= "0" && t[j] <= "9") j++;
  return Math.max(0, j - i);
}

function date(y: string, m: string, d: string): string {
  let ok = (y.startsWith("19") || y.startsWith("20")) && m >= "01" && m <= "12" && d >= "01" && d <= "31";
  if (ok && m === "02") {
    const n = parseInt(y, 10);
    ok = d <= (n % 4 === 0 && (n % 100 !== 0 || n % 400 === 0) ? "29" : "28");
  } else if (ok && (m === "04" || m === "06" || m === "09" || m === "11")) {
    ok = d <= "30";
  }
  return ok ? y + m + d : "";
}

/** kernel.py's _day_month: a/b/y read only when it can't be misread. */
function dayMonth(a: string, b: string, y: string): string {
  const x = Number(a);
  const z = Number(b);
  const two = (v: number) => String(v).padStart(2, "0");
  if (x === z || (x > 12 && z <= 12)) return date(y, two(z), two(x));
  if (z > 12 && x <= 12) return date(y, two(x), two(z));
  return "";
}

/** kernel.py's newest: the latest ISO or compact date written in t, or "". */
function newest(t: string): string {
  let best = "";
  let i = 0;
  while (i < t.length) {
    let n = digits(t, i);
    if (n === 0) {
      i++;
      continue;
    }
    let got = "";
    if (n === 8) {
      got = date(t.slice(i, i + 4), t.slice(i + 4, i + 6), t.slice(i + 6, i + 8));
    } else if (n === 4 && t[i + 4] === "-" && digits(t, i + 5) === 2 && t[i + 7] === "-" && digits(t, i + 8) === 2) {
      got = date(t.slice(i, i + 4), t.slice(i + 5, i + 7), t.slice(i + 8, i + 10));
      if (got) n = 10;
    } else if (n <= 2 && (t[i + n] === "/" || t[i + n] === ".")) {
      const sep = t[i + n];
      const m = digits(t, i + n + 1);
      const j = i + n + 1 + m;
      if (m >= 1 && m <= 2 && t[j] === sep && digits(t, j + 1) === 4) {
        got = dayMonth(t.slice(i, i + n), t.slice(i + n + 1, j), t.slice(j + 1, j + 5));
        if (got) n = j + 5 - i;
      }
    }
    if (got > best) best = got;
    i += n;
  }
  return best;
}

/** kernel.py's dates: each chunk's date, carried down its file; 0 for none. */
/** A chunk's path as its own folder names it: a source's name is no word of it (CONST-VI-9). */
const ownPath = (c: Chunk): string => (c.source ? c.path.slice(c.source.length + 1) : c.path);

function dates(pile: Chunk[]): number[] {
  const out: number[] = [];
  let path: string | null = null;
  let cur = "";
  for (const c of pile) {
    if (c.path !== path) {
      path = c.path;
      cur = newest(ownPath(c));
    }
    const t = newest(c.text);
    if (t > cur) cur = t;
    out.push(cur ? Number(cur) : 0);
  }
  return out;
}

function rank(pile: Chunk[], bite: string, alias: Alias): Chunk[] {
  const want = new Set(words(bite).filter((w) => !T.FUNCTION.has(w)));
  if (!want.size) return [];
  const when = dates(pile);
  const held: [Chunk, Set<string>, number][] = [];
  pile.forEach((c, k) => {
    const toks = forms([...words(c.text), ...words(ownPath(c))]); // a folder's name is the person's word too
    const h = new Set([...want].filter((w) => heldBy(w, toks, alias)));
    if (BigInt(h.size) * T.HOLD[1] >= T.HOLD[0] * BigInt(want.size)) held.push([c, h, when[k]]);
  });
  const df = new Map<string, bigint>();
  for (const w of want) df.set(w, BigInt(held.filter(([, h]) => h.has(w)).length));
  const scored: [Q, Chunk, number][] = [];
  for (const [c, h, d] of held) {
    if (!h.size) continue;
    let s: Q = [0n, 1n];
    for (const w of h) s = qAdd(s, [1n, df.get(w)!]);
    scored.push([s, c, d]);
  }
  // a log grows downward: on one date, the later line is the newer one
  const copies = new Map<string, number>();
  for (const c of pile) copies.set(c.id, (copies.get(c.id) ?? 0) + 1);
  scored.sort(
    (x, y) =>
      qCmp(y[0], x[0]) ||
      copies.get(x[1].id)! - copies.get(y[1].id)! || // said once before said every week
      y[2] - x[2] ||
      byCodePoint(x[1].path, y[1].path) ||
      (x[2] ? y[1].line - x[1].line : x[1].line - y[1].line),
  );
  const out: Chunk[] = []; // one id, one place
  for (const [, c] of scored) {
    if (out.length === T.TOP) break;
    if (!out.some((x) => x.id === c.id)) out.push(c);
  }
  return out;
}

function look(pile: Chunk[], bite: string, served: Chunk[], alias: Alias): J[] {
  const out: J[] = [];
  const ws = words(bite);
  const want = [...new Set(ws)].filter((w) => !T.FUNCTION.has(w));
  const hint = (why: string, where: string | null, next: string | null): J => {
    const m: JMap = obj(["why", why]);
    if (where !== null) m.set("where", where);
    if (next !== null) m.set("next", next);
    return m;
  };
  if (!want.length) out.push(hint("every word is a common one: name the thing you mean", null, null));
  const every = new Set<string>();
  for (const c of pile) for (const w of forms([...words(c.text), ...words(ownPath(c))])) every.add(w);
  const absent = want.filter((w) => !heldBy(w, every, alias));
  for (const w of want) {
    // said, so a match their list made is never taken for theirs
    if (holds(w, every)) continue;
    const read = (alias.get(w) ?? []).filter((x) => holds(x, every));
    if (read.length) out.push(hint(`read ${w} as ${read.join(", ")}, from your words list`, null, null));
  }
  if (absent.length)
    out.push(hint("no file in your folder has " + absent.join(", "), "it may be called something else there", T.NEXT.get("other words")!));
  for (const c of served) {
    for (const name of new Set(defines(c.text))) {
      const uses = new Set<string>();
      for (const d of pile) if (d !== c && named(d.text, name) > 0) uses.add(d.path);
      if (named(c.text, name) > 1) uses.add(c.path);
      const sorted = [...uses].sort(byCodePoint);
      out.push(
        hint(
          `${name} is defined at ${c.path}:${c.line}`,
          sorted.length ? "also named in " + sorted.join(", ") : "nothing else in your folder names it",
          T.NEXT.get("unused")!,
        ),
      );
    }
  }
  if (ws.length && T.MAKE.has(ws[0])) out.push(hint("this asks for something made", null, T.NEXT.get("made")!));
  return out;
}

// ── the door ───────────────────────────────────────────────────────────────
function door(prop: J | undefined, served: Set<string>): string | null {
  const keys = ["path", "data", "cites", "claim"];
  if (!(prop instanceof Map) || prop.size !== 4 || !keys.every((k) => prop.has(k)))
    return "a row is exactly {path, data, cites, claim}";
  const p = prop.get("path");
  if (typeof p !== "string" || !p || p.startsWith("/") || p.startsWith("\\") || p.split("/").includes(".."))
    return "a path is plain and relative, inside the box";
  if (typeof prop.get("data") !== "string" || !Array.isArray(prop.get("cites"))) return "data is text and cites a list";
  const claim = prop.get("claim");
  if (typeof claim !== "string" || blank(claim)) return "a claim says why";
  for (const c of prop.get("cites") as J[])
    if (typeof c !== "string" || !served.has(c)) return "a cite that the last bite didn't serve";
  return null;
}

// ── the record: genesis's, in the one script's format ──────────────────────
interface Read {
  rows: JMap[];
  breaks: string[];
}

/** str() of a value, as Python prints it in a message. */
function pyStr(v: J | undefined): string {
  if (v === null || v === undefined) return "None";
  if (typeof v === "boolean") return v ? "True" : "False";
  return String(v);
}

function read(file: string): Read {
  const r: Read = { rows: [], breaks: [] };
  if (!fs.existsSync(file)) return r;
  const data = UTF8.decode(fs.readFileSync(file));
  if (data && !data.endsWith("\n")) {
    r.breaks.push("torn tail: the last line is unterminated; a human looks first");
    return r;
  }
  let prev: J = T.GENESIS;
  const lines = data ? data.slice(0, -1).split("\n") : [];
  lines.forEach((line, i) => {
    let row: J | undefined;
    try {
      row = loads(line);
    } catch {
      row = undefined;
    }
    if (!(row instanceof Map) || !T.ROW_KEYS.every((k) => (row as JMap).has(k))) {
      r.breaks.push(`line ${i}: garbled, not a record row`);
      return;
    }
    const body = new Map(row);
    body.delete("hash");
    let hash = "";
    try {
      hash = h256(canon(body));
    } catch {
      hash = "";
    }
    if (row.get("prev") !== prev || hash !== row.get("hash")) r.breaks.push(`row ${pyStr(row.get("n"))}: chain broken`);
    const n = row.get("n");
    if (typeof n !== "bigint" || n !== BigInt(r.rows.length)) {
      const shown = typeof n === "string" ? `'${n}'` : pyStr(n);
      r.breaks.push(`row ${shown}: out of place, it is row ${r.rows.length}`);
    }
    r.rows.push(row);
    prev = row.get("hash") ?? null;
  });
  return r;
}

/** One writer at a time. Node has no flock, so the lock is a directory made
 *  beside the record (mkdir is atomic): it keeps two writers of this port
 *  apart, not this port and kernel.py (which flocks the record itself). */
function withLock<V>(box: string, fn: () => V): V {
  const lock = path.join(box, "record.jsonl.ts-lock");
  const until = Date.now() + 10000;
  for (;;) {
    try {
      fs.mkdirSync(lock);
      break;
    } catch (e) {
      if ((e as NodeJS.ErrnoException).code !== "EEXIST" || Date.now() > until) throw e;
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 20);
    }
  }
  try {
    return fn();
  } finally {
    fs.rmdirSync(lock);
  }
}

/** A box made before places were marked gets its place secret once, under
 *  the record's lock, as kernel.py's placed. */
function placed(box: string, cfg: JMap): JMap {
  if (cfg.has("place_key")) return cfg;
  return withLock(box, () => {
    const now = config(box);
    if (!now.has("place_key")) {
      now.set("place_key", crypto.randomBytes(32).toString("hex"));
      const next = path.join(box, "kernel.json.new");
      fs.writeFileSync(next, dumpsDefault(now, true) + "\n");
      fs.renameSync(next, path.join(box, "kernel.json"));
    }
    return now;
  });
}

function append(box: string, ts: string, kind: string, who: string, fields: JMap): JMap {
  const file = path.join(box, "record.jsonl");
  const row = withLock(box, () => {
    const r = read(file); // the true tail, read under the lock
    if (r.breaks.length) throw new Error(r.breaks.join("; "));
    const sealed = kind === "seal" && who === "human";
    const row: JMap = obj(
      ["n", BigInt(r.rows.length)],
      ["kind", kind],
      ["who", who],
      ["family", "kernel"],
      ["standing", sealed ? "sealed" : "unattested"],
      ["version", VERSION],
      ["ts", ts],
    );
    const rest = new Map(fields);
    row.set("where", rest.has("where") ? rest.get("where")! : null);
    rest.delete("where");
    for (const [k, v] of rest) row.set(k, v);
    row.set("prev", r.rows.length ? r.rows[r.rows.length - 1].get("hash")! : T.GENESIS);
    row.set("hash", h256(canon(row)));
    const fd = fs.openSync(file, "a");
    try {
      fs.writeSync(fd, Buffer.from(canon(row) + "\n", "utf8"));
      fs.fsyncSync(fd);
    } finally {
      fs.closeSync(fd);
    }
    return row;
  });
  if (row.get("n") === 0n) {
    try {
      const d = fs.openSync(box, "r"); // the new name survives a crash
      try {
        fs.fsyncSync(d);
      } finally {
        fs.closeSync(d);
      }
    } catch {
      // a directory that can't be opened here: as kernel.py without O_DIRECTORY
    }
  }
  return row;
}

// ── the box: theirs ────────────────────────────────────────────────────────
const config = (box: string) => loads(fs.readFileSync(path.join(box, "kernel.json"), "utf8")) as JMap;

/** Path.resolve(): absolute, symlinks resolved as far as the path exists. */
function resolved(p: string): string {
  const abs = path.resolve(p);
  const tail: string[] = [];
  let probe = abs;
  while (!fs.existsSync(probe)) {
    const parent = path.dirname(probe);
    if (parent === probe) break;
    tail.unshift(path.basename(probe));
    probe = parent;
  }
  try {
    return path.join(fs.realpathSync(probe), ...tail);
  } catch {
    return abs;
  }
}

function inside(p: string, box: string): boolean {
  const a = resolved(p);
  const b = resolved(box);
  return a === b || a.startsWith(b.endsWith(path.sep) ? b : b + path.sep);
}

function pyErrName(e: unknown): string {
  const code = (e as NodeJS.ErrnoException).code;
  if (code === "ENOENT") return "FileNotFoundError";
  if (code === "EACCES" || code === "EPERM") return "PermissionError";
  return "OSError";
}

/** Whether a box reading `pile` and `srcs` (NAME -> folder or @list, as kernel.json holds them) would read `key` as a passage. */
function inReach(key: string, pile: string | null, srcs: Map<string, string>): boolean {
  const k = resolved(key);
  if (pile !== null && inside(k, pile)) return true;
  for (const at of srcs.values()) {
    if (at.startsWith("@") ? listed(at.slice(1)).includes(k) : inside(k, at)) return true;
  }
  return false;
}

function readKey(file: string, box: string): [Buffer | null, string | null] {
  if (inside(file, box)) return [null, "the key can't live inside the box"];
  let reach = false;
  try {
    const cfg = JSON.parse(fs.readFileSync(path.join(box, "kernel.json"), "utf8"));
    reach = inReach(file, cfg.pile ?? null, new Map(Object.entries(cfg.sources ?? {}) as [string, string][]));
  } catch {
    reach = false; // a box whose settings can't be read has no key to hide in it
  }
  if (reach) return [null, "the key can't live inside a folder the box reads"];
  try {
    if (process.platform !== "win32" && fs.statSync(file).mode & 0o077)
      return [null, `${file} is readable beyond its owner; chmod 600 it`];
    const hex = strip(fs.readFileSync(file, "utf8"));
    if (!/^([0-9a-fA-F]{2})*$/.test(hex)) return [null, "the key could not be read: ValueError"];
    return [Buffer.from(hex, "hex"), null];
  } catch (e) {
    return [null, `the key could not be read: ${pyErrName(e)}`];
  }
}

// ── what the box was made with, pinned on its record (#436) ────────────────
// As kernel.py: the boot row holds the folders' hashes and the key's id, an
// HMAC under the key that names it without saying it; a box from before is
// pinned at its first use. This port has no key pair (no pub, old_key, pair
// or rekey): a `pair` row is passed over, and so is a `move` row signed with
// one (`sig`), which proves nothing without a paired public half.
const KEY_ID = Buffer.from("willow key id", "utf8");
const FOLDERS = ["pile_sha256", "sources_sha256"];

/** What the record keeps of a key: an HMAC under it of a fixed text. */
const keyId = (secret: Buffer) => hmac(secret, KEY_ID);

/** Python's truth of a JSON value. */
const truthy = (v: J | undefined): boolean =>
  !(v === undefined || v === null || v === false || v === "" || v === 0n || v === 0 ||
    (Array.isArray(v) && !v.length) || (v instanceof Map && !v.size));

/** The hashes of the folders a box's settings read, as its boot row keeps them. */
function foldersOf(cfg: JMap): JMap {
  return obj(
    ["pile_sha256", cfg.has("pile") ? h256(cfg.get("pile") as string) : null],
    ["sources_sha256", truthy(cfg.get("sources")) ? h256(canon(cfg.get("sources")!)) : null],
  );
}

/** {f: r.get(f) for f in FOLDERS}, a missing one null. */
const foldersIn = (r: JMap): JMap => new Map(FOLDERS.map((f): [string, J] => [f, r.has(f) ? r.get(f)! : null]));

/** What a `move` row is proved over: the folders it moves the box to. */
const moved = (r: JMap) => "folders:" + h256(canon(foldersIn(r)));

/** The file of the secret that proves HMAC seals, while the box names it. */
function hmacAt(cfg: JMap): string | null {
  const at = cfg.get("key");
  return typeof at === "string" && at !== "" ? at : null;
}

interface Pin {
  keyId?: string;
  folders?: JMap;
  foldersAt?: J;
}

/** [what the record pins, why it can't be told], as kernel.py's pins. */
function pins(box: string, rows: JMap[], cfg: JMap): [Pin, string | null] {
  const pin: Pin = {};
  let got: [Buffer | null, string | null] | null = null; // the HMAC secret, read once and only if a row needs it
  const under = (r: JMap, subj: string, act: string): boolean | null => {
    if (got === null) {
      const at = hmacAt(cfg);
      got = at !== null ? readKey(at, box) : [null, "the box names no key"];
    }
    if (got[0] !== null && pin.keyId !== undefined && keyId(got[0]) !== pin.keyId)
      got = [null, "kernel.json names another key than the one this box was made with"];
    if (got[0] === null) return null;
    const want = Buffer.from(proof(got[0], subj, act), "utf8");
    const have = Buffer.from(pyStr(r.get("proof")), "utf8");
    return want.length === have.length && crypto.timingSafeEqual(want, have);
  };
  for (const r of rows) {
    const kind = r.get("kind");
    if ((kind === "boot" && r.get("n") === 0n) || kind === "pin") {
      if (pin.keyId === undefined && typeof r.get("key_id") === "string") pin.keyId = r.get("key_id") as string;
      if (pin.folders === undefined && FOLDERS.some((f) => r.has(f))) {
        pin.folders = foldersIn(r);
        pin.foldersAt = r.get("n")!;
      }
    } else if (kind === "move") {
      const good = r.has("sig") ? false : under(r, moved(r), "move"); // no key pair here: a signed move is passed over
      if (good === null)
        return [pin, `the box's folders were moved at row ${pyStr(r.get("n"))}, and that is checked with your key: ${got![1]}`];
      if (good) {
        pin.folders = foldersIn(r);
        pin.foldersAt = r.get("n")!;
      }
    }
  }
  return [pin, null];
}

/** Why the box's settings aren't what its record pins, or null. */
function drift(box: string, rows: JMap[], cfg: JMap, key = false): string | null {
  const [pin, why] = pins(box, rows, cfg);
  if (why !== null) return why;
  if (pin.folders !== undefined && canon(pin.folders) !== canon(foldersOf(cfg)))
    return `kernel.json names other folders than the record holds (row ${pyStr(pin.foldersAt)}); if you moved them, run: kernel.py move`;
  return keyDrift(box, cfg, pin, key);
}

/** `drift`'s key: with `key`, the secret kernel.json names against the pinned id. */
function keyDrift(box: string, cfg: JMap, pin: Pin, key: boolean): string | null {
  const at = key && pin.keyId !== undefined ? hmacAt(cfg) : null;
  const secret = at !== null ? readKey(at, box)[0] : null;
  if (secret !== null && keyId(secret) !== pin.keyId) return "kernel.json names another key than the one this box was made with";
  return null;
}

/** A box from before keys and folders were pinned: what it reads now, and
 *  with `key` the key that is proving an act, pinned once, at first use. */
function pinFirst(box: string, rows: JMap[], cfg: JMap, ts: string, key: boolean): void {
  const [pin] = pins(box, rows, cfg);
  const more: JMap = new Map();
  if (pin.folders === undefined) for (const [f, v] of foldersOf(cfg)) if (v !== null) more.set(f, v);
  const at = key && pin.keyId === undefined && !cfg.has("pub") ? hmacAt(cfg) : null;
  const secret = at !== null ? readKey(at, box)[0] : null;
  if (secret !== null) more.set("key_id", keyId(secret));
  if (more.size) append(box, ts, "pin", "kernel", more);
}

/** The field that proves a seal, No or move, or why not: `proof`, the HMAC
 *  (this port has no key pair, so never `sig`). */
function proves(box: string, subj: string, act: string, asked: string | null = null): [JMap | null, string | null] {
  const [key, why] = readKey(config(box).get("key") as string, box);
  if (key === null) return [null, why];
  return [obj(["proof", proof(key, subj, act, asked)]), null];
}

/** The sources a command line names (NAME=FOLDER or NAME=@LIST), or why not. */
function givenSources(pile: string | null, froms: string[]): Map<string, string> | string {
  const found = new Map<string, string>();
  for (const given of froms) {
    const got = sourceOf(given);
    if (typeof got === "string") return got;
    if (found.has(got[0])) return `${got[0]}: a source's name is given once`;
    if (pile !== null && fs.existsSync(path.join(pile, got[0]))) return `${got[0]}: the pile already holds that name at its top`;
    found.set(got[0], got[1]);
  }
  if (pile === null && !found.size) return "a box reads a pile folder, sources, or both";
  return found;
}

/** kernel.json, replaced whole, never half written. */
function writeConfig(box: string, cfg: JMap): void {
  const next = path.join(box, "kernel.json.new");
  fs.writeFileSync(next, dumpsDefault(cfg, true) + "\n");
  fs.renameSync(next, path.join(box, "kernel.json"));
}

/** Their folders, moved: the box reads `pile` and the sources named from now
 *  on, and a row proved with their key says so (#436). Moving back to the
 *  folders the record holds needs no key: it only puts the settings right. */
function move(box: string, pile: string | null, froms: string[], ts: string): number {
  const r = read(path.join(box, "record.jsonl"));
  if (refusedBreaks(r)) return REFUSED;
  if (pile !== null && (!fs.existsSync(pile) || !fs.statSync(pile).isDirectory())) {
    console.error(`refused: ${pile} is not a folder`);
    return REFUSED;
  }
  const found = givenSources(pile, froms);
  if (typeof found === "string") {
    console.error(`refused: ${found}`);
    return REFUSED;
  }
  const cfg = config(box);
  const next: JMap = new Map([...cfg].filter(([k]) => k !== "pile" && k !== "sources"));
  if (pile !== null) next.set("pile", resolved(pile));
  if (found.size) next.set("sources", found);
  const rp = pile !== null ? resolved(pile) : null;
  for (const kk of ["key", "old_key"]) {
    if (cfg.has(kk) && inReach(cfg.get(kk) as string, rp, found)) {
      console.error("refused: the key can't live inside a folder the box reads");
      return REFUSED;
    }
  }
  if (boxReads(box, [...(rp !== null ? [rp] : []), ...found.values()])) {
    console.error("refused: the box can't live inside a folder it reads");
    return REFUSED;
  }
  const target = foldersOf(next);
  const [pin, whyPin] = pins(box, r.rows, cfg);
  if (whyPin === null && pin.folders !== undefined && canon(pin.folders) === canon(target)) {
    if (canon(next) !== canon(cfg)) {
      writeConfig(box, next);
      console.log("ready: this box reads the folders its record holds again");
    } else console.log("ready: this box already reads these folders");
    return ALIVE;
  }
  let why = whyPin ?? keyDrift(box, cfg, pin, true);
  const row: JMap = new Map([...target].filter(([, v]) => v !== null));
  let how: JMap | null = null;
  if (why === null) [how, why] = proves(box, moved(row), "move");
  if (how === null) {
    console.error(`refused: ${why}`);
    return REFUSED;
  }
  pinFirst(box, r.rows, cfg, ts, true);
  // the row first, as `words` does: settings never say more than the record
  const got = append(box, ts, "move", "human", new Map([...row, ...how]));
  writeConfig(box, next);
  console.log(`moved: this box reads its new folders from now on, row ${got.get("n")} ${(got.get("hash") as string).slice(0, 16)}`);
  return ALIVE;
}

function init(box: string, pile: string | null, key: string, ts: string, wl: string | null, froms: string[] = []): number {
  if (fs.existsSync(path.join(box, "record.jsonl"))) {
    console.error("refused: this box already has a record");
    return REFUSED;
  }
  if (pile !== null && (!fs.existsSync(pile) || !fs.statSync(pile).isDirectory())) {
    console.error(`refused: ${pile} is not a folder`);
    return REFUSED;
  }
  const found = givenSources(pile, froms);
  if (typeof found === "string") {
    console.error(`refused: ${found}`);
    return REFUSED;
  }
  if (inside(key, box)) {
    console.error("refused: the key can't live inside the box");
    return REFUSED;
  }
  if (inReach(key, pile !== null ? resolved(pile) : null, found)) {
    console.error("refused: the key can't live inside a folder the box reads");
    return REFUSED;
  }
  const ats = [...(pile !== null ? [resolved(pile)] : []), ...found.values()];
  if (boxReads(box, ats)) {
    console.error("refused: the box can't live inside a folder it reads");
    return REFUSED;
  }
  if (wl !== null) {
    const why = readWords(wl, box)[2];
    if (why !== null) {
      console.error(`refused: ${why}`);
      return REFUSED;
    }
  }
  if (!fs.existsSync(key)) {
    fs.mkdirSync(path.dirname(path.resolve(key)), { recursive: true });
    const fd = fs.openSync(key, "wx", 0o600);
    try {
      fs.writeSync(fd, crypto.randomBytes(32).toString("hex") + "\n");
    } finally {
      fs.closeSync(fd);
    }
  }
  fs.mkdirSync(box, { recursive: true });
  const cfg: JMap = obj(["key", resolved(key)], ["place_key", crypto.randomBytes(32).toString("hex")]);
  const placed: [string, J][] = [];
  // the key it is made with, by its id (#436); one that can't be read here
  // is pinned by the first act it proves
  const secret = readKey(key, box)[0];
  if (secret !== null) placed.push(["key_id", keyId(secret)]);
  if (pile !== null) {
    cfg.set("pile", resolved(pile));
    placed.push(["pile_sha256", h256(cfg.get("pile") as string)]);
  }
  if (found.size) {
    const srcs: JMap = new Map([...found.entries()].sort((a, b) => byCodePoint(a[0], b[0])));
    cfg.set("sources", srcs);
    placed.push(["sources_sha256", h256(canon(srcs))]);
  }
  if (wl !== null) cfg.set("words", resolved(wl));
  fs.writeFileSync(path.join(box, "kernel.json"), dumpsDefault(cfg, true) + "\n");
  const row = append(box, ts, "boot", "kernel", obj(["loop", "open"], ...placed));
  console.log(`ready: record started, row ${row.get("n")} ${(row.get("hash") as string).slice(0, 16)}`);
  return ALIVE;
}

function sealed(box: string, rows: JMap[], act = "seal"): Map<string, JMap> {
  const cfg = config(box);
  const [pin] = pins(box, rows, cfg);
  let [key] = readKey(cfg.get("key") as string, box);
  // only the key the record pins proves anything (#436)
  if (key !== null && pin.keyId !== undefined && keyId(key) !== pin.keyId) key = null;
  const out = new Map<string, JMap>();
  for (const r of rows) {
    if (r.get("kind") === act && key !== null) {
      const subj = r.has("subject") ? r.get("subject")! : "";
      let asked: string | null = null;
      if (act === "seal" && r.has("bite_key")) {
        const named = r.get("bite_key");
        if (typeof named !== "string") continue;
        asked = named;
      }
      const want = Buffer.from(proof(key, typeof subj === "string" ? subj : pyStr(subj), act, asked), "utf8");
      const got = Buffer.from(pyStr(r.has("proof") ? r.get("proof") : null), "utf8");
      if (want.length === got.length && crypto.timingSafeEqual(want, got)) out.set(r.get("subject") as string, r);
    }
  }
  return out;
}

const declined = (box: string, rows: JMap[]) => sealed(box, rows, "decline");

// What waits on the person: each proposal that passed the door, neither
// sealed nor declined, by subject, its first passing row, in the order first
// proposed. Counted once a thing to decide (CONST-V-11).
function waiting(box: string, rows: JMap[]): Map<string, JMap> {
  const good = sealed(box, rows);
  const no = declined(box, rows);
  const out = new Map<string, JMap>();
  for (const r of rows) {
    if (r.get("kind") === "proposal" && r.get("verdict") === "pass") {
      const s = r.get("subject") as string;
      if (!good.has(s) && !no.has(s) && !out.has(s)) out.set(s, r);
    }
  }
  return out;
}

// Why a suggestion that passed the door isn't offered again, or null: what
// waits, was sealed or was declined is offered once (CONST-V-11).
function offered(box: string, rows: JMap[], subj: string): string | null {
  const ways: [string, Map<string, JMap>][] = [
    ["you approved it at row", sealed(box, rows)],
    ["you declined it at row", declined(box, rows)],
    ["already waiting on your seal, row", waiting(box, rows)],
  ];
  for (const [why, held] of ways) if (held.has(subj)) return `${why} ${held.get(subj)!.get("n")}`;
  return null;
}

function refusedBreaks(r: Read): boolean {
  if (!r.breaks.length) return false;
  console.error(["refused:", ...r.breaks].join("\n  "));
  return true;
}

const propFile = (box: string, subj: string) => path.join(box, "proposals", subj.slice(9) + ".json");

/** The question a proposal was last made under, from the record: the bite its last passing proposal row names (before row `before`, if given). null when the record names none. */
function proposedUnder(rows: JMap[], subj: string, before: number | null = null): string | null {
  let last: JMap | null = null;
  for (const r of rows) {
    if (before !== null && Number(r.get("n") as bigint) >= before) break;
    if (r.get("kind") === "proposal" && r.get("subject") === subj && r.get("verdict") === "pass") last = r;
  }
  const i = last === null ? null : (last.get("bite_row") ?? null);
  if (typeof i !== "bigint" || i < BigInt(0) || i >= BigInt(rows.length)) return null;
  const b = rows[Number(i)];
  const key = b.get("kind") === "bite" ? b.get("bite_key") : null;
  return typeof key === "string" ? key : null;
}

/** What a seal stands on: [the proposal, the question it was sealed for, null], or [null, null, why not]. The key signed the subject, the hash of the proposal's bytes, so the file is served only while it still hashes to that; and the question is the record's, never a field of the file. */
function standing(box: string, rows: JMap[], subj: string, seal: JMap): [JMap | null, string | null, string | null] {
  let prop: JMap;
  try {
    const o = loads(fs.readFileSync(propFile(box, subj), "utf8"));
    if (!(o instanceof Map) || !["path", "data", "cites", "claim"].every((k) => o.has(k))) throw new Error("not a proposal");
    prop = o as JMap;
  } catch {
    return [null, null, "is missing or can't be read"];
  }
  if (subjectOf(prop) !== subj) return [null, null, "is not the bytes that were sealed"];
  const named = seal.get("bite_key");
  const key = seal.has("bite_key") ? (typeof named === "string" ? named : null) : proposedUnder(rows, subj, Number(seal.get("n") as bigint));
  if (key === null) return [null, null, "was made under no question the record names"];
  return [prop, key, null];
}

function bite(box: string, text: string, ts: string): number {
  const r = read(path.join(box, "record.jsonl"));
  if (refusedBreaks(r)) return REFUSED;
  const key = biteKey(text);
  if (key === null) {
    console.error("refused: a bite with no words");
    return REFUSED;
  }
  // the folders it reads are the ones its record pins (#436)
  const why0 = drift(box, r.rows, config(box));
  if (why0 !== null) {
    console.error(`refused: ${why0}`);
    return REFUSED;
  }
  pinFirst(box, r.rows, config(box), ts, false);
  for (const [subj, row] of sealed(box, r.rows)) {
    // a sealed answer for these words, first
    const [prop, asked, why] = standing(box, r.rows, subj, row);
    if (why === null && asked === key) {
      append(box, ts, "bite", "kernel", obj(["bite_key", key], ["answered_by", subj], ["served", []]));
      console.log(dumpsShown(obj(["state", "sealed"], ["answer", prop!.get("data")!], ["by", subj])));
      return ALIVE;
    }
  }
  const cfg = placed(box, config(box));
  let alias: Alias = new Map();
  const listed: [string, J][] = [];
  if (cfg.has("words")) {
    const [got, sha, why] = readWords(cfg.get("words") as string, box);
    if (why !== null) {
      console.error(`refused: ${why}`);
      return REFUSED;
    }
    alias = got!;
    listed.push(["words_sha256", sha]);
  }
  const srcs = (cfg.get("sources") as JMap | undefined) ?? new Map<string, J>();
  const ats = [...(cfg.has("pile") ? [cfg.get("pile") as string] : []), ...[...srcs.values()].map((v) => v as string)];
  if (boxReads(box, ats)) {
    console.error("refused: the box lives inside a folder it reads; lay it again outside");
    return REFUSED;
  }
  let pile: Chunk[];
  const left: string[] = [];
  try {
    pile = pileOfBox(cfg, left);
  } catch (e) {
    console.error(`refused: ${(e as Error).message}`);
    return REFUSED;
  }
  const served = rank(pile, text, alias);
  const refs = served.map((c) => obj(["id", c.id], ["place", `${placeMark(cfg, c.path)}:${c.line}`], ["echo", echo(text, c.text)]));
  const answers = served.filter((_, i) => !refs[i].get("echo"));
  append(box, ts, "bite", "kernel", obj(["bite_key", key], ["served", refs], ...listed));
  const state = answers.length ? "populated" : refs.length ? "echo" : "empty";
  const doc: JMap = obj(["state", state], ["bite_key", key]);
  if (left.length) doc.set("left_out", left); // links out of what the box reads, named
  doc.set(
    "served",
    refs.map((m, i) =>
      obj(["id", m.get("id")!], ["where", `${served[i].path}:${served[i].line}`], ["echo", m.get("echo")!], ["text", served[i].text]),
    ),
  );
  const hints = look(pile, text, answers.length ? served : [], alias);
  if (hints.length) doc.set("look", hints);
  console.log(dumpsShown(doc));
  return answers.length ? ALIVE : ESCALATE;
}

function propose(box: string, lines: string[], ts: string): number {
  const r = read(path.join(box, "record.jsonl"));
  if (refusedBreaks(r)) return REFUSED;
  const last = [...r.rows].reverse().find((row) => row.get("kind") === "bite");
  if (!last) {
    console.error("refused: propose answers a bite; bite first");
    return REFUSED;
  }
  const served = new Set(((last.get("served") as J[]) ?? []).map((s) => (s as JMap).get("id") as string));
  lines.forEach((line, i) => {
    let prop: J | undefined;
    try {
      prop = loads(line);
    } catch {
      prop = undefined;
    }
    let why = door(prop, served);
    if (why === null) why = offered(box, read(path.join(box, "record.jsonl")).rows, subjectOf(prop as JMap));
    if (why === null) {
      const p = prop as JMap;
      const subj = subjectOf(p);
      fs.mkdirSync(path.join(box, "proposals"), { recursive: true });
      const kept2 = new Map(p);
      kept2.set("bite_key", last.get("bite_key")!);
      fs.writeFileSync(propFile(box, subj), dumpsDefault(kept2, false));
      append(box, ts, "proposal", "kernel", obj(["subject", subj], ["verdict", "pass"], ["bite_row", last.get("n")!]));
      console.log(`pass  ${subj}  waiting on your seal`);
    } else {
      append(box, ts, "proposal", "kernel", obj(["verdict", "refused"], ["line", BigInt(i)], ["why", why]));
      console.log(`refused  line ${i}: ${why}`);
    }
  });
  // Passing the door is not acceptance: nothing propose reads is an answer
  // until the person seals it (CONST-0-1).
  return ESCALATE;
}

function seal(box: string, subj: string, ts: string): number {
  const r = read(path.join(box, "record.jsonl"));
  if (refusedBreaks(r)) return REFUSED;
  if (!r.rows.some((row) => row.get("kind") === "proposal" && row.get("subject") === subj)) {
    console.error(`refused: ${subj} is not a proposal in this box`);
    return REFUSED;
  }
  const no = declined(box, r.rows);
  if (no.has(subj)) {
    console.error(`refused: you declined ${subj} at row ${no.get(subj)!.get("n")}`);
    return REFUSED;
  }
  const drifted = drift(box, r.rows, config(box), true);
  if (drifted !== null) {
    console.error(`refused: ${drifted}`);
    return REFUSED;
  }
  const [key, why] = readKey(config(box).get("key") as string, box);
  if (key === null) {
    console.error(`refused: ${why}`);
    return REFUSED;
  }
  const prop = loads(fs.readFileSync(propFile(box, subj), "utf8")) as JMap;
  if (subjectOf(prop) !== subj) {
    console.error("refused: the proposal's bytes changed since it was proposed");
    return REFUSED;
  }
  const asked = proposedUnder(r.rows, subj); // the question this is the answer to
  if (asked === null) {
    console.error(`refused: the record names no question ${subj} was made under`);
    return REFUSED;
  }
  pinFirst(box, r.rows, config(box), ts, true);
  append(box, ts, "seal", "human", obj(["subject", subj], ["bite_key", asked], ["proof", proof(key, subj, "seal", asked)]));
  const out = path.join(box, "written", prop.get("path") as string);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, prop.get("data") as string, "utf8");
  console.log(`sealed ${subj}; written to ${path.relative(box, out)}`);
  return ALIVE;
}

function decline(box: string, subj: string, ts: string): number {
  const r = read(path.join(box, "record.jsonl"));
  if (refusedBreaks(r)) return REFUSED;
  if (!r.rows.some((row) => row.get("kind") === "proposal" && row.get("subject") === subj)) {
    console.error(`refused: ${subj} is not a proposal in this box`);
    return REFUSED;
  }
  for (const [done, said] of [[sealed(box, r.rows), "sealed"], [declined(box, r.rows), "declined"]] as const) {
    if (done.has(subj)) {
      console.error(`refused: you ${said} ${subj} at row ${done.get(subj)!.get("n")}`);
      return REFUSED;
    }
  }
  let why = drift(box, r.rows, config(box), true);
  let how: JMap | null = null;
  if (why === null) [how, why] = proves(box, subj, "decline");
  if (how === null) {
    console.error(`refused: ${why}`);
    return REFUSED;
  }
  pinFirst(box, r.rows, config(box), ts, true);
  append(box, ts, "decline", "human", new Map([["subject", subj] as [string, J], ...how]));
  console.log(`declined ${subj}; it won't be offered again`);
  return ALIVE;
}

function verify(box: string): number {
  const r = read(path.join(box, "record.jsonl"));
  if (r.breaks.length) {
    console.log(r.breaks.join("\n"));
    return REFUSED;
  }
  const good = sealed(box, r.rows);
  const forged = r.rows.filter((row) => row.get("kind") === "seal" && !good.has(row.get("subject") as string)).map((row) => String(row.get("n")));
  const no = declined(box, r.rows);
  const nos = r.rows.filter((row) => row.get("kind") === "decline" && !no.has(row.get("subject") as string)).map((row) => String(row.get("n")));
  const drifted: [string, string][] = [];
  for (const [subj, row] of good) {
    const [prop, , found] = standing(box, r.rows, subj, row);
    let why = found;
    if (why === null && (prop!.get("bite_key") ?? null) !== proposedUnder(r.rows, subj)) why = "names another question than the record";
    if (why !== null) drifted.push([subj, why]);
  }
  const unpinned = drift(box, r.rows, config(box), true);
  if (unpinned !== null) console.log(`the chain holds; but ${unpinned}`);
  for (const [subj, why] of drifted) console.log(`the chain holds; ${subj} is sealed, but its proposal file ${why}`);
  if (forged.length) console.log(`the chain holds; seal rows [${forged.join(", ")}] don't prove under your key`);
  if (nos.length) console.log(`the chain holds; decline rows [${nos.join(", ")}] don't prove under your key`);
  if (forged.length || nos.length || drifted.length || unpinned !== null) return ESCALATE;
  console.log(`the chain holds: ${r.rows.length} rows, ${good.size} sealed`);
  return ALIVE;
}

function out(box: string, ts: string): number {
  const r = read(path.join(box, "record.jsonl"));
  if (refusedBreaks(r)) return REFUSED;
  const good = sealed(box, r.rows);
  // what they declined is not offered again (CONST-V-10), and what waits is
  // counted once (CONST-V-11)
  const owed = [...waiting(box, r.rows).keys()];
  const tip = r.rows.length ? r.rows[r.rows.length - 1].get("hash")! : T.GENESIS;
  append(box, ts, "out", "kernel", obj(["waiting", BigInt(owed.length)], ["tip", tip]));
  for (const s of owed) console.log(`waiting on your seal: ${s}`);
  console.log(`${r.rows.length + 1} rows; ${good.size} sealed; ${owed.length} waiting`);
  return owed.length ? ESCALATE : ALIVE;
}

// ── the vectors: every case, answered, for compare.py ──────────────────────
function vectors(casesFile: string, resultsFile: string): number {
  const doc = loads(fs.readFileSync(casesFile, "utf8")) as JMap;
  const c = doc.get("cases") as JMap;
  const list = (k: string) => c.get(k) as JMap[];
  const res: JMap = new Map();
  res.set("canon", list("canon").map((o) => {
    const s = canon(o.get("in")!);
    return obj(["canon", s], ["sha256", h256(s)]);
  }));
  res.set("words", list("words").map((o) => {
    const t = o.get("text") as string;
    return obj(["words", words(t)], ["bite_key", biteKey(t)]);
  }));
  const hm = c.get("hmac") as JMap;
  res.set(
    "hmac",
    obj(
      ["rfc4231", (hm.get("rfc4231") as JMap[]).map((m) => obj(["mac", hmac(Buffer.from(m.get("key") as string, "hex"), Buffer.from(m.get("msg") as string, "hex"))]))],
      ["seal", (hm.get("seal") as JMap[]).map((m) => obj(["proof", proof(Buffer.from(m.get("key") as string, "hex"), m.get("subject") as string, "seal", (m.get("asked") as string | undefined) ?? null)]))],
    ),
  );
  res.set("html", list("html").map((o) => obj(["out", htmlText(o.get("in") as string)])));
  res.set("holds", list("holds").map((o) => obj(["out", holds(o.get("w") as string, new Set(o.get("toks") as string[]))])));
  res.set("echo", list("echo").map((o) => obj(["out", echo(o.get("bite") as string, o.get("text") as string)])));
  const piles: Chunk[][] = [];
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "kernel-vectors-"));
  try {
    list("chunks").forEach((o, n) => {
      const root = path.join(tmp, "pile" + n);
      fs.mkdirSync(root, { recursive: true });
      for (const f of o.get("pile") as JMap[]) {
        const p = path.join(root, ...(f.get("parts") as string[]));
        fs.mkdirSync(path.dirname(p), { recursive: true });
        if (f.has("b64")) fs.writeFileSync(p, Buffer.from(f.get("b64") as string, "base64"));
        else fs.writeFileSync(p, (f.get("repeat") as string).repeat(Number(f.get("n") as bigint)) + (f.get("then") as string), "utf8");
      }
      piles.push(chunks(root));
    });
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
  res.set("chunks", piles.map((ch) => obj(["chunks", ch.map(chunkJson)])));
  // a case's words list, as the vectors hold it ({} when it has none)
  const aliasOf = (o: JMap): Alias =>
    new Map([...((o.get("alias") as JMap | undefined) ?? new Map())].map(([w, ts]) => [w, ts as string[]]));
  res.set("rank", list("rank").map((o) => obj(["ids", rank(piles[Number(o.get("pile") as bigint)], o.get("bite") as string, aliasOf(o)).map((x) => x.id)])));
  res.set("newest", list("newest").map((o) => obj(["newest", newest(o.get("text") as string)])));
  res.set("stem", list("stem").map((o) => obj(["stem", stem(o.get("w") as string)])));
  res.set(
    "wordlist",
    list("wordlist").map((o) => {
      const [alias, why] = parseWords(o.get("text") as string);
      return obj(["alias", new Map([...alias].map(([w, ts]) => [w, ts as J[]]))], ["why", why]);
    }),
  );
  res.set(
    "look",
    list("look").map((o) => {
      const pile = piles[Number(o.get("pile") as bigint)];
      const served = (o.get("served") as bigint[]).map((at) => pile[Number(at)]);
      return obj(["look", look(pile, o.get("bite") as string, served, aliasOf(o))]);
    }),
  );
  res.set(
    "door",
    list("door").map((o) => {
      let prop: J | undefined;
      try {
        prop = loads(o.get("line") as string);
      } catch {
        prop = undefined;
      }
      return obj(["why", door(prop, new Set(o.get("served") as string[]))]);
    }),
  );
  res.set("subject", list("subject").map((o) => obj(["subject", subjectOf(o.get("prop") as JMap)])));
  fs.writeFileSync(resultsFile, canon(res) + "\n");
  return ALIVE;
}

/** kernel.py's relist: their words list, named after the box was made. The
 *  row first, then the settings; the list it replaced is the one the record
 *  last read through, and the same file edited since is a new list. */
function relist(box: string, wl: string, ts: string): number {
  const [al, sha, why] = readWords(wl, box);
  if (why !== null) {
    console.error(`refused: ${why}`);
    return REFUSED;
  }
  const r = read(path.join(box, "record.jsonl"));
  if (r.breaks.length) {
    console.error("refused: the record doesn't verify; nothing was changed");
    return REFUSED;
  }
  const cfg = config(box);
  const was = cfg.get("words");
  const named = r.rows.map((row) => row.get("words_sha256")).filter((s): s is string => typeof s === "string" && s !== "");
  const here = resolved(wl);
  const same = was === here;
  if (same && (!named.length || named[named.length - 1] === sha)) {
    console.log(`ready: this box already reads ${was}`);
    return ALIVE;
  }
  const before = named.length ? named[named.length - 1] : typeof was === "string" ? readWords(was, box)[1] : "";
  const row = append(box, ts, "words", "kernel", obj(["words_sha256", sha], ["was_sha256", before]));
  if (!same) {
    cfg.set("words", here);
    const next = path.join(box, "kernel.json.new");
    fs.writeFileSync(next, dumpsDefault(cfg, true) + "\n");
    fs.renameSync(next, path.join(box, "kernel.json"));
  }
  const how = same ? "as it is now, edited since it was last read" : "from now on";
  console.log(`ready: this box reads ${wl} ${how} (${al!.size} words), row ${row.get("n")} ${(row.get("hash") as string).slice(0, 16)}`);
  return ALIVE;
}

// ── the command line ───────────────────────────────────────────────────────
const now = () => new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
const USAGE =
  "kernel.py: answers questions from your own files. Python 3.9+, stdlib only.\n" +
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

function main(argv: string[]): number {
  loadTables(process.env.KERNEL_TABLES ?? path.join(__dirname, "..", "..", "..", "vectors", "kernel_tables.json"));
  VERSION = sha256(fs.readFileSync(__filename));
  if (argv[0] === "vectors") {
    if (argv.length !== 3) {
      console.error("vectors CASES.json RESULTS.json");
      return REFUSED;
    }
    return vectors(argv[1], argv[2]);
  }
  const verb = argv[0] ?? "";
  const opts = new Map<string, string>();
  const args: string[] = [];
  const froms: string[] = [];
  for (let i = 1; i < argv.length; i++) {
    if (["--box", "--pile", "--key", "--file", "--now", "--words"].includes(argv[i])) opts.set(argv[i], argv[++i] ?? "");
    else if (argv[i] === "--from") froms.push(argv[++i] ?? "");
    else args.push(argv[i]);
  }
  if (!opts.get("--box")) {
    console.error(USAGE);
    return REFUSED;
  }
  const box = opts.get("--box")!;
  const ts = opts.get("--now") || now();
  if (
    verb === "init" &&
    (opts.get("--pile") || froms.length) &&
    !froms.includes("") &&
    (!opts.has("--pile") || opts.get("--pile")) &&
    opts.get("--key") &&
    !args.length
  )
    return init(box, opts.get("--pile") || null, opts.get("--key")!, ts, opts.get("--words") || null, froms);
  if (!fs.existsSync(path.join(box, "kernel.json"))) {
    console.error("refused: not a kernel box; init first");
    return REFUSED;
  }
  if (verb === "move" && !args.length && !froms.includes("") && (!opts.has("--pile") || opts.get("--pile")))
    return move(box, opts.get("--pile") || null, froms, ts);
  if (froms.length) {
    // a source is named when the box is made, or moved, only
    console.error(USAGE);
    return REFUSED;
  }
  if (verb === "words" && opts.get("--words") && !args.length) return relist(box, opts.get("--words")!, ts);
  if (verb === "bite" && args.length === 1) return bite(box, args[0], ts);
  if (verb === "propose" && opts.get("--file") && !args.length)
    return propose(box, splitlines(UTF8.decode(fs.readFileSync(opts.get("--file")!))), ts);
  if (verb === "seal" && args.length === 1 && args[0].startsWith("proposal:")) return seal(box, args[0], ts);
  if (verb === "decline" && args.length === 1 && args[0].startsWith("proposal:")) return decline(box, args[0], ts);
  if (verb === "verify" && !args.length) return verify(box);
  if (verb === "out" && !args.length) return out(box, ts);
  console.error(USAGE);
  return REFUSED;
}

process.exitCode = main(process.argv.slice(2));
