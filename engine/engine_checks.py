#!/usr/bin/env python3
"""engine_checks.py: the exact logic of the account engine on Grok Bot (see CONTRACTS.md).

Stateless: JSON in (file paths or JSON text), JSON out on stdout. Python 3.9+, standard library only, no keys.
The only network use is `check`, which fetches public http(s) pages to confirm that quotes are on them.

Commands (each is also a function of the same name when imported):
  next          the conductor's brain: which Steps rows to create and which code steps to run now
  check         exact shape of a bot answer, then every url fetched and every quote found on its page
  dedupe        find answers -> Candidates rows (one per registrable domain)
  hash          salted sha256 of a domain (salt from ENGINE_SALT; the salt is never printed)
  relationship  {"skip": bool}: is the domain's salted hash in brief.exclusions.domain_hashes?
  verdict       drop, hold, pursue, watch (in that order) with a one-sentence reason and the Companies row
  listcheck     is the person already active under another brief? (count only) and the People row
  export        Companies (pursue, watch) and their People in Kunj's column names
  selftest      quick built-in checks, no network

Code steps read the same tab files the conductor saved for `next` (brief.json, steps.json, people.json,
companies.json), so every command in next's "run" list can be run as it is.
Exit code 0 unless an input itself is unreadable (then 2, with {"error": ...}).
push, pull and push-export (Kunj's DEMO database at SUPABASE_URL): 1 when any row failed, 2 when SUPABASE_URL or
SUPABASE_ENGINE_KEY is missing. The key is read from the environment only and never printed.
"""
import argparse
import concurrent.futures
import csv
import datetime
import email.utils
import functools
import hashlib
import html.parser
import http.client
import ipaddress
import json
import os
import re
import shlex
import socket
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zlib

VERSION = "1.0 (18 Dec 2026)"
ENGINE_CMD = os.environ.get("ENGINE_CMD", "python3 engine_checks.py")
DEFAULT_FIELDS = os.environ.get("ENGINE_FIELDS", "")  # unused: export follows Kunj's agreed format
STALE_CLAIM_MIN = 20
TIMEOUT = 20
MAX_BYTES = 2 * 1024 * 1024
QUOTE_MAX = 300
QUOTE_MIN = 8
SNIPPET_MAX = 300
NOTE_MAX = 300
FACT_FRESH_DAYS = 180
DEFAULT_FRESH_DAYS = 180
UA = "Mozilla/5.0 (compatible; engine-checks/1.0; quote checker)"
ALLOW_LOCAL = False  # tests only (or env ENGINE_ALLOW_LOCAL=1): lets check() fetch 127.0.0.1

BOT_TYPES = ("plan", "find", "resolve", "gate", "need", "redteam", "people", "profile", "fact", "note")
CODE_TYPES = ("dedupe", "relationship", "check", "verdict", "listcheck", "export")
COMPANY_CHECKED = ("resolve", "gate", "need")
DEFAULT_LIMITS = {"queries": 12, "candidates_per_query": 8, "candidates": 30, "pursue": 10, "people_per_firm": 2}
SELLER_DOMAINS = {"lyzr.ai", "lyzr-ai.com", "lyzr.app"}

TWO_LEVEL = set("""
co.uk org.uk ac.uk gov.uk ltd.uk plc.uk me.uk net.uk sch.uk nhs.uk police.uk com.au net.au org.au edu.au gov.au
asn.au id.au co.nz org.nz net.nz govt.nz co.in net.in org.in firm.in gen.in ind.in ac.in gov.in co.jp ne.jp or.jp
ac.jp go.jp co.za org.za gov.za com.sg edu.sg gov.sg org.sg net.sg com.hk org.hk gov.hk edu.hk com.br net.br org.br
gov.br com.mx org.mx gob.mx com.cn net.cn org.cn gov.cn co.kr or.kr go.kr com.tr org.tr gov.tr com.my org.my gov.my
com.ph gov.ph com.pk co.id or.id go.id com.ar gob.ar com.co gov.co com.sa gov.sa co.il org.il gov.il com.tw org.tw
gov.tw com.vn gov.vn com.ng gov.ng co.ke or.ke com.eg gov.eg co.th or.th go.th com.pe gob.pe com.uy com.ec com.qa
gov.qa com.kw com.bh com.om ac.ae gov.ae co.ae com.lb com.jo com.cy com.mt com.gr co.at or.at gv.at com.pl co.hu
com.ua com.bm co.gg co.je co.im com.es com.pt
""".split())

NON_FIRMS = set("""
reuters.com bloomberg.com ft.com wsj.com nytimes.com washingtonpost.com theguardian.com bbc.co.uk bbc.com cnbc.com
cnn.com forbes.com fortune.com businessinsider.com insider.com techcrunch.com venturebeat.com theverge.com wired.com
zdnet.com computerweekly.com cio.com techtarget.com informationweek.com axios.com apnews.com economist.com
marketwatch.com barrons.com yahoo.com msn.com seekingalpha.com morningstar.com cityam.com thetimes.co.uk
telegraph.co.uk independent.co.uk standard.co.uk sky.com euronews.com businesswire.com prnewswire.com
globenewswire.com prweb.com accessnewswire.com einpresswire.com newswire.com issuewire.com openpr.com
insurancejournal.com insurancebusinessmag.com insurancetimes.co.uk insuranceage.co.uk theinsurer.com
insuranceinsider.com artemis.bm reinsurancene.ws carriermanagement.com propertycasualty360.com law.com law360.com
legalfutures.co.uk legalcheek.com accountingtoday.com accountancyage.com cfo.com ciodive.com hrdive.com
hrexecutive.com americanbanker.com finextra.com fintechfutures.com investmentnews.com citywire.com pionline.com
consultancy.uk consulting.us linkedin.com twitter.com x.com facebook.com instagram.com youtube.com youtu.be tiktok.com
reddit.com medium.com substack.com quora.com github.com gitlab.com wikipedia.org wikimedia.org wikidata.org google.com
bing.com duckduckgo.com crunchbase.com zoominfo.com pitchbook.com owler.com craft.co dnb.com rocketreach.co apollo.io
lusha.com signalhire.com cbinsights.com tracxn.com glassdoor.com glassdoor.co.uk indeed.com indeed.co.uk
ziprecruiter.com monster.com reed.co.uk totaljobs.com cv-library.co.uk simplyhired.com careerbuilder.com builtin.com
wellfound.com angel.co myworkdayjobs.com workday.com greenhouse.io lever.co smartrecruiters.com ashbyhq.com
workable.com bamboohr.com icims.com taleo.net successfactors.com jobvite.com breezy.hr recruitee.com teamtailor.com
""".split())


# ---------------------------------------------------------------- small helpers

class InputError(Exception):
    """An input that cannot be read at all (exit code 2)."""


def _as_obj(v):
    """A JSON cell (dict, list or JSON text) -> value, or None when it is not JSON.
    Code fences and prose around one JSON object are tolerated."""
    if isinstance(v, (dict, list)):
        return v
    if not isinstance(v, str):
        return None
    s = v.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[A-Za-z0-9_-]*\s*", "", s)
        s = re.sub(r"\s*```\s*$", "", s)
    if not s:
        return None
    try:
        return json.loads(s)
    except ValueError:
        pass
    for opener in "{[":
        i = s.find(opener)
        if i >= 0:
            try:
                return json.JSONDecoder().raw_decode(s[i:])[0]
            except ValueError:
                continue
    return None


def _int(v, default=0):
    if isinstance(v, bool):
        return default
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        return int(v) if v == v else default
    if isinstance(v, str):
        s = v.strip().replace(",", "").replace("_", "")
        if re.fullmatch(r"-?\d+(\.0+)?", s):
            return int(float(s))
    return default


def _s(v):
    return v.strip() if isinstance(v, str) else ("" if v is None else str(v))


def _date(s):
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s.strip()):
        return None
    try:
        return datetime.date.fromisoformat(s.strip())
    except ValueError:
        return None


def _today(today=None):
    if isinstance(today, datetime.date):
        return today
    return _date(today) if today else datetime.date.today()


def _human_date(s):
    d = _date(s)
    return "{} {} {}".format(d.day, d.strftime("%b"), d.year) if d else (s or "")


def _parse_ts(s):
    if isinstance(s, datetime.datetime):
        return s if s.tzinfo else s.astimezone()
    if not isinstance(s, str) or not s.strip():
        return None
    t = s.strip().replace(" ", "T", 1)
    if t.endswith("Z") or t.endswith("z"):
        t = t[:-1] + "+00:00"
    t = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", t)
    try:
        d = datetime.datetime.fromisoformat(t)
    except ValueError:
        return None
    return d if d.tzinfo else d.astimezone()


def _now(now=None):
    d = _parse_ts(now) if now else None
    return d or datetime.datetime.now(datetime.timezone.utc).astimezone()


def _iso(d):
    return d.isoformat(timespec="seconds")


def _uniq(xs):
    out = []
    for x in xs:
        if x and x not in out:
            out.append(x)
    return out


def _dump(v):
    return json.dumps(v, ensure_ascii=False)


# ---------------------------------------------------------------- briefs and tabs

_BRIEF_JSON = ("kinds", "regions", "held_industries", "decision_maker_titles", "user_titles", "signals", "gates",
               "needs", "exclusions", "limits")
_BRIEF_LISTS = ("kinds", "regions", "held_industries", "decision_maker_titles", "user_titles", "signals", "gates",
                "needs")


def norm_brief(b, brief_id=None):
    """The brief as a dict with JSON-text cells parsed and limits filled in (a Brief tab row works too)."""
    if isinstance(b, str):
        b = _as_obj(b)
    if isinstance(b, list):
        rows = [r for r in b if isinstance(r, dict)]
        if brief_id:
            rows = [r for r in rows if _s(r.get("brief_id")) == brief_id] or rows
        b = rows[0] if rows else {}
    if not isinstance(b, dict):
        b = {}
    if b.get("_normal"):
        return b
    out = dict(b)
    for k in _BRIEF_JSON:
        v = out.get(k)
        if isinstance(v, str):
            p = _as_obj(v)
            if p is not None:
                out[k] = p
            elif k in ("regions", "held_industries", "decision_maker_titles", "user_titles"):
                out[k] = [x.strip() for x in v.split(",") if x.strip()]
    for k in _BRIEF_LISTS:
        if not isinstance(out.get(k), list):
            out[k] = []
    out["size_min"] = _int(out.get("size_min"), 0)
    out["size_max"] = _int(out.get("size_max"), 0)
    lim = dict(DEFAULT_LIMITS)
    if isinstance(out.get("limits"), dict):
        for k, v in out["limits"].items():
            lim[k] = _int(v, lim.get(k, 0))
    out["limits"] = lim
    if not isinstance(out.get("exclusions"), dict):
        out["exclusions"] = {}
    out["demo_mode"] = _s(out.get("demo_mode") or "no").lower()
    out["brief_id"] = _s(out.get("brief_id"))
    out["_normal"] = True
    return out


def _clean_brief(b):
    return {k: v for k, v in b.items() if k != "_normal"}


def _rows(v):
    """A tab as a list of row dicts. Takes a list of dicts, {"rows": [...]}, or sheet values (header row first)."""
    if isinstance(v, str):
        v = _as_obj(v)
    if isinstance(v, dict):
        for k in ("rows", "values", "items", "data", "steps", "companies", "people"):
            if isinstance(v.get(k), list):
                v = v[k]
                break
        else:
            return [v] if v else []
    if not isinstance(v, list):
        return []
    if v and isinstance(v[0], list):
        head = [_s(h) for h in v[0]]
        return [{head[i]: (r[i] if i < len(r) else "") for i in range(len(head))} for r in v[1:] if isinstance(r, list)]
    return [r for r in v if isinstance(r, dict)]


def load_arg(a, what, required=True):
    """A CLI argument: a file path, '-' for stdin, or JSON text. Missing optional files read as empty."""
    if a is None:
        if required:
            raise InputError("{}: missing".format(what))
        return None
    if a == "-":
        s = sys.stdin.read()
    elif os.path.isfile(a):
        try:
            with open(a, encoding="utf-8-sig") as fh:
                s = fh.read()
        except OSError as e:
            raise InputError("{}: cannot read the file ({})".format(what, e.__class__.__name__))
    else:
        looks_like_path = a.strip().endswith(".json") and not a.strip().startswith(("{", "["))
        if looks_like_path:
            if required:
                raise InputError("{}: no such file".format(what))
            return None
        s = a
    if not s.strip():
        return None
    v = _as_obj(s)
    if v is None:
        raise InputError("{}: not readable as JSON (give a file path or JSON text)".format(what))
    return v


# ---------------------------------------------------------------- domains and text

def norm_domain(d):
    """'https://www.Careers.Acme.co.uk/jobs' -> 'acme.co.uk' (lower-case, no www, registrable domain)."""
    if not isinstance(d, str):
        return ""
    s = d.strip().lower()
    if not s:
        return ""
    if "://" not in s:
        s = "http://" + s
    try:
        host = urllib.parse.urlsplit(s).hostname or ""
    except ValueError:
        return ""
    host = host.strip(".")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    if not re.fullmatch(r"[a-z0-9.-]+", host) or "." not in host or re.fullmatch(r"[0-9.]+", host):
        return ""
    labels = [x for x in host.split(".") if x]
    if labels and labels[0] == "www":
        labels = labels[1:]
    if len(labels) < 2:
        return ""
    if len(labels) >= 3 and ".".join(labels[-2:]) in TWO_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


_Q1 = {ord(c): "'" for c in "‘’‚‛′ʼ´`"}
_Q2 = {ord(c): '"' for c in "“”„‟″«»"}
_DASH = {ord(c): "-" for c in "‐‑‒–—―−⁃﹘﹣－"}
_ZW = {ord(c): None for c in "​‌‍⁠﻿­"}


def norm_text(s):
    """Case, whitespace, curly quotes and dashes normalised (plus NFKC and zero-width characters)."""
    s = unicodedata.normalize("NFKC", s or "")
    s = s.translate(_ZW).translate(_Q1).translate(_Q2).translate(_DASH).casefold()
    return re.sub(r"\s+", " ", s).strip()


_MD_LINE = re.compile(r"^[ \t]*(?:>[ \t]*)*(?:#{1,6}[ \t]+|[-*+\u2022][ \t]+|\d{1,3}[.)][ \t]+)?", re.M)
_MD_LINK = re.compile(r"(!?)\[([^\]\n]*)\]\([^)\n]*\)")
_MD_ESC = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|>~])")


def _strip_md(s):
    """Markdown marks out: ## headings, | table pipes, ** and __, backticks, a leading > and list bullets.
    Also [link text](url) to its text, images out, backslash escapes and &amp;-style entities undone."""
    s = html.unescape(s or "")
    s = _MD_LINK.sub(lambda m: "" if m.group(1) else m.group(2), s)
    s = _MD_LINE.sub("", _MD_ESC.sub(r"\1", s))
    s = re.sub(r"#{2,}", " ", s)
    return s.replace("**", "").replace("__", "").replace("`", "").replace("|", " ")


@functools.lru_cache(maxsize=16)
def _page_norm(text, md):
    return norm_text(_strip_md(text) if md else text)


def _clean_quote(q, md=True):
    q = norm_text(_strip_md(q) if md else q)
    while True:
        before = q
        q = q.strip(" \"'")
        if q.startswith("..."):
            q = q[3:]
        if q.endswith("..."):
            q = q[:-3]
        q = q.strip()
        if q == before:
            return q


def quote_found(quote, text):
    """True when the quote's words are on the page: as written, or with Markdown marks taken out of both."""
    text = text or ""
    for md in (False, True):
        q = _clean_quote(quote, md)
        if q and q in _page_norm(text, md):
            return True
    return False


def _norm_name(n):
    n = unicodedata.normalize("NFKD", _s(n))
    n = "".join(ch for ch in n if not unicodedata.combining(ch))
    n = re.sub(r"\(\s*sample\s*\)", " ", n, flags=re.I).casefold()
    n = re.sub(r"[^\w\s]", " ", n)
    return re.sub(r"\s+", " ", n).strip()


_SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "iframe", "object", "canvas"}
_BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "tr", "td", "th", "table", "section", "article", "header",
               "footer", "nav", "aside", "main", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre", "figure",
               "figcaption", "dt", "dd", "dl", "form", "label", "option", "title", "hr", "address", "summary",
               "details", "caption", "button"}


class _Text(html.parser.HTMLParser):
    def __init__(self):
        html.parser.HTMLParser.__init__(self, convert_charrefs=True)
        self.parts, self.meta, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP_TAGS:
            self.skip += 1
            return
        if tag == "meta":
            a = {k: (v or "") for k, v in attrs}
            name = (a.get("name") or a.get("property") or "").lower()
            if name in ("description", "og:description", "twitter:description", "og:title") and a.get("content"):
                self.meta.append(a["content"])
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in _SKIP_TAGS:
            self.skip = max(0, self.skip - 1)
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_text(s):
    p = _Text()
    try:
        p.feed(s)
        p.close()
    except Exception:  # broken markup: keep what was read
        pass
    return "".join(p.parts) + "\n" + "\n".join(p.meta)


# ---------------------------------------------------------------- fetching public pages

_CACHE = {}


def _local_ok():
    return ALLOW_LOCAL or os.environ.get("ENGINE_ALLOW_LOCAL") == "1"


def _host_ok(host):
    """(ok, why). Public hosts only: every address the host resolves to must be global."""
    if _local_ok():
        return True, ""
    h = (host or "").strip("[]").lower().rstrip(".")
    if not h:
        return False, "refused: no host"
    if h == "localhost" or h.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")):
        return False, "refused: local host"
    try:
        infos = socket.getaddrinfo(h, None)
    except (socket.gaierror, UnicodeError, OSError):
        try:
            ipaddress.ip_address(h)
        except ValueError:
            if urllib.request.getproxies():
                return True, ""  # a proxy resolves names this computer cannot
            return False, "error: host not found"
        infos = [(None, None, None, None, (h, 0))]
    for info in infos:
        try:
            ip = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        except ValueError:
            return False, "refused: odd address"
        if getattr(ip, "ipv4_mapped", None):
            ip = ip.ipv4_mapped
        if ip.version == 4 and ip in ipaddress.ip_network("198.18.0.0/15"):
            continue  # an egress proxy's virtual addresses (Grok Bot): the proxy reaches the public host
        if (not ip.is_global or ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast
                or ip.is_reserved or ip.is_unspecified):
            return False, "refused: private address"
    return True, ""


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        p = urllib.parse.urlsplit(newurl)
        if p.scheme not in ("http", "https"):
            raise urllib.error.URLError("refused: redirect to " + (p.scheme or "nothing"))
        ok, why = _host_ok(p.hostname)
        if not ok:
            raise urllib.error.URLError(why)
        return urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, headers, newurl)


def _decode(raw, ctype):
    m = re.search(r"charset=([\w.-]+)", ctype or "", re.I)
    enc = m.group(1) if m else ""
    if not enc:
        m = re.search(rb"<meta[^>]+charset=[\"']?([\w.-]+)", raw[:4096], re.I)
        enc = m.group(1).decode("ascii", "ignore") if m else "utf-8"
    try:
        return raw.decode(enc, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def _retry_after(headers):
    """Seconds to wait before the one retry: Retry-After (seconds or a date), else 5; never more than 10."""
    v = _s(headers.get("Retry-After") if headers is not None else "")
    wait = 5.0
    if re.fullmatch(r"\d+(\.\d+)?", v):
        wait = float(v)
    elif v:
        try:
            when = email.utils.parsedate_to_datetime(v)
            wait = (when - datetime.datetime.now(when.tzinfo or datetime.timezone.utc)).total_seconds()
        except (TypeError, ValueError, IndexError, OverflowError):
            wait = 5.0
    return max(0.0, min(10.0, wait))


def _fetch_now(url):
    """{"status": int or text, "text": page text, "final_url": ...}. Never raises."""
    try:
        p = urllib.parse.urlsplit(url)
    except ValueError:
        return {"status": "refused: not a url", "text": ""}
    if p.scheme not in ("http", "https") or not p.hostname:
        return {"status": "refused: not a public http(s) url", "text": ""}
    if (p.hostname or "").lower().endswith("linkedin.com"):
        return {"status": "skipped: linkedin.com cannot be read", "text": ""}
    ok, why = _host_ok(p.hostname)
    if not ok:
        return {"status": why, "text": ""}
    opener = urllib.request.build_opener(_SafeRedirect())
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
        "Accept-Language": "en", "Accept-Encoding": "gzip, deflate"})
    for attempt in (1, 2):
        try:
            with opener.open(req, timeout=TIMEOUT) as r:
                status = getattr(r, "status", None) or r.getcode()
                raw = r.read(MAX_BYTES + 1)[:MAX_BYTES]
                ctype = r.headers.get("Content-Type", "") or ""
                cenc = (r.headers.get("Content-Encoding", "") or "").lower()
                final = r.geturl()
            break
        except urllib.error.HTTPError as e:
            code, wait = e.code, _retry_after(e.headers)
            try:
                e.close()
            except Exception:
                pass
            if code in (429, 503) and attempt == 1:
                time.sleep(wait)
                continue
            return {"status": code, "text": ""}
        except (urllib.error.URLError, socket.timeout, http.client.HTTPException, OSError, ValueError) as e:
            why = getattr(e, "reason", None) or e
            return {"status": "error: " + str(why)[:120], "text": ""}
    try:
        if "gzip" in cenc:
            raw = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(raw, MAX_BYTES)
        elif "deflate" in cenc:
            raw = zlib.decompressobj().decompress(raw, MAX_BYTES)
    except zlib.error:
        return {"status": "error: could not unpack the page", "text": ""}
    if "pdf" in ctype.lower() or raw[:5] == b"%PDF-":
        return {"status": status, "text": "", "note": "PDF"}
    s = _decode(raw, ctype)
    looks_html = "html" in ctype.lower() or re.search(r"<(html|body|p|div)\b", s[:5000], re.I)
    res = {"status": status, "text": html_to_text(s) if looks_html else s, "final_url": final}
    if looks_html and len(norm_text(res["text"])) < 100 and re.search(r"<script\b", s, re.I):
        res["note"] = "script-built page"
    return res


def fetch(url, cache_dir=None):
    if url in _CACHE:
        return _CACHE[url]
    path = None
    if cache_dir:
        path = os.path.join(cache_dir, hashlib.sha256(url.encode("utf-8")).hexdigest() + ".json")
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    res = json.load(fh)
                _CACHE[url] = res
                return res
            except (OSError, ValueError):
                pass
    res = _fetch_now(url)
    _CACHE[url] = res
    if path and isinstance(res.get("status"), int) and res["status"] not in (429, 503):
        try:
            os.makedirs(cache_dir, exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(dict(res, url=url), fh, ensure_ascii=False)
        except OSError:
            pass
    return res


# ---------------------------------------------------------------- answer shapes

STR, INT, BOOL, DATE = "str", "int", "bool", "date"
YNU = ("yes", "no", "unclear")
SHAPES = {
    "plan": {"queries": [{"query_id": STR, "finder": ("news", "web", "jobs", "list", "partners"), "kind": STR,
                          "signal": STR, "query": STR}]},
    "find": {"candidates": [{"name": STR, "domain": STR, "kind": STR, "url": STR, "date": DATE, "snippet": STR}]},
    "resolve": {"legal_name": STR, "domain": STR, "website": STR, "hq_country": STR,
                "staff": {"count": INT, "text": STR, "url": STR, "quote": STR}, "trading": YNU,
                "parent": {"name": STR, "url": STR}},
    "gate": {"kind_fit": YNU, "answers": [{"gate_id": STR, "answer": YNU, "url": STR, "quote": STR}]},
    "need": {"needs": [{"need_id": STR, "lit": BOOL, "url": STR, "quote": STR, "date": DATE}],
             "why_now": {"signal_id": STR, "fact": STR, "url": STR, "quote": STR, "date": DATE}},
    "redteam": {"holds": BOOL, "breaks": [{"claim": STR, "why": STR, "url": STR}]},
    "people": {"people": [{"name": STR, "title": STR, "kind": ("decision_maker", "user"), "linkedin_url": STR,
                           "location": STR, "source_url": STR, "sample": ("yes", "no")}]},
    "profile": {"still_in_role": YNU, "title_now": STR, "url": STR},
    "fact": {"fact": STR, "url": STR, "quote": STR, "date": DATE},
    "note": {"note": STR, "send_window": {"tz": STR, "days": STR, "hours": STR}},
}


OPTIONAL = {"parent": {"name": "", "url": ""}}  # older resolve answers have no parent


def _shape(v, sch, path, out):
    if isinstance(sch, dict):
        if not isinstance(v, dict):
            out.append("{}: must be an object".format(path))
            return
        for k in sch:
            if k not in v and k not in OPTIONAL:
                out.append("{}.{}: missing".format(path, k))
        for k in v:
            if k not in sch:
                out.append("{}.{}: extra key (not allowed)".format(path, k))
        for k, s in sch.items():
            if k in v:
                _shape(v[k], s, "{}.{}".format(path, k), out)
    elif isinstance(sch, list):
        if not isinstance(v, list):
            out.append("{}: must be a list".format(path))
            return
        for i, x in enumerate(v):
            _shape(x, sch[0], "{}[{}]".format(path, i), out)
    elif isinstance(sch, tuple):
        if not isinstance(v, str) or v.strip().lower() not in sch:
            out.append("{}: must be one of {}".format(path, ", ".join(sch)))
    elif sch == STR:
        if not isinstance(v, str):
            out.append("{}: must be text".format(path))
    elif sch == INT:
        if _int(v, -1) < 0:
            out.append("{}: must be a whole number (0 when unknown)".format(path))
    elif sch == BOOL:
        if not (isinstance(v, bool) or (isinstance(v, str) and v.strip().lower() in ("true", "false"))):
            out.append("{}: must be true or false".format(path))
    elif sch == DATE:
        if not isinstance(v, str) or (v.strip() and not _date(v)):
            out.append("{}: must be YYYY-MM-DD or \"\"".format(path))


def _normal(t, a):
    """A shape-valid answer with enums lower-cased, numbers and booleans as such, text stripped."""
    def walk(v, sch):
        if isinstance(sch, dict):
            return {k: walk(v[k] if k in v or k not in OPTIONAL else OPTIONAL[k], s) for k, s in sch.items()}
        if isinstance(sch, list):
            return [walk(x, sch[0]) for x in v]
        if isinstance(sch, tuple):
            return v.strip().lower()
        if sch == INT:
            return _int(v, 0)
        if sch == BOOL:
            return v if isinstance(v, bool) else v.strip().lower() == "true"
        return v.strip() if isinstance(v, str) else v
    return walk(a, SHAPES[t])


def _url_ok(u, bare_ok=False):
    if u == "":
        return True
    if bare_ok and "://" not in u and norm_domain(u):
        return True
    try:
        p = urllib.parse.urlsplit(u)
    except ValueError:
        return False
    return p.scheme in ("http", "https") and bool(p.netloc)


def _quote_problems(label, q, out):
    if not q:
        return
    if len(q) >= QUOTE_MAX:
        out.append("{}: quote is {} characters (must be under {})".format(label, len(q), QUOTE_MAX))
    inner = norm_text(q).strip(" .\"'")
    if "..." in inner:
        out.append("{}: quote has \"...\" inside it (copy the words exactly, no gaps)".format(label))
    if len(_clean_quote(q)) < QUOTE_MIN:
        out.append("{}: quote is too short to prove anything".format(label))


def _ids(items, key):
    return [_s(x.get(key)) for x in items if isinstance(x, dict)]


def validate(t, ans, brief=None, today=None, sid=None):
    """Shape and meaning problems of one bot answer, without the network. [] means fine."""
    b = norm_brief(brief or {})
    tag = sid or t
    if t not in SHAPES:
        return ["{}: unknown step type".format(tag)]
    if not isinstance(ans, dict):
        return ["{}: the answer is not one JSON object".format(tag)]
    out = []
    _shape(ans, SHAPES[t], tag, out)
    if out:
        return out
    a = _normal(t, ans)
    kinds = set(_ids(b["kinds"], "id"))
    sigs = set(_ids(b["signals"], "id"))
    if t == "plan":
        if not a["queries"]:
            out.append("{} queries: no queries".format(tag))
        seen = set()
        for i, q in enumerate(a["queries"]):
            lab = "{} queries[{}]".format(tag, i)
            if not q["query_id"]:
                out.append(lab + ": query_id is empty")
            elif q["query_id"] in seen:
                out.append("{}: query_id {} is used twice".format(lab, q["query_id"]))
            seen.add(q["query_id"])
            if kinds and q["kind"] not in kinds:
                out.append("{}: kind {!r} is not one of {}".format(lab, q["kind"], ", ".join(sorted(kinds))))
            if q["signal"] and sigs and q["signal"] not in sigs:
                out.append("{}: signal {!r} is not one of the brief's signals".format(lab, q["signal"]))
            if not q["query"]:
                out.append(lab + ": query is empty")
    elif t == "find":
        for i, c in enumerate(a["candidates"]):
            lab = "{} candidates[{}]".format(tag, i)
            if not norm_domain(c["domain"]):
                out.append(lab + ": domain is not a domain")
            if c["kind"] and kinds and c["kind"] not in kinds:
                out.append("{}: kind {!r} is not one of {}".format(lab, c["kind"], ", ".join(sorted(kinds))))
            if len(c["snippet"]) >= SNIPPET_MAX:
                out.append(lab + ": snippet must be under 300 characters")
            if not _url_ok(c["url"]):
                out.append(lab + ": url must start with http:// or https://")
    elif t == "resolve":
        st = a["staff"]
        if st["quote"] and not st["url"]:
            out.append(tag + " staff: quote has no url")
        if st["url"] and not st["quote"]:
            out.append(tag + " staff: url has no quote")
        _quote_problems(tag + " staff", st["quote"], out)
        for k, u in (("website", a["website"]), ("staff.url", st["url"]), ("parent.url", a["parent"]["url"])):
            if not _url_ok(u, bare_ok=(k == "website")):
                out.append("{} {}: must start with http:// or https://".format(tag, k))
    elif t == "gate":
        gates = _ids(b["gates"], "id")
        seen = []
        for i, x in enumerate(a["answers"]):
            lab = "{} {}".format(tag, x["gate_id"] or "answers[{}]".format(i))
            if gates and x["gate_id"] not in gates:
                out.append(lab + ": not one of the brief's gates")
            if x["gate_id"] in seen:
                out.append(lab + ": answered twice")
            seen.append(x["gate_id"])
            if x["quote"] and not x["url"]:
                out.append(lab + ": quote has no url")
            if not _url_ok(x["url"]):
                out.append(lab + ": url must start with http:// or https://")
            _quote_problems(lab, x["quote"], out)
        for g in gates:
            if g not in seen:
                out.append("{} {}: no answer (answer every gate)".format(tag, g))
    elif t == "need":
        needs = _ids(b["needs"], "id")
        seen = []
        for i, n in enumerate(a["needs"]):
            lab = "{} {}".format(tag, n["need_id"] or "needs[{}]".format(i))
            if needs and n["need_id"] not in needs:
                out.append(lab + ": not one of the brief's needs")
            if n["need_id"] in seen:
                out.append(lab + ": answered twice")
            seen.append(n["need_id"])
            if n["lit"] and not (n["url"] and n["quote"]):
                out.append(lab + ": lit needs a url and a quote")
            if n["quote"] and not n["url"]:
                out.append(lab + ": quote has no url")
            if not _url_ok(n["url"]):
                out.append(lab + ": url must start with http:// or https://")
            _quote_problems(lab, n["quote"], out)
        for n in needs:
            if n not in seen:
                out.append("{} {}: no answer (list every need, lit or not)".format(tag, n))
        w = a["why_now"]
        vals = [w["signal_id"], w["fact"], w["url"], w["quote"], w["date"]]
        if any(vals) and not all(vals):
            out.append(tag + " why_now: give signal_id, fact, url, quote and date, or leave all five \"\"")
        if w["signal_id"] and sigs and w["signal_id"] not in sigs:
            out.append(tag + " why_now: signal_id is not one of the brief's signals")
        if not _url_ok(w["url"]):
            out.append(tag + " why_now: url must start with http:// or https://")
        _quote_problems(tag + " why_now", w["quote"], out)
    elif t == "redteam":
        if not a["holds"] and not a["breaks"]:
            out.append(tag + " breaks: holds is false, so name at least one break")
    elif t == "people":
        demo = b["demo_mode"] == "yes"
        for i, p in enumerate(a["people"]):
            lab = "{} people[{}]".format(tag, i)
            if not p["name"]:
                out.append(lab + ": name is empty")
            if demo:
                if p["sample"] != "yes" or not re.search(r"\(sample\)\s*$", p["name"], re.I):
                    out.append(lab + ": demo mode: made-up people only, name ending \"(sample)\" and sample \"yes\"")
                if p["linkedin_url"] or p["source_url"]:
                    out.append(lab + ": demo mode: linkedin_url and source_url must be \"\"")
    elif t == "profile":
        if not _url_ok(a["url"]):
            out.append(tag + " url: must start with http:// or https://")
    elif t == "fact":
        vals = [a["fact"], a["url"], a["quote"], a["date"]]
        if any(vals) and not all(vals):
            out.append(tag + ": give fact, url, quote and date, or leave all four \"\"")
        d = _date(a["date"])
        if d:
            age = (_today(today) - d).days
            if age > FACT_FRESH_DAYS:
                out.append("{} date: {} is older than {} days".format(tag, a["date"], FACT_FRESH_DAYS))
            elif age < -1:
                out.append("{} date: {} is in the future".format(tag, a["date"]))
        _quote_problems(tag, a["quote"], out)
        if not _url_ok(a["url"]):
            out.append(tag + " url: must start with http:// or https://")
    elif t == "note":
        n, w = a["note"], a["send_window"]
        if not n:
            out.append(tag + " note: empty")
        elif len(n) > NOTE_MAX:
            out.append("{} note: {} characters (at most {})".format(tag, len(n), NOTE_MAX))
        if not re.fullmatch(r"(UTC|GMT|[A-Za-z_]+(/[A-Za-z0-9_+-]+){1,2})", w["tz"]):
            out.append(tag + " send_window.tz: an IANA time zone such as Europe/London")
        day = r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun)"
        if not re.fullmatch(r"{0}(\s*[-,]\s*{0})*".format(day), w["days"]):
            out.append(tag + " send_window.days: like Tue-Thu")
        if not re.fullmatch(r"\d{2}:\d{2}\s*-\s*\d{2}:\d{2}", w["hours"]):
            out.append(tag + " send_window.hours: like 09:00-11:00")
    return out


# ---------------------------------------------------------------- check: shapes, pages, quotes, dates

def _signal(b, sid):
    for s in b["signals"]:
        if isinstance(s, dict) and _s(s.get("id")) == sid:
            return s
    return None


def _freshness(b, w, today):
    """(fresh, problem) for a why_now object."""
    if not any(_s(w.get(k)) for k in ("signal_id", "fact", "url", "quote", "date")):
        return False, ""
    d = _date(_s(w.get("date")))
    s = _signal(b, _s(w.get("signal_id")))
    days = _int((s or {}).get("fresh_days"), DEFAULT_FRESH_DAYS) or DEFAULT_FRESH_DAYS
    if not d:
        return False, "why_now: no date"
    age = (_today(today) - d).days
    if age < -1:
        return False, "why_now: {} is in the future".format(w.get("date"))
    if age > days:
        return False, "why_now: {} is older than {} days (signal {})".format(w.get("date"), days, w.get("signal_id"))
    return True, ""


def _targets(t, a, sid):
    """(step type, label, ref, url, quote) for every url in a normalised answer."""
    out = []
    if t == "resolve":
        st = a["staff"]
        if st["url"]:
            out.append((t, sid + " staff", "staff", st["url"], st["quote"]))
        if a["website"]:
            w = a["website"] if "://" in a["website"] else "https://" + a["website"]
            out.append((t, sid + " website", "website", w, ""))
        if a["parent"]["url"]:
            out.append((t, sid + " parent", "parent", a["parent"]["url"], ""))
    elif t == "gate":
        for x in a["answers"]:
            if x["url"]:
                out.append((t, "{} {}".format(sid, x["gate_id"]), x["gate_id"], x["url"], x["quote"]))
    elif t == "need":
        for n in a["needs"]:
            if n["url"]:
                out.append((t, "{} {}".format(sid, n["need_id"]), n["need_id"], n["url"], n["quote"]))
        if a["why_now"]["url"]:
            out.append((t, sid + " why_now", "why_now", a["why_now"]["url"], a["why_now"]["quote"]))
    elif t == "redteam":
        for i, x in enumerate(a["breaks"]):
            if x["url"]:
                out.append((t, "{} break {}".format(sid, i + 1), "break{}".format(i + 1), x["url"], ""))
    elif t == "fact" and a["url"]:
        out.append((t, sid + " fact", "fact", a["url"], a["quote"]))
    elif t == "profile" and a["url"]:
        out.append((t, sid + " profile", "profile", a["url"], ""))
    return out


def _check_parts(parts, b, today, cache_dir=None, fetcher=None):
    """parts: [(type, step_id label, answer)]. The full check result."""
    problems, targets = [], []
    for t, sid, ans in parts:
        if ans is None:
            problems.append("{}: no answer to check".format(sid))
            continue
        p = validate(t, ans, b, today, sid)
        problems += p
        if p:
            continue
        a = _normal(t, ans)
        targets += _targets(t, a, sid)
        if t == "resolve" and a["staff"]["count"] > 0 and not a["staff"]["url"]:
            problems.append("{} staff: count {} has no url and quote (give the page, or count 0)".format(
                sid, a["staff"]["count"]))
        if t == "need":
            fresh, why = _freshness(b, a["why_now"], today)
            if why:
                problems.append("{} {}".format(sid, why))
    get = fetcher or (lambda u: fetch(u, cache_dir))
    urls = _uniq([x[3] for x in targets])
    res = {}
    if urls:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(urls))) as ex:
            for u, r in zip(urls, ex.map(get, urls)):
                res[u] = r
    fetched, items = [], []
    for t, lab, ref, url, quote in targets:
        r = res.get(url) or {"status": "error: not fetched", "text": ""}
        status, text = r.get("status"), r.get("text") or ""
        if quote:
            found = bool(text) and quote_found(quote, text)
            if not found:
                skipped = isinstance(status, str) and status.startswith("skipped")
                if status in (401, 403) or r.get("note") or skipped:
                    why = "page unreadable by code ({})".format(
                        r.get("note") or (status if skipped else "HTTP {}".format(status)))
                elif text:
                    why = "quote not found on its page"
                else:
                    why = "page could not be read ({})".format(status)
                problems.append("{}: {} ({})".format(lab, why, url))
        else:
            found = None
            bad = (isinstance(status, str) and not status.startswith("skipped")) or (
                isinstance(status, int) and (status >= 500 or status in (404, 410)))
            if bad:
                problems.append("{}: page did not load ({}: {})".format(lab, url, status))
        fetched.append({"url": url, "status": status, "quote_found": found})
        items.append({"step": t, "ref": ref, "url": url, "status": status, "quote_found": found})
    quoted = [i for i in items if i["quote_found"] is not None]
    return {"ok": not problems, "problems": problems, "fetched": fetched, "items": items,
            "quotes_found": sum(1 for i in quoted if i["quote_found"]), "quotes_total": len(quoted)}


# ---------------------------------------------------------------- the Steps tab

def _sid(t, subject, attempt=1):
    return "{}:{}{}".format(t, subject, ":retry" if attempt > 1 else "")


def _status(r):
    return _s(r.get("status")).lower() or "todo"


def _row_key(r):
    sid = _s(r.get("step_id"))
    t = _s(r.get("type")) or sid.split(":", 1)[0]
    attempt = 2 if sid.endswith(":retry") else 1
    if "subject" in r and r.get("subject") is not None:
        subject = _s(r.get("subject"))
    else:
        rest = sid.split(":", 1)[1] if ":" in sid else ""
        subject = rest[:-len(":retry")] if rest.endswith(":retry") else rest
    return t, subject, attempt


def _index(rows, brief_id):
    """{(type, subject): {attempt: row}} for one brief. A done row wins over a duplicate that is not done."""
    idx = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        bid = _s(r.get("brief_id"))
        if brief_id and bid and bid != brief_id:
            continue
        t, subject, attempt = _row_key(r)
        slot = idx.setdefault((t, subject), {})
        old = slot.get(attempt)
        if old is None or (_status(r) == "done" and _status(old) != "done"):
            slot[attempt] = r
    return idx


def _bot_status(idx, t, subject, b, today):
    """(state, answer, problems, row). state: absent, pending, ok, retry (first try failed) or dead."""
    rows = idx.get((t, subject)) or {}
    r1, r2 = rows.get(1), rows.get(2)
    cur = r2 if r2 is not None else r1
    if cur is None:
        return "absent", None, [], None
    st = _status(cur)
    if st in ("todo", "claimed"):
        return "pending", None, [], cur
    ans = _as_obj(cur.get("answer")) if st == "done" else None
    if st == "done":
        probs = validate(t, ans, b, today, _s(cur.get("step_id")) or _sid(t, subject))
        if not probs:
            return "ok", _normal(t, ans), [], cur
    else:
        probs = ["{}: the step was marked {}".format(_s(cur.get("step_id")) or _sid(t, subject), st)]
    return ("retry" if cur is r1 else "dead"), ans, probs, cur


_CODE_KEYS = {"dedupe": ("Candidates", "candidates"), "relationship": ("skip",), "check": ("ok",),
              "verdict": ("verdict",), "listcheck": ("ok",), "export": ("companies",)}


def _code_answer(idx, t, subject, attempt=1):
    r = (idx.get((t, subject)) or {}).get(attempt)
    if r is None or _status(r) != "done":
        return None
    a = _as_obj(r.get("answer"))
    if isinstance(a, dict) and isinstance(a.get("answer"), dict):
        a = a["answer"]  # an envelope written whole
    if isinstance(a, dict) and any(k in a for k in _CODE_KEYS.get(t, ())):
        return a
    return None


def _company_from_steps(rows, d, b, today=None):
    """The company's latest answers, as verdict needs them."""
    idx = rows if isinstance(rows, dict) else _index(rows, b["brief_id"])
    r1 = (idx.get(("resolve", d)) or {}).get(1)
    c = {"domain": d, "candidate": (_as_obj(r1.get("input")) or {}) if r1 else {}, "dead": []}
    for t in ("resolve", "gate", "need", "redteam"):
        st, ans, _, _ = _bot_status(idx, t, d, b, today)
        c[t] = ans if st == "ok" else None
        if st == "dead":
            c["dead"].append(t)
    c["relationship"] = _code_answer(idx, "relationship", d)
    c["check"] = _code_answer(idx, "check", d, 2) or _code_answer(idx, "check", d, 1)
    vrow = (idx.get(("verdict", d)) or {}).get(1)
    vin = (_as_obj(vrow.get("input")) or {}) if vrow else {}
    if _s(vin.get("step_zero")).lower() == "skip":
        c["step_zero"] = "skip"
    if _s(vin.get("duplicate_of")):
        c["duplicate_of"] = _s(vin.get("duplicate_of"))
    if _s(vin.get("owner_zero")).lower() == "skip":
        c["owner_zero"] = "skip"
    if not c["candidate"] and (vin.get("name") or vin.get("kind")):
        c["candidate"] = {"name": _s(vin.get("name")), "kind": _s(vin.get("kind"))}
    return c


# ---------------------------------------------------------------- dedupe

def _find_answers(finds, b):
    """[(query_id, kind, [candidates])] in query order, from Steps rows, find answers or one answer."""
    if isinstance(finds, dict):
        finds = [finds]
    rows = [x for x in (finds or []) if isinstance(x, dict)]
    if rows and any("step_id" in x or "type" in x for x in rows):
        idx = _index(rows, b["brief_id"])
        plan = None
        for k, v in idx.items():
            if k[0] == "plan":
                cur = v.get(2) or v.get(1)
                plan = _as_obj(cur.get("answer")) if cur else None
        order = [_s(q.get("query_id")) for q in (plan or {}).get("queries", []) if isinstance(q, dict)]
        kinds = {_s(q.get("query_id")): _s(q.get("kind")) for q in (plan or {}).get("queries", []) if isinstance(q, dict)}
        subjects = sorted({k[1] for k in idx if k[0] == "find"}, key=lambda s: (order.index(s) if s in order else 999, s))
        out = []
        for s in subjects:
            st, ans, _, _ = _bot_status(idx, "find", s, b, None)
            cur = (idx[("find", s)].get(2) or idx[("find", s)].get(1))
            a = ans if st == "ok" else (_as_obj(cur.get("answer")) if _status(cur) == "done" else None)
            if isinstance(a, dict) and isinstance(a.get("candidates"), list):
                out.append((s, kinds.get(s, ""), a["candidates"]))
        return out
    if rows and all("candidates" in x for x in rows):
        return [(_s(x.get("query_id")) or "q{:02d}".format(i + 1), "", x["candidates"]) for i, x in enumerate(rows)]
    return [("", "", rows)]


def dedupe(finds, limit=None, brief=None, seller=None):
    """Find answers -> Candidates rows: one per registrable domain, more hits first, then round robin across
    queries; first source kept; non-firms and the seller dropped; past the limit marked capped."""
    b = norm_brief(brief or {})
    limit = _int(limit, 0) or b["limits"]["candidates"]
    kinds = set(_ids(b["kinds"], "id"))
    sellers = set(SELLER_DOMAINS)
    for s in (seller, b.get("seller_domain"), (b.get("seller") or {}).get("domain") if isinstance(b.get("seller"), dict) else ""):
        if norm_domain(s or ""):
            sellers.add(norm_domain(s))
    lists = _find_answers(finds, b)
    order, seen, dropped, raw = [], {}, [], 0
    depth = max([len(x[2]) for x in lists] or [0])
    for i in range(depth):
        for qid, qkind, cands in lists:
            if i >= len(cands) or not isinstance(cands[i], dict):
                continue
            c = cands[i]
            raw += 1
            d = norm_domain(_s(c.get("domain")))
            if not d:
                dropped.append({"domain": _s(c.get("domain")), "why": "not a domain"})
                continue
            if d in seen:
                row = seen[d]
                row["hits"] += 1
                if qid and qid not in row["_q"]:
                    row["_q"].append(qid)
                continue
            if d in NON_FIRMS or d in sellers:
                if d not in [x["domain"] for x in dropped]:
                    dropped.append({"domain": d, "why": "the seller" if d in sellers else "not a firm (news, social, jobs or data site)"})
                continue
            kind = _s(c.get("kind"))
            if kinds and kind not in kinds:
                kind = qkind if qkind in kinds else (sorted(kinds)[0] if len(kinds) == 1 else kind)
            row = {"brief_id": b["brief_id"], "domain": d, "name": _s(c.get("name")) or d, "kind": kind,
                   "url": _s(c.get("url")), "date": _s(c.get("date")), "snippet": _s(c.get("snippet"))[:SNIPPET_MAX - 1],
                   "hits": 1, "_q": [qid] if qid else [], "_o": len(order)}
            seen[d] = row
            order.append(row)
    order.sort(key=lambda r: (-r["hits"], r["_o"]))
    now = _iso(_now())
    out = []
    for n, r in enumerate(order, 1):
        out.append({"brief_id": r["brief_id"], "domain": r["domain"], "name": r["name"], "kind": r["kind"],
                    "url": r["url"], "date": r["date"], "snippet": r["snippet"], "query_ids": _dump(r["_q"]),
                    "hits": r["hits"], "rank": n, "status": "queued" if n <= limit else "capped", "created_at": now})
    return {"Candidates": out, "dropped": dropped,
            "counts": {"found": raw, "unique": len(out), "dropped": len(dropped),
                       "queued": sum(1 for r in out if r["status"] == "queued"),
                       "capped": sum(1 for r in out if r["status"] == "capped")}}


# ---------------------------------------------------------------- relationship (salted hashes; never names)

def _salt(b=None):
    name = "ENGINE_SALT"
    if b and isinstance(b.get("exclusions"), dict) and _s(b["exclusions"].get("salt_name")):
        name = _s(b["exclusions"]["salt_name"])
    return os.environ.get(name, os.environ.get("ENGINE_SALT", ""))


def domain_hash(domain, salt=""):
    """sha256 of salt + the normalised domain, hex, lower case."""
    return hashlib.sha256((salt + norm_domain(domain)).encode("utf-8")).hexdigest()


def hash_domain(domain, salt=None):
    s = _salt() if salt is None else salt
    return {"domain": norm_domain(domain), "hash": domain_hash(domain, s), "salted": bool(s)}


def relationship(domain, brief):
    """{"skip": bool}: true when any of the domains (comma-separated) has its salted hash in the exclusions."""
    b = norm_brief(brief or {})
    hashes = {re.sub(r"^sha256:", "", _s(h).lower()) for h in (b["exclusions"].get("domain_hashes") or [])}
    doms = domain if isinstance(domain, list) else _s(domain).split(",")
    salt = _salt(b)
    skip = any(domain_hash(d, salt) in hashes for d in doms if norm_domain(d)) if hashes else False
    return {"skip": bool(skip)}


# ---------------------------------------------------------------- check (entry point)

def check(t, answer, brief=None, subject=None, cache_dir=None, today=None, fetcher=None):
    """Validate an answer's exact shape for type t, fetch every url, find every quote, test why_now dates.
    t may be "company" (the resolve, gate and need answers together). answer may be the Steps rows plus subject."""
    b = norm_brief(brief or {})
    rows = answer if isinstance(answer, list) else None
    if rows is not None:
        idx = _index(rows, b["brief_id"])
        def latest(tt):
            r = idx.get((tt, subject)) or {}
            cur = r.get(2) if r.get(2) is not None else r.get(1)
            return (_as_obj(cur.get("answer")) if cur is not None and _status(cur) == "done" else None,
                    _s(cur.get("step_id")) if cur is not None else _sid(tt, subject))
        if t == "company":
            parts = [(tt,) + tuple(reversed(latest(tt))) for tt in COMPANY_CHECKED]
        else:
            a, sid = latest(t)
            parts = [(t, sid, a)]
    elif t == "company":
        a = answer if isinstance(answer, dict) else {}
        parts = [(tt, _sid(tt, subject or a.get("domain", "")), a.get(tt)) for tt in COMPANY_CHECKED]
    else:
        parts = [(t, _sid(t, subject) if subject else t, answer)]
    if t != "company" and t not in SHAPES:
        return {"ok": False, "problems": ["{}: unknown step type".format(t)], "fetched": [], "items": [],
                "quotes_found": 0, "quotes_total": 0}
    return _check_parts(parts, b, today, cache_dir, fetcher)


# ---------------------------------------------------------------- verdict

FIT_CLAIMS = ("kind_fit", "gate:", "need:")


def _quote_ok(ck, step, ref):
    """True, False or None (not checked) for one quote, from the check answer (or the checker bot's ok)."""
    if not isinstance(ck, dict):
        return None
    items = ck.get("items")
    if isinstance(items, list) and items:
        for i in items:
            if isinstance(i, dict) and i.get("step") == step and i.get("ref") == ref:
                return i.get("quote_found")
        return None
    return bool(ck.get("ok")) if "ok" in ck else None


def _kind(b, kid):
    for k in b["kinds"]:
        if isinstance(k, dict) and _s(k.get("id")) == kid:
            return k
    return {"id": kid, "label": kid or "firm"}


def _singular(label):
    w = _s(label) or "Firm"
    return w[:-1] if w.endswith("s") and not w.endswith("ss") else w


def _need_label(b, nid):
    for n in b["needs"]:
        if isinstance(n, dict) and _s(n.get("id")) == nid:
            return _s(n.get("label")).split(":")[0].strip() or nid
    return nid


def _src(url):
    try:
        p = urllib.parse.urlsplit(url)
    except ValueError:
        return url
    host = (p.hostname or "").replace("www.", "", 1)
    seg = [x for x in (p.path or "").split("/") if x]
    return host + ("/" + seg[0] if seg else "")


def decide(c, b, today=None):
    """(verdict, reason, facts) by the CONTRACTS.md rules: drop, hold, pursue, watch, in that order."""
    R, G, N, T, ck = c.get("resolve"), c.get("gate"), c.get("need"), c.get("redteam"), c.get("check")
    rel = c.get("relationship") or {}
    cand = c.get("candidate") or {}
    d = c.get("domain") or ""
    kid = _s(cand.get("kind"))
    klab = _singular(_kind(b, kid).get("label") or kid)
    name = (R or {}).get("legal_name") or _s(cand.get("name")) or d
    staff = (R or {}).get("staff") or {}
    cnt = _int(staff.get("count"), 0)
    smin, smax = b["size_min"], b["size_max"]
    in_band = cnt > 0 and (not smin or cnt >= smin) and (not smax or cnt <= smax)
    staff_q = _quote_ok(ck, "resolve", "staff")
    sourced = cnt > 0 and bool(staff.get("url")) and bool(staff.get("quote")) and staff_q is True
    staff_txt = "{:,} staff ({})".format(cnt, _src(staff.get("url", ""))) if cnt else "staff unknown"
    breaks = [x for x in ((T or {}).get("breaks") or []) if isinstance(x, dict)]
    claims = [_s(x.get("claim")).lower() for x in breaks]
    f = {"sourced": sourced, "in_band": in_band, "lit": [], "why_now_ok": False}
    hashes = (b["exclusions"].get("domain_hashes") or [])
    extra = [x for x in (norm_domain(_s((R or {}).get("domain"))), norm_domain(_s((R or {}).get("website")))) if x]
    # drop
    if _s(c.get("step_zero")).lower() == "skip":
        return "drop", "step zero: skip", f
    if _s(c.get("owner_zero")).lower() == "skip":
        return "drop", "step zero: owner skip", f
    if _s(c.get("duplicate_of")):
        return "drop", "duplicate of {}".format(_s(c.get("duplicate_of"))), f
    if rel.get("skip") or (hashes and extra and relationship(",".join(extra), b)["skip"]):
        return "drop", "Existing Lyzr relationship.", f
    if R and R.get("trading") == "no":
        return "drop", "{} is no longer trading (resolve).".format(name), f
    if G and G.get("kind_fit") == "no":
        for g in b["gates"]:
            gid = _s(g.get("id")) if isinstance(g, dict) else ""
            if "held industr" in _s(g.get("question") if isinstance(g, dict) else "").lower():
                for a in G.get("answers") or []:
                    if a.get("gate_id") == gid and a.get("answer") in ("yes", "no") and a.get("answer") != _s(g.get("pass")).lower():
                        return "drop", "Main business is a held industry (gate {}).".format(gid), f
        return "drop", "Not a fit: kind fit no for {} (gate answers).".format(klab.lower()), f
    if sourced and not in_band:
        return "drop", "{} is outside the {:,} to {:,} staff band.".format(staff_txt, smin, smax), f
    # hold
    if c.get("dead"):
        return "hold", "Held: the {} step failed twice.".format(" and ".join(c["dead"])), f
    if R is None or G is None or N is None:
        missing = [k for k, v in (("resolve", R), ("gate", G), ("need", N)) if v is None]
        return "hold", "Held: no checked {} answer.".format(" or ".join(missing)), f
    if G.get("kind_fit") == "unclear":
        return "hold", "Held: kind of firm unclear (gate).", f
    if not sourced:
        why = "no count" if cnt <= 0 else ("no page and quote" if not (staff.get("url") and staff.get("quote"))
                                         else ("not checked" if staff_q is None else "quote not found on its page"))
        return "hold", "Held: staff count not sourced ({}).".format(why), f
    if ck is None:
        return "hold", "Held: the answers were not checked.", f
    bad = [i for i in (ck.get("items") or []) if isinstance(i, dict) and i.get("quote_found") is False]
    if bad:
        return "hold", "Held: a quote was not found on its page ({}).".format(bad[0].get("url", "")), f
    if not ck.get("items") and not ck.get("ok"):
        return "hold", "Held: the checks found problems ({}).".format("; ".join(map(_s, ck.get("problems") or []))[:160]), f
    fit_broken = [x for x in breaks if _s(x.get("claim")).lower().startswith(FIT_CLAIMS)]
    other_broken = [x for x in breaks if _s(x.get("claim")).lower() in ("staff", "trading")]
    if fit_broken or other_broken:
        x = (fit_broken or other_broken)[0]
        return "hold", "Held: the red team broke the {} claim ({}).".format(_s(x.get("claim")), _s(x.get("why"))[:120]), f
    if T is not None and T.get("holds") is False and not [x for x in claims if x == "why_now"]:
        return "hold", "Held: the red team says the case does not hold.", f
    # pursue
    lit = [n for n in N.get("needs") or [] if n.get("lit") and n.get("url") and n.get("quote")
           and _quote_ok(ck, "need", n.get("need_id")) is True]
    f["lit"] = [n["need_id"] for n in lit]
    w = N.get("why_now") or {}
    fresh, _ = _freshness(b, w, today)
    wn_ok = fresh and _quote_ok(ck, "need", "why_now") is True and "why_now" not in claims
    f["why_now_ok"] = wn_ok
    if G.get("kind_fit") == "yes" and in_band and sourced and lit and wn_ok:
        return "pursue", "{}, {}, {}; why now: {} ({}).".format(
            klab, staff_txt, _need_label(b, lit[0]["need_id"]).lower(), _s(w.get("fact")).rstrip("."),
            _human_date(w.get("date"))), f
    # watch
    if not lit:
        why = "no need lit with a quote found on its page"
    elif not any(_s(w.get(k)) for k in ("signal_id", "url", "date")):
        why = "no dated why-now"
    elif "why_now" in claims:
        why = "the red team broke the why-now"
    else:
        why = "the why-now ({}) is not fresh enough".format(_human_date(w.get("date")))
    return "watch", "{}, {}: fits, but {}.".format(klab, staff_txt, why), f


def company_row(c, v, reason, f, b, now=None):
    """The Companies tab row (record/COLUMNS.md)."""
    R, G, N, T, ck = (c.get(k) or {} for k in ("resolve", "gate", "need", "redteam", "check"))
    cand = c.get("candidate") or {}
    staff, parent, w = R.get("staff") or {}, R.get("parent") or {}, N.get("why_now") or {}
    rel = c.get("relationship")
    return {"domain": c.get("domain", ""), "name": _s(cand.get("name")) or R.get("legal_name", "") or c.get("domain", ""),
            "kind": _s(cand.get("kind")), "legal_name": R.get("legal_name", ""), "website": R.get("website", ""),
            "hq_country": R.get("hq_country", ""), "staff_count": _int(staff.get("count"), 0),
            "staff_text": staff.get("text", ""), "staff_url": staff.get("url", ""), "trading": R.get("trading", ""),
            "parent": _dump({"name": parent.get("name", ""), "url": parent.get("url", "")}),
            "kind_fit": G.get("kind_fit", ""), "gates": _dump(G.get("answers") or []),
            "needs": _dump(N.get("needs") or []), "why_now": w.get("fact", ""), "why_now_url": w.get("url", ""),
            "why_now_date": w.get("date", ""),
            "relationship": ("skip" if rel.get("skip") else "clear") if isinstance(rel, dict) else "",
            "quotes_found": _int(ck.get("quotes_found"), 0), "quotes_total": _int(ck.get("quotes_total"), 0),
            "redteam": _dump({"holds": T.get("holds"), "breaks": T.get("breaks") or []}) if T else "",
            "verdict": v, "reason": reason, "updated_at": _iso(_now(now))}


def verdict(company, brief, subject=None, today=None, now=None):
    """{"verdict", "reason", "Companies": [row]}. company: the company's answers, or the Steps rows plus subject."""
    b = norm_brief(brief or {})
    if isinstance(company, list):
        c = _company_from_steps(company, norm_domain(subject or "") or _s(subject), b, today)
    else:
        c = dict(company or {})
        c.setdefault("domain", norm_domain(subject or "") or _s(subject))
        for k in ("resolve", "gate", "need", "redteam"):
            a = _as_obj(c.get(k)) if isinstance(c.get(k), str) else c.get(k)
            c[k] = _normal(k, a) if isinstance(a, dict) and not validate(k, a, b, today) else None
        for k in ("relationship", "check", "candidate"):
            if isinstance(c.get(k), str):
                c[k] = _as_obj(c[k])
        c.setdefault("dead", [])
    v, reason, f = decide(c, b, today)
    return {"verdict": v, "reason": reason, "Companies": [company_row(c, v, reason, f, b, now)]}


# ---------------------------------------------------------------- people rows

EMAIL_STATUS = "not looked up (needs contact credits)"


def _person_from_steps(idx, pid, b, today=None):
    r1 = (idx.get(("profile", pid)) or {}).get(1)
    inp = (_as_obj(r1.get("input")) or {}) if r1 else {}
    info = {"person_id": pid, "domain": norm_domain(_s(inp.get("domain"))) or _s(inp.get("domain")),
            "person": inp.get("person") if isinstance(inp.get("person"), dict) else {}}
    for t in ("profile", "fact", "note"):
        st, ans, _, _ = _bot_status(idx, t, pid, b, today)
        info[t] = ans if st == "ok" else None
    return info


def person_row(bid, info, status, now=None):
    """The People tab row (record/COLUMNS.md)."""
    p, PR, F, NO = info.get("person") or {}, info.get("profile") or {}, info.get("fact") or {}, info.get("note") or {}
    sw = NO.get("send_window") or {}
    return {"person_id": info.get("person_id", ""), "brief_id": bid, "domain": info.get("domain", ""),
            "name": _s(p.get("name")), "title": _s(PR.get("title_now")) or _s(p.get("title")), "kind": _s(p.get("kind")),
            "linkedin_url": _s(p.get("linkedin_url")), "location": _s(p.get("location")), "tz": _s(sw.get("tz")),
            "still_in_role": _s(PR.get("still_in_role")), "fact": _s(F.get("fact")), "fact_url": _s(F.get("url")),
            "fact_date": _s(F.get("date")), "note": _s(NO.get("note")), "send_window": _dump(sw) if sw else "",
            "email": "", "email_status": EMAIL_STATUS, "sample": _s(p.get("sample")), "status": status,
            "updated_at": _iso(_now(now))}


# ---------------------------------------------------------------- next: the conductor's brain

DEFAULT_FILES = {"brief": "brief.json", "steps": "steps.json", "candidates": "candidates.json",
                 "companies": "companies.json", "people": "people.json"}


def _pstep(p):
    m = re.match(r"\s*([a-z_]+)[:\s]", _s(p))
    return m.group(1) if m else ""


SHARED_HOSTS = set("""
wixsite.com wix.com squarespace.com wordpress.com webflow.io github.io business.site godaddysites.com weebly.com
jimdosite.com linktr.ee carrd.co notion.site blogspot.com sharepoint.com hubspotpagebuilder.com myshopify.com
framer.website strikingly.com site123.me azurewebsites.net herokuapp.com netlify.app vercel.app pages.dev
""".split())
LEGAL_FORMS = {"limited": "ltd", "incorporated": "inc", "corporation": "corp", "l l c": "llc", "p l c": "plc",
               "l l p": "llp"}


def _legal_key(n):
    """A legal name with case, accents and punctuation ignored ("Limited" reads as "Ltd")."""
    n = unicodedata.normalize("NFKD", _s(n))
    n = "".join(ch for ch in n if not unicodedata.combining(ch)).casefold()
    n = " {} ".format(re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", n)).strip())
    for long_form, short in LEGAL_FORMS.items():
        n = n.replace(" {} ".format(long_form), " {} ".format(short))
    n = n.strip()
    return n if len(n) >= 3 else ""


def _dup_keys(d, R):
    """What makes two resolved companies one firm: the website's domain (where the bot landed, so after redirects;
    else the resolved domain, else the candidate's) and the legal name. Shared hosts and news or social sites never
    count as a firm's own site."""
    keys = []
    for site in (norm_domain(_s(R.get("website"))), norm_domain(_s(R.get("domain"))), d):
        if site and site not in NON_FIRMS and site not in SHARED_HOSTS:
            keys.append("site:" + site)
            break
    if _legal_key(R.get("legal_name")):
        keys.append("name:" + _legal_key(R.get("legal_name")))
    return keys


OWNER_SUFFIXES = {"ltd", "limited", "inc", "incorporated", "llc", "llp", "lp", "plc", "group", "holdings", "holding",
                  "corporation", "corp", "co", "company", "the", "and", "sa", "ag", "gmbh", "bv", "nv", "pty", "pte"}


def owner_key(name):
    """'Made-up Capital Holdings Ltd' -> 'owner:made up capital' (the same as mac_gate.norm_name: lower case,
    & as "and", punctuation out, suffixes dropped). "" when nothing is left."""
    words = re.sub(r"[^a-z0-9 ]+", " ", (name or "").lower().replace("&", " and ")).split()
    k = " ".join(w for w in words if w not in OWNER_SUFFIXES)
    return "owner:" + k if k else ""


def _step_zero(b, rows):
    """{domain: "skip" or "clear"} from the Step Zero tab, or None when the brief does not use it.
    The tab has two writers (the Mac through the chat, and Kunj's sync), so any row that says skip wins, whatever its
    checked_at; otherwise clear. Any other answer counts as no answer yet."""
    if _s(b.get("step_zero")).lower() != "sheet":
        return None
    out = {}
    for r in _rows(rows):
        raw, a = _s(r.get("domain")), _s(r.get("answer")).lower()
        d = owner_key(raw[6:].split("|")[0]) if raw.lower().startswith("owner:") else norm_domain(raw)
        if d and a in ("skip", "clear") and _s(r.get("brief_id")) in ("", b["brief_id"]) and out.get(d) != "skip":
            out[d] = a
    return out


class _Next:
    def __init__(self, b, steps, people_tab, now, today, files, step_zero=None):
        self.b, self.bid, self.lim = b, b["brief_id"], b["limits"]
        self.now, self.now_s, self.today = now, _iso(now), today
        self.rows = [r for r in _rows(steps) if _s(r.get("brief_id")) in ("", self.bid)]
        self.idx = _index(self.rows, self.bid)
        self.ids = {_s(r.get("step_id")) for r in self.rows}
        self.people_tab = {_s(r.get("person_id")): r for r in _rows(people_tab)}
        self.files = files
        self.created, self.run, self.ran, self.people_out = [], [], set(), []
        self.stopped = ""
        self.cands, self.states, self.persons = [], {}, {}
        self.sz, self.log_out, self.dups = _step_zero(b, step_zero), [], {}
        self.owners, self.wanted = {}, []

    # rows and commands
    def create(self, t, subject, attempt, inp, problems=None):
        sid = _sid(t, subject, attempt)
        if sid in self.ids:
            return None
        row = {"step_id": sid, "brief_id": self.bid, "type": t, "subject": subject, "status": "todo",
               "claimed_by": "", "claimed_at": "", "input": _dump(inp), "answer": "", "problems": _dump(problems or []),
               "created_at": self.now_s, "done_at": ""}
        self.created.append(row)
        self.ids.add(sid)
        self.idx.setdefault((t, subject), {})[attempt] = row
        if t in CODE_TYPES:
            self._run(row)
        return row

    def _run(self, row):
        sid = _s(row.get("step_id"))
        if sid in self.ran:
            return
        self.ran.add(sid)
        t, subject, _ = _row_key(row)
        self.run.append({"step_id": sid, "type": t, "subject": subject, "command": self.command(t, subject, sid, row)})

    def command(self, t, subject, sid, row):
        q, F = shlex.quote, self.files
        base = "{} {} --step {}".format(ENGINE_CMD, t, q(sid))
        if t == "dedupe":
            return base + " --finds {} --brief {} --limit {}".format(q(F["steps"]), q(F["brief"]), self.lim["candidates"])
        if t == "relationship":
            doms = (_as_obj(row.get("input")) or {}).get("domains") or [subject]
            return base + " --domain {} --brief {}".format(q(",".join(doms)), q(F["brief"]))
        if t == "check":
            return base + " --type company --answer {} --subject {} --brief {}".format(q(F["steps"]), q(subject), q(F["brief"]))
        if t == "verdict":
            return base + " --company {} --subject {} --brief {}".format(q(F["steps"]), q(subject), q(F["brief"]))
        if t == "listcheck":
            return base + " --person {} --subject {} --people {} --brief-id {} --brief {}".format(
                q(F["steps"]), q(subject), q(F["people"]), q(self.bid), q(F["brief"]))
        return base + " --companies {} --people {} --steps {} --brief {} --brief-id {}".format(
            q(F["companies"]), q(F["people"]), q(F["steps"]), q(F["brief"]), q(self.bid))

    def _stale(self, r):
        t = _parse_ts(r.get("claimed_at"))
        return t is None or (self.now - t).total_seconds() > STALE_CLAIM_MIN * 60

    # step states
    def bot(self, t, subject, make_input):
        st, ans, probs, row = _bot_status(self.idx, t, subject, self.b, self.today)
        if st == "absent":
            if make_input is not None:
                self.create(t, subject, 1, make_input())
            return "pending", None
        if st == "retry":
            self._retry(t, subject, row, ans, probs)
            return "pending", None
        return st, ans

    def _retry(self, t, subject, row, ans, probs):
        inp = dict(_as_obj(row.get("input")) or {}) if row is not None else {}
        inp.update({"attempt": 2, "problems": probs})
        if isinstance(ans, (dict, list)):
            inp["previous_answer"] = ans
        self.create(t, subject, 2, inp, probs)

    def code(self, t, subject, make_input, attempt=1):
        r = (self.idx.get((t, subject)) or {}).get(attempt)
        if r is None:
            self.create(t, subject, attempt, make_input() if make_input else {})
            return "pending", None
        st = _status(r)
        if st == "done":
            a = _code_answer(self.idx, t, subject, attempt)
            if a is not None:
                return "ok", a
        elif st in ("failed", "skipped"):
            return "stuck", None
        elif st == "claimed" and not self._stale(r):
            return "pending", None
        self._run(r)
        return "pending", None

    # inputs for bot steps (everything the step needs, so a bot reads one cell)
    def _k(self, kid):
        return _kind(self.b, kid)

    def in_plan(self):
        b = self.b
        return {"brief_id": self.bid, "product": b.get("product", ""), "product_summary": b.get("product_summary", ""),
                "kinds": b["kinds"], "regions": b["regions"], "size_min": b["size_min"], "size_max": b["size_max"],
                "held_industries": b["held_industries"], "signals": b["signals"], "needs": b["needs"],
                "max_queries": self.lim["queries"], "candidates_per_query": self.lim["candidates_per_query"],
                "finders": ["news", "web", "jobs", "list", "partners"]}

    def in_find(self, q):
        k, s = self._k(q["kind"]), _signal(self.b, q["signal"]) or {}
        return {"brief_id": self.bid, "query_id": q["query_id"], "finder": q["finder"], "kind": q["kind"],
                "kind_label": k.get("label", ""), "kind_describe": k.get("describe", ""), "signal": q["signal"],
                "signal_label": s.get("label", ""), "fresh_days": s.get("fresh_days", ""), "query": q["query"],
                "regions": self.b["regions"], "size_min": self.b["size_min"], "size_max": self.b["size_max"],
                "held_industries": self.b["held_industries"], "max_candidates": self.lim["candidates_per_query"],
                "today": self.today.isoformat()}

    def _company(self, c, R=None):
        k = self._k(c["kind"])
        return {"brief_id": self.bid, "domain": c["domain"], "name": (R or {}).get("legal_name") or c["name"],
                "kind": c["kind"], "kind_label": k.get("label", ""), "today": self.today.isoformat()}

    def in_resolve(self, c):
        d = self._company(c)
        d.update({"url": c.get("url", ""), "date": c.get("date", ""), "snippet": c.get("snippet", ""),
                  "size_min": self.b["size_min"], "size_max": self.b["size_max"], "regions": self.b["regions"]})
        return d

    def in_gate(self, c, R):
        d = self._company(c, R)
        d.update({"kind_describe": self._k(c["kind"]).get("describe", ""), "gates": self.b["gates"],
                  "held_industries": self.b["held_industries"], "regions": self.b["regions"],
                  "resolve": {k: R[k] for k in ("legal_name", "website", "hq_country", "trading")}})
        return d

    def in_need(self, c, R):
        d = self._company(c, R)
        d.update({"website": R["website"], "needs": self.b["needs"], "signals": self.b["signals"]})
        return d

    def in_redteam(self, c, R, G, N, C):
        d = self._company(c, R)
        d.update({"size_min": self.b["size_min"], "size_max": self.b["size_max"], "resolve": R, "gate": G, "need": N,
                  "check_problems": C.get("problems") or []})
        return d

    def in_people(self, c, R):
        d = self._company(c, R)
        d.update({"hq_country": R["hq_country"], "regions": self.b["regions"],
                  "decision_maker_titles": self.b["decision_maker_titles"], "user_titles": self.b["user_titles"],
                  "people_per_firm": self.lim["people_per_firm"], "demo_mode": self.b["demo_mode"]})
        return d

    def in_person(self, c, pid, p, **extra):
        d = {"brief_id": self.bid, "person_id": pid, "domain": c["domain"], "company": self._company(c),
             "person": p, "demo_mode": self.b["demo_mode"], "today": self.today.isoformat()}
        d.update(extra)
        return d

    # one company, in order: resolve, relationship, gate, need, check, redteam, verdict
    def company(self, c):
        d = c["domain"]
        st, R = self.bot("resolve", d, lambda: self.in_resolve(c))
        if st == "dead":
            return self.verdict(d)
        if st != "ok":
            return "busy"
        if d in self.dups:
            return self.skip(c, duplicate_of=self.dups[d])
        if self.sz is not None:
            parent = _s((R.get("parent") or {}).get("name"))
            key = owner_key(parent)
            if key and self.sz.get(key) == "skip":
                return self.skip(c, owner_zero="skip", owner=key)
            if key and self.sz.get(key) != "clear" and ("verdict", d) not in self.idx:
                self.owners[d] = (key, parent)
                return "waiting_owner"
        doms = _uniq([d, norm_domain(R["domain"]), norm_domain(R["website"])])
        st, rel = self.code("relationship", d, lambda: {"domains": doms})
        if st == "stuck":
            return "stuck"
        if st != "ok":
            return "busy"
        if rel.get("skip") or R["trading"] == "no":
            return self.verdict(d)
        st, G = self.bot("gate", d, lambda: self.in_gate(c, R))
        if st == "dead":
            return self.verdict(d)
        if st != "ok":
            return "busy"
        if G["kind_fit"] == "no":
            return self.verdict(d)
        st, N = self.bot("need", d, lambda: self.in_need(c, R))
        if st == "dead":
            return self.verdict(d)
        if st != "ok":
            return "busy"

        def attempts():
            return {t: (2 if 2 in (self.idx.get((t, d)) or {}) else 1) for t in COMPANY_CHECKED}
        first = attempts()
        st, C = self.code("check", d, lambda: {"attempts": first})
        if st == "stuck":
            return self.verdict(d)
        if st != "ok":
            return "busy"
        if not C.get("ok"):
            row1 = self.idx[("check", d)][1]
            checked = (_as_obj(row1.get("input")) or {}).get("attempts") or {}
            bad = {_pstep(p) for p in C.get("problems") or []}
            bad |= {_s(i.get("step")) for i in C.get("items") or [] if isinstance(i, dict) and i.get("quote_found") is False}
            again = [t for t in COMPANY_CHECKED if t in bad and _int(checked.get(t), 1) < 2]
            if not again:
                return self.verdict(d)
            for t in again:
                if 2 not in (self.idx.get((t, d)) or {}):
                    r1 = self.idx[(t, d)][1]
                    self._retry(t, d, r1, _as_obj(r1.get("answer")),
                                [p for p in C.get("problems") or [] if _pstep(p) == t] or ["{}: check failed".format(_sid(t, d))])
            latest = {}
            for t in COMPANY_CHECKED:
                st, a = self.bot(t, d, None)
                if st == "dead":
                    return self.verdict(d)
                if st != "ok":
                    return "busy"
                latest[t] = a
            R, G, N = latest["resolve"], latest["gate"], latest["need"]
            if R["trading"] == "no" or G["kind_fit"] == "no":
                return self.verdict(d)
            second = attempts()
            st, C = self.code("check", d, lambda: {"attempts": second}, attempt=2)
            if st == "stuck":
                return self.verdict(d)
            if st != "ok":
                return "busy"
            if not C.get("ok"):
                return self.verdict(d)
        st, T = self.bot("redteam", d, lambda: self.in_redteam(c, R, G, N, C))
        if st == "pending":
            return "busy"
        return self.verdict(d)

    def find_dups(self):
        """{domain: the company it duplicates}, from the resolve answers so far. The first one stays: a company that
        has a verdict already, then rank order. A company once dropped as a duplicate stays dropped."""
        order, dup, seen = [], {}, {}
        for i, c in enumerate(self.cands):
            d = c["domain"]
            st, R, _, _ = _bot_status(self.idx, "resolve", d, self.b, self.today)
            if st != "ok":
                continue
            vrow = (self.idx.get(("verdict", d)) or {}).get(1)
            vin = _as_obj(vrow.get("input")) if vrow is not None else None
            was = _s(vin.get("duplicate_of")) if isinstance(vin, dict) else ""
            order.append((-1 if was else 0 if vrow is not None else 1, i, d, R, was))
        for _, _, d, R, was in sorted(order, key=lambda x: (x[0], x[1])):
            keys = _dup_keys(d, R)
            if was:
                dup[d] = was
                for k in keys:
                    seen.setdefault(k, was)
                continue
            first = [seen[k] for k in keys if k in seen and seen[k] != d]
            if first:
                dup[d] = first[0]
            for k in keys:
                seen.setdefault(k, first[0] if first else d)
        return dup

    def skip(self, c, **why):
        d = c["domain"]
        why = why or {"step_zero": "skip"}
        st, V = self.code("verdict", d, lambda: dict({"domain": d, "name": c["name"], "kind": c["kind"]}, **why))
        if st == "stuck":
            return "stuck"
        if st != "ok":
            return "busy"
        return "verdict:" + _s(V.get("verdict")).lower()

    def verdict(self, d):
        st, V = self.code("verdict", d, lambda: {"domain": d})
        if st == "stuck":
            return "stuck"
        if st != "ok":
            return "busy"
        return "verdict:" + _s(V.get("verdict")).lower()

    # people of a pursued company; per person, in order: profile, fact, note, listcheck
    def people(self, c):
        d = c["domain"]
        _, R, _, _ = _bot_status(self.idx, "resolve", d, self.b, self.today)
        st, P = self.bot("people", d, lambda: self.in_people(c, R or {"legal_name": "", "hq_country": ""}))
        if st == "dead":
            return "done"
        if st != "ok":
            return "busy"
        busy, seen, n = False, set(), 0
        for p in P["people"]:
            key = _norm_name(p["name"])
            if not key or key in seen:
                continue
            seen.add(key)
            n += 1
            if n > self.lim["people_per_firm"]:
                break
            pid = "p-{}-{}".format(d.replace(".", "-"), n)
            s = self.person(c, pid, p)
            self.persons[pid] = s
            busy = busy or s == "busy"
        return "busy" if busy else "done"

    def _people_row(self, c, pid, p, status):
        cur = self.people_tab.get(pid)
        if cur is not None and _s(cur.get("status")).lower() in (status, "ready", "active elsewhere"):
            return
        info = _person_from_steps(self.idx, pid, self.b, self.today)
        info.update({"person_id": pid, "domain": c["domain"], "person": p})
        self.people_out.append(person_row(self.bid, info, status, self.now))

    def person(self, c, pid, p):
        if pid not in self.people_tab:
            self._people_row(c, pid, p, "in progress")
        _, N, _, _ = _bot_status(self.idx, "need", c["domain"], self.b, self.today)
        N = N or {"needs": [], "why_now": {}}
        st, PR = self.bot("profile", pid, lambda: self.in_person(c, pid, p))
        if st == "dead" or (st == "ok" and PR["still_in_role"] == "no"):
            self._people_row(c, pid, p, "held")
            return "held"
        if st != "ok":
            return "busy"
        st, F = self.bot("fact", pid, lambda: self.in_person(c, pid, p, profile=PR, fresh_days=FACT_FRESH_DAYS))
        if st == "dead":
            self._people_row(c, pid, p, "held")
            return "held"
        if st != "ok":
            return "busy"
        lit = [_need_label(self.b, n["need_id"]) for n in N["needs"] if n.get("lit")]
        st, NO = self.bot("note", pid, lambda: self.in_person(
            c, pid, p, profile=PR, fact=F, product_summary=self.b.get("product_summary", ""), needs_lit=lit,
            why_now=N.get("why_now") or {}))
        if st == "dead":
            self._people_row(c, pid, p, "held")
            return "held"
        if st != "ok":
            return "busy"
        st, L = self.code("listcheck", pid, lambda: {"person_id": pid, "domain": c["domain"]})
        if st == "stuck":
            return "stuck"
        if st != "ok":
            return "busy"
        return "ready" if L.get("ok") else "active elsewhere"

    # the whole brief
    def go(self):
        st, plan = self.bot("plan", "", self.in_plan)
        if st == "dead":
            self.stopped = "the plan step failed twice"
            return True
        if st != "ok":
            return False
        qs = plan["queries"][:max(1, self.lim["queries"])]
        waiting = False
        for q in qs:
            s, _ = self.bot("find", q["query_id"], lambda q=q: self.in_find(q))
            waiting = waiting or s not in ("ok", "dead")
        if waiting:
            return False
        st, _ = self.code("dedupe", "", lambda: {"queries": [q["query_id"] for q in qs]})
        if st == "pending":
            return False
        self.cands = [r for r in dedupe(self.rows, None, self.b)["Candidates"] if r["status"] == "queued"]
        self.dups = self.find_dups()
        width = _int(self.lim.get("parallel"), 0) or len(self.cands) or 1
        sz = self.sz
        for c in self.cands:
            d = c["domain"]
            if sz is not None and sz.get(d) == "skip" and (("resolve", d) in self.idx or ("verdict", d) in self.idx):
                self.states[d] = self.skip(c)
            elif ("resolve", d) in self.idx or ("verdict", d) in self.idx:
                self.states[d] = self.company(c)
        pursued = sum(1 for s in self.states.values() if s == "verdict:pursue")
        busy = sum(1 for s in self.states.values() if s in ("busy", "waiting_owner"))
        for c in self.cands:
            d = c["domain"]
            if d in self.states:
                continue
            if pursued >= self.lim["pursue"] or busy >= width:
                break
            if sz is not None and d not in sz:
                self.states[d] = "waiting"
                continue
            self.states[d] = self.skip(c) if sz is not None and sz[d] == "skip" else self.company(c)
            busy += 1
        waiting = [d for d, s in self.states.items() if s == "waiting"]
        if waiting:
            self.log_out.append({"at": self.now_s, "brief_id": self.bid, "step_id": "", "who": "engine_checks",
                                 "what": "waiting", "detail": "{} candidate{} waiting for Step Zero: {}{}".format(
                                     len(waiting), "" if len(waiting) == 1 else "s", ", ".join(waiting[:5]),
                                     " and {} more".format(len(waiting) - 5) if len(waiting) > 5 else "")})
        owners = {}
        for d, st in self.states.items():
            if st == "waiting_owner":
                owners.setdefault(self.owners[d][0], self.owners[d][1])
        if owners:
            n = sum(1 for st in self.states.values() if st == "waiting_owner")
            keys = sorted(owners)
            self.log_out.append({"at": self.now_s, "brief_id": self.bid, "step_id": "", "who": "engine_checks",
                                 "what": "waiting", "detail": "{} compan{} waiting for Step Zero on {} owner{}: {}{}".format(
                                     n, "y" if n == 1 else "ies", len(keys), "" if len(keys) == 1 else "s",
                                     ", ".join(keys[:5]), " and {} more".format(len(keys) - 5) if len(keys) > 5 else "")})
        self.wanted = waiting + ["{}|{}".format(k, owners[k]) for k in sorted(owners)]
        chosen = [c for c in self.cands if self.states.get(c["domain"]) == "verdict:pursue"]
        started = [c for c in chosen if ("people", c["domain"]) in self.idx]
        extra = [c for c in chosen if c not in started][:max(0, self.lim["pursue"] - len(started))]
        allowed = {c["domain"] for c in started + extra}
        people_busy = False
        for c in chosen:
            if c["domain"] in allowed and self.people(c) == "busy":
                people_busy = True
        if people_busy or any(s in ("busy", "waiting", "waiting_owner") for s in self.states.values()):
            return False
        st, _ = self.code("export", "", lambda: {"brief_id": self.bid})
        return st in ("ok", "stuck")

    def counts(self):
        status = {}
        for r in self.rows + self.created:
            status[_status(r)] = status.get(_status(r), 0) + 1
        verdicts = {"pursue": 0, "watch": 0, "hold": 0, "drop": 0}
        for s in self.states.values():
            if s.startswith("verdict:") and s[8:] in verdicts:
                verdicts[s[8:]] += 1
        out = {"steps": len(self.rows) + len(self.created), "new": len(self.created), "run": len(self.run),
               "status": status, "candidates": len(self.cands), "opened": len(self.states),
               "in_progress": sum(1 for s in self.states.values() if s == "busy"),
               "waiting_step_zero": sum(1 for s in self.states.values() if s in ("waiting", "waiting_owner")),
               "waiting_owner_zero": sum(1 for s in self.states.values() if s == "waiting_owner"),
               "duplicates": len(self.dups),
               "stuck": sum(1 for s in list(self.states.values()) + list(self.persons.values()) if s == "stuck"),
               "verdicts": verdicts, "pursued": verdicts["pursue"], "pursue_limit": self.lim["pursue"],
               "people": len(self.persons), "people_ready": sum(1 for s in self.persons.values() if s == "ready"),
               "retries": sum(1 for r in self.rows + self.created if _s(r.get("step_id")).endswith(":retry")),
               "waiting_for_workers": sum(1 for r in self.rows + self.created
                                          if _status(r) in ("todo", "claimed") and _row_key(r)[0] in BOT_TYPES)}
        if self.stopped:
            out["stopped"] = self.stopped
        return out


def next(brief, steps, candidates=None, companies=None, people=None, now=None, today=None, brief_id=None, files=None,
         step_zero=None):
    """The conductor's brain: {"create": [Steps rows], "run": [code steps due now], "done", "counts"} (+ "People" rows).
    Deterministic for the same tabs and time; never repeats a step_id that exists. Retries are new rows
    "<type>:<subject>:retry" with input.attempt 2 and the problems kept.
    step_zero: the Step Zero tab rows (brief_id, domain, answer skip|clear, checked_at). Used only when the brief has
    "step_zero": "sheet": no row means the candidate waits; skip drops it ("step zero: skip"); clear goes ahead.
    Any row that says skip wins over any clear (two writers). A company whose resolve answer names a parent waits,
    before any later step, for a row "owner:<owner_key(parent)>"; skip drops it ("step zero: owner skip").
    "step_zero_wanted" lists what is still unanswered: domains, and "owner:<key>|<parent as written>". A company whose resolve answer shares the website's domain
    or the legal name with an earlier one is dropped as "duplicate of <domain>"."""
    b = norm_brief(brief, brief_id)
    if not b["brief_id"]:
        return {"create": [], "run": [], "done": False, "counts": {"error": "the brief has no brief_id"}}
    f = dict(DEFAULT_FILES)
    f.update({k: v for k, v in (files or {}).items() if v})
    n = _Next(b, steps, people, _now(now), _today(today), f, step_zero)
    done = n.go()
    out = {"create": n.created, "run": n.run, "done": bool(done) and not n.created and not n.run, "counts": n.counts()}
    if n.people_out:
        out["People"] = n.people_out
    if n.log_out:
        out["Log"] = n.log_out
    if n.wanted:
        out["step_zero_wanted"] = n.wanted
    return out


# ---------------------------------------------------------------- listcheck

INACTIVE = ("held", "active elsewhere", "dropped", "left", "removed")


def listcheck(person, people, brief_id, subject=None, brief=None, today=None, now=None):
    """{"ok", "why", "People": [row]}: not ok when the same name at the same domain is already active under
    another brief_id (the why gives a count only)."""
    b = norm_brief(brief or {"brief_id": brief_id})
    bid = _s(brief_id) or b["brief_id"]
    rows = _rows(people)
    if isinstance(person, list):
        info = _person_from_steps(_index(person, bid), _s(subject), b, today)
    elif isinstance(person, dict):
        p = person.get("person") if isinstance(person.get("person"), dict) else person
        info = {"person_id": _s(person.get("person_id")) or _s(subject), "domain": norm_domain(_s(person.get("domain"))),
                "person": p, "profile": person.get("profile"), "fact": person.get("fact"), "note": person.get("note")}
    else:
        pid = _s(person) or _s(subject)
        found = [r for r in rows if _s(r.get("person_id")) == pid and _s(r.get("brief_id")) in ("", bid)]
        r = found[0] if found else {}
        info = {"person_id": pid, "domain": norm_domain(_s(r.get("domain"))), "person": r}
    name = _norm_name((info.get("person") or {}).get("name"))
    dom = norm_domain(_s(info.get("domain")))
    others = set()
    for r in rows:
        rb = _s(r.get("brief_id"))
        if not rb or rb == bid or _s(r.get("status")).lower() in INACTIVE:
            continue
        if name and dom and _norm_name(r.get("name")) == name and norm_domain(_s(r.get("domain"))) == dom:
            others.add(rb)
    ok = not others
    why = "" if ok else "already active in {} other brief{}".format(len(others), "" if len(others) == 1 else "s")
    return {"ok": ok, "why": why, "People": [person_row(bid, info, "ready" if ok else "active elsewhere", now)]}


# ---------------------------------------------------------------- export (Kunj's import format, 12:45 update)

EXPORT_COMPANY_COLS = ["source_id", "name", "domain", "website", "linkedin_url", "country", "description", "reason",
                       "reason_url", "reason_date", "checked_verdict"]
EXPORT_PEOPLE_COLS = ["source_id", "company_source_id", "full_name", "first_name", "last_name", "title", "location",
                      "linkedin_url", "email", "email_status", "why_this_person", "source_url"]
EXPORT_SIGNAL_COLS = ["company_source_id", "person_source_id", "type", "summary", "source_url", "date"]


def _ordered(cols, d):
    return {k: d.get(k, "") for k in cols}


def export(companies, people, fields=None, brief_id=None, steps=None, brief=None, today=None):
    """{"companies", "people", "signals"} in Kunj's columns and order. Companies with verdict pursue or watch only;
    their people who are ready; one signal per dated fact. source_id: company = domain, person = person_id.
    With steps and brief, the rows come from the Steps tab (the truth); tab rows fill any gap.
    fields is accepted and ignored: Kunj's columns are fixed now."""
    b = norm_brief(brief) if brief else None
    bid = _s(brief_id) or (b["brief_id"] if b else "")
    comp, ppl, profile_url = [], [], {}
    if steps is not None and b:
        idx = _index(_rows(steps), bid)
        for (t, subject) in sorted(k for k in idx if k[0] == "verdict"):
            V = _code_answer(idx, "verdict", subject)
            if V is None:
                continue
            c = _company_from_steps(idx, subject, b, today)
            comp.append(company_row(c, _s(V.get("verdict")).lower(), _s(V.get("reason")), {}, b))
        for (t, subject) in sorted(k for k in idx if k[0] == "listcheck"):
            L = _code_answer(idx, "listcheck", subject)
            if L is None:
                continue
            info = _person_from_steps(idx, subject, b, today)
            profile_url[subject] = _s((info.get("profile") or {}).get("url"))
            ppl.append(person_row(bid, info, "ready" if L.get("ok") else "active elsewhere"))
    have_c, have_p = {r["domain"] for r in comp}, {r["person_id"] for r in ppl}
    for r in _rows(companies):
        d = norm_domain(_s(r.get("domain")))
        if d and d not in have_c and (not bid or _s(r.get("brief_id")) in ("", bid)):
            comp.append(dict(r, domain=d))
            have_c.add(d)
    for r in _rows(people):
        pid = _s(r.get("person_id"))
        if pid and pid not in have_p and (not bid or _s(r.get("brief_id")) in ("", bid)):
            ppl.append(r)
            have_p.add(pid)
    keep = [r for r in comp if _s(r.get("verdict")).lower() in ("pursue", "watch")]
    keep.sort(key=lambda r: (_s(r.get("verdict")).lower() != "pursue", r["domain"]))
    out_c, out_p, out_s, doms = [], [], [], set()
    for r in keep:
        d = r["domain"]
        doms.add(d)
        needs = [n for n in (_as_obj(r.get("needs")) or []) if isinstance(n, dict) and n.get("lit") in (True, "true")]
        if _s(r.get("why_now_url")):
            rurl, rdate = _s(r.get("why_now_url")), _s(r.get("why_now_date"))
        elif needs:
            rurl, rdate = _s(needs[0].get("url")), _s(needs[0].get("date"))
        else:
            rurl, rdate = "", ""
        klab = _singular(_kind(b, _s(r.get("kind"))).get("label") if b else _s(r.get("kind")) or "Firm")
        n = _int(r.get("staff_count"), 0)
        desc = "{}, about {:,} staff".format(klab, n) if n else "{}, staff count unknown".format(klab)
        out_c.append(_ordered(EXPORT_COMPANY_COLS, {
            "source_id": d, "name": _s(r.get("legal_name")) or _s(r.get("name")) or d, "domain": d,
            "website": _s(r.get("website")), "linkedin_url": "", "country": _s(r.get("hq_country")),
            "description": desc, "reason": _s(r.get("reason")), "reason_url": rurl,
            "reason_date": rdate if _date(rdate) else "", "checked_verdict": _s(r.get("verdict")).lower()}))
        if _s(r.get("why_now_url")) and _date(_s(r.get("why_now_date"))):
            out_s.append(_ordered(EXPORT_SIGNAL_COLS, {
                "company_source_id": d, "person_source_id": "", "type": "why_now", "summary": _s(r.get("why_now")),
                "source_url": _s(r.get("why_now_url")), "date": _s(r.get("why_now_date"))}))
        for x in needs:
            if _s(x.get("url")) and _date(_s(x.get("date"))):
                lab = _need_label(b, _s(x.get("need_id"))) if b else _s(x.get("need_id"))
                out_s.append(_ordered(EXPORT_SIGNAL_COLS, {
                    "company_source_id": d, "person_source_id": "", "type": "need",
                    "summary": "{}: {}".format(lab, _s(x.get("quote")))[:240], "source_url": _s(x.get("url")),
                    "date": _s(x.get("date"))}))
    for p in sorted(ppl, key=lambda r: _s(r.get("person_id"))):
        d = norm_domain(_s(p.get("domain")))
        if d not in doms or _s(p.get("status")).lower() != "ready":
            continue
        full = _s(p.get("name"))
        words = re.sub(r"\(\s*sample\s*\)", " ", full, flags=re.I).split()
        kind = "Decision maker" if _s(p.get("kind")) == "decision_maker" else "User"
        title = _s(p.get("title"))
        why = "{} ({})".format(kind, title) if title else kind
        if _s(p.get("fact")):
            why += "; dated fact: {} ({})".format(_s(p.get("fact")).rstrip("."), _s(p.get("fact_date")))
        pid = _s(p.get("person_id"))
        out_p.append(_ordered(EXPORT_PEOPLE_COLS, {
            "source_id": pid, "company_source_id": d, "full_name": full, "first_name": words[0] if words else "",
            "last_name": " ".join(words[1:]), "title": title, "location": _s(p.get("location")),
            "linkedin_url": _s(p.get("linkedin_url")), "email": "", "email_status": EMAIL_STATUS,
            "why_this_person": why, "source_url": _s(p.get("fact_url")) or profile_url.get(pid, "")}))
        if _s(p.get("fact")) and _date(_s(p.get("fact_date"))):
            out_s.append(_ordered(EXPORT_SIGNAL_COLS, {
                "company_source_id": d, "person_source_id": pid, "type": "person_fact", "summary": _s(p.get("fact")),
                "source_url": _s(p.get("fact_url")), "date": _s(p.get("fact_date"))}))
    return {"companies": out_c, "people": out_p, "signals": out_s}


# ---------------------------------------------------------------- selftest (no network)

def _demo_brief():
    return {"brief_id": "selftest", "product": "demo", "product_summary": "A made-up product.",
            "kinds": [{"id": "brokers", "label": "Insurance brokers", "describe": "made up"}],
            "size_min": 200, "size_max": 50000, "regions": ["United Kingdom"], "held_industries": ["Public bodies"],
            "decision_maker_titles": ["Chief Operating Officer"], "user_titles": ["Operations Manager"],
            "signals": [{"id": "new-ai-leader", "label": "A new head of AI", "fresh_days": 183}],
            "gates": [{"id": "g1", "question": "Operating brokerage?", "pass": "yes"},
                      {"id": "g6", "question": "Is the main business a held industry?", "pass": "no"}],
            "needs": [{"id": "n1", "label": "Permission-aware knowledge: made up", "signals": [], "anti": []}],
            "exclusions": {"salt_name": "ENGINE_SALT", "domain_hashes": []},
            "limits": {"queries": 2, "candidates_per_query": 3, "candidates": 4, "pursue": 2, "people_per_firm": 2},
            "demo_mode": "yes", "created_at": "2026-12-18T12:00:00+05:30"}


def _demo_company(**over):
    page = "https://alpha.example/about"
    c = {"domain": "alpha.example", "candidate": {"name": "Alpha", "kind": "brokers"},
         "resolve": {"legal_name": "Alpha Brokers Ltd", "domain": "alpha.example", "website": "https://alpha.example",
                     "hq_country": "United Kingdom", "staff": {"count": 1200, "text": "1,200 people", "url": page,
                                                               "quote": "Alpha employs 1,200 people"},
                     "trading": "yes", "parent": {"name": "", "url": ""}},
         "relationship": {"skip": False},
         "gate": {"kind_fit": "yes", "answers": [
             {"gate_id": "g1", "answer": "yes", "url": page, "quote": "Alpha is an insurance broker"},
             {"gate_id": "g6", "answer": "no", "url": "", "quote": ""}]},
         "need": {"needs": [{"need_id": "n1", "lit": True, "url": page, "quote": "staff search our files", "date": "2026-11-01"}],
                  "why_now": {"signal_id": "new-ai-leader", "fact": "Appointed a Head of AI", "url": page,
                              "quote": "Alpha has appointed a Head of AI", "date": "2026-11-08"}},
         "redteam": {"holds": True, "breaks": []},
         "check": {"ok": True, "problems": [], "items": [
             {"step": "resolve", "ref": "staff", "quote_found": True}, {"step": "gate", "ref": "g1", "quote_found": True},
             {"step": "need", "ref": "n1", "quote_found": True}, {"step": "need", "ref": "why_now", "quote_found": True}]}}
    c.update(over)
    return c


def selftest():
    b = _demo_brief()
    T = "2026-12-18"
    tests = []

    def t(name):
        def wrap(fn):
            tests.append((name, fn))
            return fn
        return wrap

    @t("text normalisation")
    def _():
        return norm_text("  It’s “AI—first” NOW ") == "it's \"ai-first\" now"

    @t("quote found")
    def _():
        return quote_found("“Alpha”  employs 1,200", "x \"alpha\" EMPLOYS\n1,200 y") and not quote_found("nope", "x")

    @t("domains")
    def _():
        return (norm_domain("https://www.Careers.Acme.co.uk/jobs") == "acme.co.uk" and norm_domain("www.acme.com") == "acme.com"
                and norm_domain("10.0.0.1") == "" and norm_domain("acme") == "")

    @t("html to text")
    def _():
        s = html_to_text("<html><script>var a='secret words'</script><p>Hello&nbsp;<b>world</b></p></html>")
        return quote_found("hello world", s) and not quote_found("secret words", s)

    @t("dedupe")
    def _():
        f = [{"query_id": "q01", "candidates": [
            {"name": "A", "domain": "www.alpha.example", "kind": "brokers", "url": "", "date": "", "snippet": ""},
            {"name": "News", "domain": "reuters.com", "kind": "brokers", "url": "", "date": "", "snippet": ""}]},
             {"query_id": "q02", "candidates": [
            {"name": "B", "domain": "beta.example", "kind": "brokers", "url": "", "date": "", "snippet": ""},
            {"name": "A2", "domain": "careers.alpha.example", "kind": "brokers", "url": "", "date": "", "snippet": ""},
            {"name": "Seller", "domain": "lyzr.ai", "kind": "brokers", "url": "", "date": "", "snippet": ""}]}]
        rows = dedupe(f, 4, b)["Candidates"]
        return [r["domain"] for r in rows] == ["alpha.example", "beta.example"] and rows[0]["hits"] == 2

    @t("hash and relationship")
    def _():
        bb = dict(b, exclusions={"salt_name": "ENGINE_SALT", "domain_hashes": [domain_hash("gamma.example", _salt())]})
        return (relationship("https://www.gamma.example", bb)["skip"] and not relationship("alpha.example", bb)["skip"]
                and len(hash_domain("x.example")["hash"]) == 64)

    @t("shapes")
    def _():
        good = {"kind_fit": "yes", "answers": [{"gate_id": "g1", "answer": "yes", "url": "", "quote": ""},
                                               {"gate_id": "g6", "answer": "no", "url": "", "quote": ""}]}
        extra = dict(good, note="x")
        return not validate("gate", good, b) and validate("gate", extra, b) and validate(
            "gate", {"kind_fit": "maybe", "answers": []}, b)

    @t("verdicts")
    def _():
        v = lambda c: decide(c, norm_brief(b), T)[0]
        return (v(_demo_company()) == "pursue" and v(_demo_company(relationship={"skip": True})) == "drop"
                and v(_demo_company(gate={"kind_fit": "unclear", "answers": []})) == "hold"
                and v(_demo_company(need={"needs": [], "why_now": {"signal_id": "", "fact": "", "url": "", "quote": "",
                                                                     "date": ""}})) == "watch")

    @t("next starts with the plan")
    def _():
        out = next(b, [], now="2026-12-18T12:00:00+05:30", today=T)
        return [r["step_id"] for r in out["create"]] == ["plan:"] and not out["run"] and not out["done"]

    @t("fetch refuses private addresses")
    def _():
        global ALLOW_LOCAL
        old, env = ALLOW_LOCAL, os.environ.pop("ENGINE_ALLOW_LOCAL", None)
        ALLOW_LOCAL = False
        try:
            return (not _host_ok("127.0.0.1")[0] and not _host_ok("169.254.169.254")[0] and not _host_ok("10.1.2.3")[0]
                    and _host_ok("198.18.128.15")[0] and not _host_ok("192.168.1.1")[0]
                    and str(_fetch_now("file:///etc/passwd")["status"]).startswith("refused"))
        finally:
            ALLOW_LOCAL = old
            if env is not None:
                os.environ["ENGINE_ALLOW_LOCAL"] = env

    @t("listcheck")
    def _():
        ppl = [{"person_id": "p-alpha-example-1", "brief_id": "other", "domain": "alpha.example", "name": "Avery (sample)",
                "status": "ready"}]
        me = {"person_id": "p-alpha-example-1", "domain": "alpha.example", "person": {"name": "Avery (sample)"}}
        return not listcheck(me, ppl, "selftest")["ok"] and listcheck(me, ppl, "other")["ok"]

    @t("export columns")
    def _():
        c = _demo_company()
        row = company_row(c, "pursue", "r", {}, norm_brief(b))
        ex = export([row], [], brief=b)
        return list(ex["companies"][0]) == EXPORT_COMPANY_COLS and ex["companies"][0]["source_id"] == "alpha.example"

    passed, failed = 0, []
    for name, fn in tests:
        try:
            ok = bool(fn())
        except Exception as e:  # a crash is a failure, with its message
            ok, name = False, "{} ({}: {})".format(name, e.__class__.__name__, e)
        if ok:
            passed += 1
        else:
            failed.append(name)
    return passed, len(tests), failed


# ---------------------------------------------------------------- command line

def _envelope(cmd, raw):
    """What a code step writes: its answer, its problems and rows for other tabs (conductor.md)."""
    if cmd == "check":
        return {"answer": raw, "problems": raw.get("problems") or []}
    if cmd == "dedupe":
        return {"answer": {"candidates": [r["domain"] for r in raw["Candidates"] if r["status"] == "queued"],
                           "counts": raw["counts"], "dropped": raw["dropped"]},
                "problems": [], "Candidates": raw["Candidates"]}
    if cmd == "verdict":
        return {"answer": {"verdict": raw["verdict"], "reason": raw["reason"]}, "problems": [],
                "Companies": raw["Companies"]}
    if cmd == "listcheck":
        return {"answer": {"ok": raw["ok"], "why": raw["why"]}, "problems": [] if raw["ok"] else [raw["why"]],
                "People": raw["People"]}
    if cmd == "export":
        return {"answer": {k: len(raw[k]) for k in ("companies", "people", "signals")}, "problems": [],
                "Export Companies": raw["companies"], "Export People": raw["people"], "Export Signals": raw["signals"]}
    return {"answer": raw, "problems": []}


# ---------------------------------------------------------------- Kunj's DEMO database at SUPABASE_URL: push, pull, push-export

SB_BATCH = 200
SB_FILES = (("export-companies", ("export-companies",)),
            ("export-signals", ("export-signals-with-quotes", "export-signals")),
            ("export-people", ("export-people",)))


class DbConfig(Exception):
    pass


def _sb_config():
    """(url, key) from the environment only. Never printed."""
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_ENGINE_KEY", "").strip()
    if not url or not key:
        raise DbConfig("SUPABASE_URL and SUPABASE_ENGINE_KEY must both be set in the environment")
    try:
        p = urllib.parse.urlsplit(url)
    except ValueError:
        raise DbConfig("refused: SUPABASE_URL is not a url")
    local_test = _local_ok() and p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost")
    if (p.scheme != "https" and not local_test) or not p.hostname:
        raise DbConfig("refused: SUPABASE_URL must start with https://")
    return url, key


def _sb_scrub(text, key):
    text = text if isinstance(text, str) else str(text)
    for k in (key, os.environ.get("SUPABASE_ANON_KEY", "").strip()):
        if k:
            text = text.replace(k, "[key]")
    return text


def _sb_call(method, url, key, body=None):
    """(status, body text). One retry on 429 or 503. No private-address refusal here: Grok Bot's egress proxy
    resolves hosts to 198.18.0.0/15, and this is a fixed address from the environment, not a page from a bot."""
    anon = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    headers = {"apikey": anon or key, "Authorization": "Bearer " + key, "Content-Type": "application/json",
               "Prefer": "resolution=merge-duplicates,return=minimal"}
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    for attempt in (1, 2):
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return (getattr(r, "status", None) or r.getcode()), r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            code, wait = e.code, _retry_after(e.headers)
            try:
                text = e.read(4000).decode("utf-8", "replace")
            except Exception:
                text = ""
            try:
                e.close()
            except Exception:
                pass
            if code in (429, 503) and attempt == 1:
                time.sleep(wait)
                continue
            return code, _sb_scrub(text, key)
        except (urllib.error.URLError, socket.timeout, http.client.HTTPException, OSError, ValueError) as e:
            return "error: " + _sb_scrub(getattr(e, "reason", None) or e, key)[:200], ""
    return "error: no answer", ""


def _read_rows(path):
    """Rows from a .json (a list, or {"rows": [...]}) or .csv file (empty cells become null)."""
    if path.lower().endswith(".csv"):
        with open(path, encoding="utf-8-sig", newline="") as fh:
            return [{k: (v if v != "" else None) for k, v in r.items() if k is not None} for r in csv.DictReader(fh)]
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("rows", data.get("data", []))
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise InputError("{}: needs a list of row objects".format(path))
    return data


def push(table, rows, on_conflict=None):
    """Upsert rows into <table>, 200 at a time. Counts only; never the key."""
    url, key = _sb_config()
    q = "?on_conflict=" + urllib.parse.quote(on_conflict, safe=",") if on_conflict else ""
    target = "{}/rest/v1/{}{}".format(url, urllib.parse.quote(table, safe=""), q)
    out = {"table": table, "sent": 0, "ok": 0, "failed": 0, "batches": 0, "errors": []}
    for i in range(0, len(rows), SB_BATCH):
        batch = rows[i:i + SB_BATCH]
        status, text = _sb_call("POST", target, key, batch)
        out["sent"] += len(batch)
        out["batches"] += 1
        if isinstance(status, int) and 200 <= status < 300:
            out["ok"] += len(batch)
        else:
            out["failed"] += len(batch)
            out["errors"].append({"status": status, "body": _sb_scrub(text, key)[:300]})
    return out


def pull(table, select=None, filters=None, order=None, limit=None):
    url, key = _sb_config()
    parts = []
    if select:
        parts.append("select=" + urllib.parse.quote(select, safe=",*()."))
    for f in filters or []:
        col, _, val = f.partition("=")
        parts.append("{}={}".format(urllib.parse.quote(col.strip(), safe=""), urllib.parse.quote(val, safe=".,()*:")))
    if order:
        parts.append("order=" + urllib.parse.quote(order, safe=".,"))
    if limit:
        parts.append("limit={}".format(_int(limit, 0)))
    target = "{}/rest/v1/{}{}".format(url, urllib.parse.quote(table, safe=""), "?" + "&".join(parts) if parts else "")
    status, text = _sb_call("GET", target, key)
    if not (isinstance(status, int) and 200 <= status < 300):
        return None, {"table": table, "rows": 0, "status": status, "error": _sb_scrub(text, key)[:300]}
    try:
        rows = json.loads(text or "[]")
    except ValueError:
        return None, {"table": table, "rows": 0, "status": status, "error": "the answer was not JSON"}
    return rows, {"table": table, "rows": len(rows) if isinstance(rows, list) else 1, "status": status}


def apply_map(rows, spec, run_id="", brief_id=""):
    """Our rows in Kunj's shape: quote_hash first (when asked), then constants, drops and renames (a blank new
    name keeps ours). {run_id} and {brief_id} in a constant are filled in."""
    spec = spec or {}
    qh = spec.get("quote_hash")
    qh_col = qh if isinstance(qh, str) and qh.strip() else "quote_hash"
    rename = {k: v for k, v in (spec.get("rename") or {}).items() if isinstance(v, str) and v.strip()}
    drop = set(spec.get("drop") or [])
    const = {k: (v.replace("{run_id}", run_id).replace("{brief_id}", brief_id) if isinstance(v, str) else v)
             for k, v in (spec.get("constant") or {}).items()}
    out = []
    for r in rows:
        r = dict(r)
        if qh:
            basis = r.get("quote") if "quote" in r else r.get("summary")
            r[qh_col] = hashlib.sha1(_s(basis).encode("utf-8")).hexdigest()[:8]
        r.update(const)
        out.append({rename.get(k, k): v for k, v in r.items() if k not in drop})
    return out


def _export_files(run):
    """{name: rows} from a run folder: the export files, or (a Conductor's tmp folder) the export built from its
    brief, steps, companies and people files."""
    found = {}
    for name, stems in SB_FILES:
        for stem in stems:
            hit = [os.path.join(run, stem + ext) for ext in (".json", ".csv") if os.path.isfile(os.path.join(run, stem + ext))]
            if hit:
                found[name] = _read_rows(hit[0])
                break
    if found or not os.path.isfile(os.path.join(run, "brief.json")):
        return found, None
    b = norm_brief(load_arg(os.path.join(run, "brief.json"), "brief"))
    if _s(b.get("step_zero")).lower() != "sheet" and not os.environ.get(_s((b.get("exclusions") or {}).get("salt_name")) or "ENGINE_SALT"):
        raise DbConfig("not pushed: this brief has no Step Zero sheet and ENGINE_SALT is not set, so the Mac "
                             "checks the export before anything reaches Kunj")
    ex = export(load_arg(os.path.join(run, "companies.json"), "companies", False) or [],
                load_arg(os.path.join(run, "people.json"), "people", False) or [], None, b["brief_id"],
                load_arg(os.path.join(run, "steps.json"), "steps", False), b)
    steps = load_arg(os.path.join(run, "steps.json"), "steps", False) or []
    ppl = load_arg(os.path.join(run, "people.json"), "people", False) or []
    cos = load_arg(os.path.join(run, "companies.json"), "companies", False) or []
    _push_extras(ex, steps, cos, ppl)
    try:  # the validator agent has the last word before anything reaches Kunj's tables
        v = validate_run(run)
        dem = {x["domain"]: x["failed"] for x in v["demoted"]}
        for r in ex["companies"]:
            if r.get("source_id") in dem:
                r["checked_verdict"] = "watch"
                r["reason"] = "Validator held it back: failed " + ", ".join(dem[r["source_id"]]) + ". " + _s(r.get("reason"))
    except Exception as e:  # never block the push on the validator itself
        sys.stderr.write("validator skipped: %s\n" % str(e)[:120])
    return {"export-companies": ex["companies"], "export-people": ex["people"], "export-signals": ex["signals"]}, b


def _answer(r):
    a = r.get("answer")
    if isinstance(a, (dict, list)):
        return a
    try:
        return json.loads(a) if _s(a) else {}
    except ValueError:
        return {}


def _push_extras(ex, steps, companies, people):
    """Push path only (Kunj's tables): each claim gets its exact quote and re_read_at (the time the code re-read
    that page and found a quote on it); each person gets role, tz, send_window, sample and still_in_role."""
    steps = [r for r in (steps if isinstance(steps, list) else list(steps.values())) if isinstance(r, dict)]
    def done(t, subj):
        hit = [r for r in steps if _s(r.get("type")) == t and _s(r.get("subject")).split(":")[0] == subj
               and _s(r.get("status")).lower() == "done"]
        return hit[-1] if hit else None
    quotes, reread = {}, {}
    for c in (companies if isinstance(companies, list) else list(companies.values())):
        d = norm_domain(_s(c.get("domain")))
        for x in c.get("needs") or []:
            if isinstance(x, dict) and _s(x.get("url")):
                quotes.setdefault((d, "", "need", _s(x.get("url"))), _s(x.get("quote")))
        nd = done("need", d)
        for x in ((_answer(nd) or {}).get("needs") or []) if nd else []:
            if isinstance(x, dict) and _s(x.get("url")) and _s(x.get("quote")):
                k = (d, "", "need", _s(x.get("url")))
                if not quotes.get(k):
                    quotes[k] = _s(x.get("quote"))
        w = (_answer(nd) or {}).get("why_now") if nd else None
        if isinstance(w, dict) and _s(w.get("url")):
            quotes[(d, "", "why_now", _s(w.get("url")))] = _s(w.get("quote"))
        ck = done("check", d)
        if ck:
            for f in (_answer(ck) or {}).get("fetched") or []:
                if isinstance(f, dict) and f.get("quote_found") is True:
                    reread[(d, _s(f.get("url")))] = _s(ck.get("done_at"))
    pmap = {}
    for p in (people if isinstance(people, list) else list(people.values())):
        pid = _s(p.get("person_id"))
        pmap[pid] = p
        fs = done("fact", pid)
        fa = _answer(fs) if fs else {}
        if _s(p.get("fact_url")):
            quotes[(norm_domain(_s(p.get("domain"))), pid, "person_fact", _s(p.get("fact_url")))] = _s((fa or {}).get("quote"))
    for r in ex["signals"]:
        k = (_s(r.get("company_source_id")), _s(r.get("person_source_id")), _s(r.get("type")), _s(r.get("source_url")))
        r["quote"] = r.get("quote") or quotes.get(k, "")
        r["re_read_at"] = r.get("re_read_at") or (reread.get((k[0], k[3]), "") if r["quote"] else "")
    for r in ex["people"]:
        p = pmap.get(_s(r.get("source_id"))) or {}
        sw = p.get("send_window")
        r.update({"role": _s(p.get("kind")),
                  "tz": _s(p.get("tz")) or (_s(sw.get("tz")) if isinstance(sw, dict) else ""),
                  "send_window": json.dumps(sw) if isinstance(sw, (dict, list)) else _s(sw),
                  "sample": "true" if _s(p.get("sample")).lower() in ("yes", "true", "1") else "false",
                  "still_in_role": _s(p.get("still_in_role"))})


def _dedupe(rows, on_conflict):
    """One row per on_conflict key inside a push: PostgREST refuses a whole batch that touches one row twice
    (21000). Two needs backed by the same quote on the same page are one claim; their summaries are joined."""
    cols = [c.strip() for c in (on_conflict or "").split(",") if c.strip()]
    if not cols:
        return rows
    seen, out = {}, []
    for r in rows:
        k = tuple(_s(r.get(c)) for c in cols)
        if k in seen:
            first = seen[k]
            if _s(r.get("summary")) and _s(r.get("summary")) not in _s(first.get("summary")):
                first["summary"] = (_s(first.get("summary")) + " | " + _s(r.get("summary")))[:1000]
            continue
        seen[k] = r
        out.append(r)
    return out


def push_export(run, mapping):
    """Push the three export files of a run with the map. {file: counts}."""
    _sb_config()
    files, b = _export_files(run)
    brief_id = (b or {}).get("brief_id") or ""
    if not brief_id and os.path.isfile(os.path.join(run, "brief.json")):
        brief_id = _s((load_arg(os.path.join(run, "brief.json"), "brief", False) or {}).get("brief_id"))
    run_id = os.path.basename(os.path.abspath(run))
    out = {}
    for name, _ in SB_FILES:
        spec = (mapping or {}).get(name) or {}
        if not _s(spec.get("table")):
            out[name] = {"skipped": "no table in the map"}
            continue
        if name not in files:
            out[name] = {"skipped": "no file in the run"}
            continue
        rows = _dedupe(apply_map(files[name], spec, run_id, brief_id), _s(spec.get("on_conflict")))
        out[name] = push(_s(spec.get("table")), rows, _s(spec.get("on_conflict")) or None)
    return out


# ---------------------------------------------------------------- validator agent (no company slips out, either way)

VALIDATE_FRESH_DAYS = 183
_RETRY_WORDS = re.compile(r"not found|not sourced|no count|403|429|timed? ?out|timeout|unreachable|error|blocked|could not|couldn't|"
                          r"no sourced|unclear|cut off|walled|quota", re.I)


def _jl(x):
    if isinstance(x, (list, dict)):
        return x
    try:
        return json.loads(x) if _s(x) else None
    except ValueError:
        return None


def validate_run(run, today=None):
    """The validator agent, in code. Checks every company of a run both ways:
    - a pursue must pass every gate (fit, trading, sourced staff count, Step Zero clear, red team holds, a claim of
      183 days or less that code re-read, a ready person with a dated fact), else it is DEMOTED with the failed checks;
    - a hold, watch or drop whose reason is fixable (a page that failed, a quote not found, a count not sourced) goes
      to RETRY, not out; only final reasons (not the kind, not trading, a Step Zero skip) stay out;
    - every candidate must end with a verdict, else it is STUCK and goes back in the queue."""
    today = _date(today) or datetime.date.today()
    L = lambda n: (lambda x: x if isinstance(x, list) else list((x or {}).values()))(
        load_arg(os.path.join(run, n + ".json"), n, False) if os.path.isfile(os.path.join(run, n + ".json")) else [])
    comps, ppl, steps, cands = L("companies"), L("people"), L("steps"), L("candidates")
    reread = {}
    for st in steps:
        if _s(st.get("type")) == "check" and _s(st.get("status")).lower() == "done":
            a = _jl(st.get("answer")) or {}
            for f in a.get("fetched") or []:
                if isinstance(f, dict) and f.get("quote_found") is True:
                    reread.setdefault(_s(st.get("subject")).split(":")[0], set()).add(_s(f.get("url")))
    def fresh(dt):
        d = _date(_s(dt)[:10])
        return d is not None and (today - d).days <= VALIDATE_FRESH_DAYS
    out = {"passed": [], "demoted": [], "retry": [], "final": [], "stuck": [], "today": today.isoformat()}
    seen = set()
    for c in comps:
        d = norm_domain(_s(c.get("domain")))
        seen.add(d)
        v = _s(c.get("verdict")).lower()
        if v == "pursue":
            rr = reread.get(d, set())
            claims = []
            if _s(c.get("why_now_url")):
                claims.append((_s(c.get("why_now_url")), _s(c.get("why_now_date"))))
            for x in _jl(c.get("needs")) or []:
                if isinstance(x, dict) and _s(x.get("url")):
                    claims.append((_s(x.get("url")), _s(x.get("date"))))
            mine = [p for p in ppl if norm_domain(_s(p.get("domain"))) == d and _s(p.get("status")).lower() == "ready"]
            # proof of NEED must be fresh: a why-now or a need at company level. A person's fact (an appointment,
            # a post) helps the words but is not proof the firm needs us now, so it doesn't count here.
            rt = _jl(c.get("redteam")) or {}
            checks = {
                "fit": _s(c.get("kind_fit")).lower() == "yes",
                "trading": _s(c.get("trading")).lower() in ("yes", "true"),
                "staff_sourced": _int(c.get("staff_count"), 0) > 0 and bool(_s(c.get("staff_url"))),
                "step_zero_clear": _s(c.get("relationship")).lower() in ("clear", ""),
                "red_team_holds": rt.get("holds", True) is not False,
                "fresh_need_reread": any(fresh(dt) and (u in rr or not rr) for u, dt in claims),
                "ready_person_dated": any(_date(_s(p.get("fact_date"))) for p in mine),
            }
            failed = [k for k, ok in checks.items() if not ok]
            (out["demoted"] if failed else out["passed"]).append({"domain": d, "checks": checks, "failed": failed})
        elif v in ("hold", "watch", "drop"):
            reason = _s(c.get("reason"))
            final = (_s(c.get("kind_fit")).lower() == "no" or _s(c.get("trading")).lower() == "no"
                     or _s(c.get("relationship")).lower() == "skip")
            row = {"domain": d, "verdict": v, "reason": reason[:240]}
            (out["final"] if final or not _RETRY_WORDS.search(reason) else out["retry"]).append(row)
        else:
            out["stuck"].append({"domain": d, "verdict": v or "none"})
    for k in cands:
        d = norm_domain(_s(k.get("domain")))
        if d and d not in seen and _s(k.get("status")).lower() not in ("dropped", "duplicate", "skip", "skipped", "out"):
            out["stuck"].append({"domain": d, "verdict": "none", "candidate_status": _s(k.get("status"))})
    out["counts"] = {k: len(v) for k, v in out.items() if isinstance(v, list)}
    return out


def _emit(obj):
    s = json.dumps(obj, ensure_ascii=False) + "\n"
    buf = getattr(sys.stdout, "buffer", None)
    if buf is not None:
        buf.write(s.encode("utf-8"))
        buf.flush()
    else:
        sys.stdout.write(s)


def _path_or(a, default):
    return a if a and a != "-" and not a.strip().startswith(("{", "[")) else default


def main(argv=None):
    ap = argparse.ArgumentParser(prog="engine_checks.py", description="The account engine's exact logic (CONTRACTS.md).")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("next", help="what to create and run now")
    for a in ("--steps", "--candidates", "--companies", "--people", "--step-zero", "--brief-id", "--now", "--today"):
        p.add_argument(a)
    p.add_argument("--brief", required=True)
    p = sub.add_parser("check", help="shape, pages, quotes and dates of an answer")
    p.add_argument("--type", required=True)
    p.add_argument("--answer", required=True)
    for a in ("--brief", "--subject", "--cache-dir", "--today", "--step"):
        p.add_argument(a)
    p = sub.add_parser("dedupe", help="find answers to Candidates rows")
    p.add_argument("--finds", required=True)
    for a in ("--limit", "--brief", "--seller", "--step"):
        p.add_argument(a)
    p = sub.add_parser("hash", help="salted sha256 of a domain (salt from ENGINE_SALT)")
    p.add_argument("--domain", required=True)
    p = sub.add_parser("relationship", help="skip a domain with an existing relationship")
    p.add_argument("--domain", required=True)
    p.add_argument("--brief", required=True)
    p.add_argument("--step")
    p = sub.add_parser("verdict", help="drop, hold, pursue or watch")
    p.add_argument("--company", required=True)
    p.add_argument("--brief", required=True)
    for a in ("--subject", "--today", "--step"):
        p.add_argument(a)
    p = sub.add_parser("listcheck", help="already active under another brief?")
    p.add_argument("--person", required=True)
    p.add_argument("--brief-id", required=True)
    for a in ("--people", "--subject", "--brief", "--step"):
        p.add_argument(a)
    p = sub.add_parser("export", help="Kunj's three tabs: companies, people, signals")
    for a in ("--companies", "--people", "--fields", "--brief-id", "--steps", "--brief", "--step"):
        p.add_argument(a)
    p = sub.add_parser("push", help="upsert rows into Kunj's DEMO database (SUPABASE_URL, SUPABASE_ENGINE_KEY)")
    p.add_argument("--table", required=True)
    p.add_argument("--file", required=True)
    p.add_argument("--on-conflict")
    p.add_argument("--map")
    p = sub.add_parser("pull", help="read rows from Kunj's DEMO database")
    p.add_argument("--table", required=True)
    p.add_argument("--select")
    p.add_argument("--filter", action="append", default=[])
    p.add_argument("--order")
    p.add_argument("--limit")
    p.add_argument("--out", required=True)
    p = sub.add_parser("push-export", help="push a run's export files with the map")
    p.add_argument("--run", required=True)
    p.add_argument("--map", required=True)
    p = sub.add_parser("validate", help="the validator agent: every company checked both ways; nothing slips out")
    p.add_argument("--run", required=True)
    p.add_argument("--today")
    sub.add_parser("selftest", help="quick built-in checks, no network")
    args = ap.parse_args(argv)
    if args.cmd == "validate":
        _emit(validate_run(args.run, args.today))
        return 0
    if args.cmd in ("push", "pull", "push-export"):
        return _supabase_cmd(args)
    try:
        if args.cmd == "next":
            files = {"brief": _path_or(args.brief, "brief.json"), "steps": _path_or(args.steps, "steps.json"),
                     "candidates": _path_or(args.candidates, "candidates.json"),
                     "companies": _path_or(args.companies, "companies.json"), "people": _path_or(args.people, "people.json")}
            out = next(load_arg(args.brief, "brief"), load_arg(args.steps, "steps", False) or [],
                       load_arg(args.candidates, "candidates", False), load_arg(args.companies, "companies", False),
                       load_arg(args.people, "people", False), now=args.now, today=args.today,
                       brief_id=args.brief_id, files=files, step_zero=load_arg(args.step_zero, "step zero", False))
        elif args.cmd == "check":
            ans = load_arg(args.answer, "answer")
            ans = _rows(ans) if isinstance(ans, list) else ans
            out = check(args.type, ans, load_arg(args.brief, "brief", False), args.subject, args.cache_dir, args.today)
        elif args.cmd == "dedupe":
            out = dedupe(load_arg(args.finds, "finds"), args.limit, load_arg(args.brief, "brief", False), args.seller)
        elif args.cmd == "hash":
            out = hash_domain(args.domain)
        elif args.cmd == "relationship":
            out = relationship(args.domain, load_arg(args.brief, "brief"))
        elif args.cmd == "verdict":
            comp = load_arg(args.company, "company")
            out = verdict(_rows(comp) if isinstance(comp, list) else comp, load_arg(args.brief, "brief"), args.subject,
                          args.today)
        elif args.cmd == "listcheck":
            per = load_arg(args.person, "person", False) if (args.person or "").strip()[:1] in "{[" or os.path.isfile(args.person) else args.person
            out = listcheck(_rows(per) if isinstance(per, list) else per, load_arg(args.people, "people", False) or [],
                            args.brief_id, args.subject, load_arg(args.brief, "brief", False))
        elif args.cmd == "export":
            out = export(load_arg(args.companies, "companies", False) or [], load_arg(args.people, "people", False) or [],
                         args.fields, args.brief_id, load_arg(args.steps, "steps", False),
                         load_arg(args.brief, "brief", False))
        elif args.cmd == "selftest":
            passed, total, failed = selftest()
            print("{} of {} passed".format(passed, total))
            for f in failed:
                print("FAILED: " + f)
            return 0 if passed == total else 1
        else:
            ap.print_help()
            return 0
    except InputError as e:
        _emit({"error": str(e)})
        return 2
    if getattr(args, "step", None) and args.cmd in CODE_TYPES:
        out = _envelope(args.cmd, out)
    _emit(out)
    return 0


def _supabase_cmd(args):
    """push, pull and push-export. Exit 0 when all went, 1 when any row failed, 2 for missing settings or input."""
    try:
        _sb_config()  # settings first: a clear message and exit 2 when either is missing
        if args.cmd == "push":
            rows = _read_rows(args.file)
            if args.map:
                rows = apply_map(rows, load_arg(args.map, "map"))
            out = push(args.table, rows, args.on_conflict)
            _emit(out)
            return 1 if out["failed"] else 0
        if args.cmd == "pull":
            rows, out = pull(args.table, args.select, args.filter, args.order, args.limit)
            if rows is not None:
                with open(args.out, "w", encoding="utf-8") as fh:
                    json.dump(rows, fh, ensure_ascii=False, indent=1)
                out["out"] = args.out
            _emit(out)
            return 0 if rows is not None else 1
        out = push_export(args.run, load_arg(args.map, "map"))
        _emit(out)
        return 1 if any(v.get("failed") for v in out.values()) else 0
    except DbConfig as e:
        _emit({"error": str(e)})
        return 2
    except (InputError, OSError, ValueError) as e:
        key = os.environ.get("SUPABASE_ENGINE_KEY", "")
        _emit({"error": _sb_scrub(str(e), key)[:300]})
        return 2


hash = hash_domain  # noqa: A001  the command's name, for importers (engine_checks.hash)

if __name__ == "__main__":
    sys.exit(main())
