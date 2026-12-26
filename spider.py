"""Internet Archive 合法影视资源适配（FongMi TV / CatVodSpider Python 爬虫）。

只使用 Internet Archive 官方公开 API：
- 搜索：https://archive.org/advancedsearch.php
- 详情：https://archive.org/metadata/<identifier>
- 播放：https://archive.org/download/<identifier>/<file>
- 海报：https://archive.org/services/img/<identifier>

筛选策略：只查公版电影合集（feature_films 等），并在详情页展示
licenseurl / rights 字段，方便核对授权。商用前请逐件确认权利状态。
"""

import json
import re
from urllib.parse import quote, urlencode

try:
    from base.spider import Spider as BaseSpider
except Exception:  # 本地调试时没有 TV 运行时，用标准库兜底
    import urllib.request

    class _Net:
        @staticmethod
        def json(url):
            req = urllib.request.Request(url, headers={"User-Agent": "IA-TVBox-Spider/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))

    class BaseSpider:  # type: ignore
        def __init__(self):
            self.net = _Net()

        @staticmethod
        def page(items, pg, size):
            pg = max(1, int(pg or 1))
            total = len(items)
            start = (pg - 1) * size
            return {
                "list": items[start:start + size],
                "page": pg,
                "pagecount": max(1, (total + size - 1) // size),
                "limit": size,
                "total": total,
            }


API = "https://archive.org"
PAGE_SIZE = 24

# 公版/开放授权为主的电影合集（Internet Archive 官方 collection）
CATEGORIES = [
    ("feature_films", "公版电影"),
    ("Film_Noir", "黑色电影"),
    ("silent_films", "默片"),
    ("classic_cartoons", "经典动画"),
    ("SciFi_Horror", "科幻恐怖"),
    ("Comedy_Films", "喜剧"),
]
COLLECTION_QUERY = "(" + " OR ".join("collection:%s" % c for c, _ in CATEGORIES) + ")"

VIDEO_EXTS = (".mp4", ".m4v", ".mkv", ".webm", ".ogv", ".mov", ".avi")
SUB_EXTS = (".srt", ".vtt")


def _text(value):
    if isinstance(value, list):
        return "、".join(str(v) for v in value if v)
    return str(value or "")


def _safe_label(value):
    return str(value or "").replace("$", "＄").replace("#", "＃").strip()


class Spider(BaseSpider):
    def init(self, extend=""):
        self.options = {}
        if isinstance(extend, dict):
            self.options = extend
        if isinstance(extend, str) and extend.strip():
            try:
                parsed = json.loads(extend)
                if isinstance(parsed, dict):
                    self.options = parsed
            except json.JSONDecodeError:
                pass
        # ext.page_size 可调每页数量；ext.strict_license=1 时只保留
        # licenseurl 明确为公版/CC 的条目（数量会明显减少）。
        self.page_size = int(self.options.get("page_size") or PAGE_SIZE)
        self.strict_license = bool(self.options.get("strict_license"))

    # ---------- 基础请求 ----------
    def _get_json(self, url):
        try:
            return self.net.json(url, {
                "timeout": 20000,
                "callTimeout": 30000,
                "headers": {"User-Agent": "IA-TVBox-Spider/1.0"},
            })
        except TypeError:
            return self.net.json(url)

    def _search(self, query, pg):
        params = [
            ("q", query),
            ("fl[]", "identifier"),
            ("fl[]", "title"),
            ("fl[]", "year"),
            ("fl[]", "creator"),
            ("fl[]", "licenseurl"),
            ("sort[]", "downloads desc"),
            ("rows", str(self.page_size)),
            ("page", str(max(1, int(pg or 1)))),
            ("output", "json"),
        ]
        url = API + "/advancedsearch.php?" + urlencode(params)
        try:
            data = self._get_json(url)
        except Exception as error:
            print("[IA-Movie] search failed:", type(error).__name__, error)
            return {
                "list": [], "page": max(1, int(pg or 1)), "pagecount": 1,
                "limit": self.page_size, "total": 0,
                "msg": "连不上 archive.org（%s），请检查网络或稍后再试" % type(error).__name__,
            }
        if isinstance(data, (str, bytes)):
            try:
                data = json.loads(data)
            except Exception:
                data = {}
        if not isinstance(data, dict):
            print("[IA-Movie] unexpected API response type:", type(data).__name__)
            data = {}
        response = data.get("response") or {}
        docs = response.get("docs") or []
        print("[IA-Movie] query=%s docs=%d numFound=%s" % (query, len(docs), response.get("numFound")))
        if self.strict_license:
            docs = [d for d in docs if self._open_license(d.get("licenseurl"))]
        items = [self._card(d) for d in docs if d.get("identifier")]
        total = int(response.get("numFound") or len(items))
        return {
            "list": items,
            "page": max(1, int(pg or 1)),
            "pagecount": max(1, (total + self.page_size - 1) // self.page_size),
            "limit": self.page_size,
            "total": total,
        }

    @staticmethod
    def _open_license(licenseurl):
        text = str(licenseurl or "").lower()
        return "publicdomain" in text or "creativecommons.org" in text

    @staticmethod
    def _card(doc):
        identifier = str(doc["identifier"])
        year = _text(doc.get("year"))[:4]
        remark = "公版/开放授权" if Spider._open_license(doc.get("licenseurl")) else "IA 公版合集"
        return {
            "vod_id": identifier,
            "vod_name": _text(doc.get("title")) or identifier,
            "vod_pic": "%s/services/img/%s" % (API, quote(identifier, safe="")),
            "vod_remarks": remark,
            "vod_year": year,
        }

    # ---------- TV 接口 ----------
    def homeContent(self, filter):
        return {
            "class": [
                {"type_id": cid, "type_name": name} for cid, name in CATEGORIES
            ]
        }

    def homeVideoContent(self):
        query = "mediatype:movies AND collection:feature_films"
        return {"list": self._search(query, 1)["list"][:12]}

    def categoryContent(self, tid, pg, filter, extend):
        collection = tid if tid in dict(CATEGORIES) else "feature_films"
        query = "mediatype:movies AND collection:%s" % collection
        return self._search(query, pg)

    def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": 1, "pagecount": 1, "limit": self.page_size, "total": 0}
        # 转义 Lucene 特殊字符，避免查询语法被破坏
        escaped = re.sub(r'([+\-!(){}[\]^"~*?:\\/])', r"\\\1", keyword)
        query = (
            "mediatype:movies AND %s AND (title:(%s) OR creator:(%s))"
            % (COLLECTION_QUERY, escaped, escaped)
        )
        return self._search(query, pg)

    def detailContent(self, ids):
        items = []
        for identifier in ids:
            identifier = str(identifier).strip()
            data = self._get_json("%s/metadata/%s" % (API, quote(identifier, safe="")))
            metadata = data.get("metadata") or {}
            files = data.get("files") or []

            videos = []
            subs = []
            for f in files:
                name = str(f.get("name") or "")
                lower = name.lower()
                if lower.endswith(VIDEO_EXTS):
                    # 跳过明显的预告/样片文件
                    if any(tag in lower for tag in ("trailer", "sample", "preview")):
                        continue
                    try:
                        size = int(f.get("size") or 0)
                    except (TypeError, ValueError):
                        size = 0
                    videos.append((size, name, f))
                elif lower.endswith(SUB_EXTS):
                    subs.append(name)

            videos.sort(key=lambda x: x[0], reverse=True)
            episodes = []
            for size, name, f in videos:
                height = f.get("height") or ""
                fmt = str(f.get("format") or name.rsplit(".", 1)[-1].upper())
                label = fmt + (" %sp" % height if height else "")
                if size:
                    label += " %.0fMB" % (size / 1024 / 1024)
                url = "%s/download/%s/%s" % (
                    API,
                    quote(identifier, safe=""),
                    quote(name, safe="/"),
                )
                episodes.append("%s$%s" % (_safe_label(label), url))

            licenseurl = _text(metadata.get("licenseurl"))
            rights = _text(metadata.get("rights"))
            content = _text(metadata.get("description"))
            if licenseurl or rights:
                content = (content + "\n授权：" + (licenseurl or rights)).strip()

            item = self._card({
                "identifier": identifier,
                "title": metadata.get("title"),
                "year": metadata.get("year") or metadata.get("date"),
                "licenseurl": licenseurl,
            })
            item.update({
                "type_name": _text(metadata.get("subject"))[:60],
                "vod_year": _text(metadata.get("year") or metadata.get("date"))[:4],
                "vod_director": _text(metadata.get("director")),
                "vod_actor": _text(metadata.get("creator")),
                "vod_content": content,
                "vod_play_from": "Internet Archive",
                "vod_play_url": "#".join(episodes),
            })
            if subs:
                item["_subs"] = [
                    {
                        "name": name,
                        "url": "%s/download/%s/%s" % (
                            API, quote(identifier, safe=""), quote(name, safe="/")),
                        "lang": "",
                        "format": name.rsplit(".", 1)[-1],
                    }
                    for name in subs
                ]
            items.append(item)
        return {"list": items}

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if not url.startswith(API + "/download/"):
            return {"parse": 0, "msg": "无效的播放地址"}
        return {"parse": 0, "jx": 0, "url": url, "header": {"User-Agent": "IA-TVBox-Spider/1.0"}}
