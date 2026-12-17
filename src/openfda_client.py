"""openFDA Drug Adverse Event API 클라이언트 — 신고 건수 조회와 응답 캐시.

표준 라이브러리만 씁니다.

세는 값은 질의에 걸린 **신고 건수**(`meta.results.total`) 하나입니다.
openFDA 는 결과가 0건이면 HTTP 404 를 줍니다. 이것은 오류가 아니라 "0건"이므로 0 으로 바꿔 돌려줍니다.
오류와 0건을 구분하기 위해 캐시 파일에 `http_status` 를 같이 남깁니다.

날짜 집계
--------
`count=<날짜필드>` 는 값 집계와 다르게 움직입니다. `limit` 를 같이 보내면 403 이고, 결과의
키가 `term` 이 아니라 `time` 입니다. `date_counts()` 가 그 둘을 처리합니다. `terms()` 는
그대로 둡니다 - 캐시 키를 바꾸면 받아 둔 질의가 전부 무효가 되기 때문입니다.

캐시
----
질의 문자열의 sha256 앞 16자를 파일명으로 `data/cache/<hash>.json` 에 저장합니다.
한 번 받은 질의는 다시 네트워크를 타지 않습니다. 그래서

* 두 번째 실행은 네트워크 없이 끝나고, 같은 수치가 나옵니다.
* FAERS 는 매일 누적되므로, 캐시를 지우고 다시 받으면 수치가 달라집니다.
  수집일을 캐시와 `results/metadata.json` 양쪽에 남겨 어느 시점의 DB 인지 알 수 있게 합니다.

호출 제한
--------
API 키 없이 분당 240회 · 일 1,000회. 호출 사이에 `MIN_INTERVAL` 초를 둡니다.
429/5xx 는 지수적으로 기다렸다가 최대 `MAX_RETRY` 회 다시 시도합니다.
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://api.fda.gov/drug/event.json"
USER_AGENT = "glp1-faers-signal-detection/1.0 (+openFDA public API)"
MIN_INTERVAL = 0.30     # 초. 분당 240회 제한의 절반 수준
MAX_RETRY = 4
TIMEOUT = 90


class OpenFDAError(RuntimeError):
    pass


def cache_key(search: str) -> str:
    return hashlib.sha256(search.encode("utf-8")).hexdigest()[:16]


class OpenFDAClient:
    def __init__(self, cache_dir: str | Path, offline: bool = False):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.offline = offline
        self.n_http = 0         # 이번 실행에서 실제로 네트워크를 탄 횟수
        self.n_cached = 0
        self.last_updated: str | None = None    # API 가 알려주는 DB 갱신일
        self._last_call = 0.0

    # ------------------------------------------------------------------ 공개

    def count(self, search: str) -> int:
        """`search` 질의에 걸린 신고 건수. 캐시가 있으면 캐시에서 읽는다."""
        rec = self._load(search)
        if rec is None:
            if self.offline:
                raise OpenFDAError(
                    f"캐시에 없는 질의인데 offline 모드다: {search}\n"
                    f"  (파일: {self._path(search)})")
            rec = self._fetch(search)
            self._save(search, rec)
            self.n_http += 1
        else:
            self.n_cached += 1
        if rec.get("api_last_updated"):
            self.last_updated = rec["api_last_updated"]
        return int(rec["total"])

    def terms(self, search: str, field: str, limit: int = 25) -> list[dict]:
        """`search` 안에서 `field` 값별 신고 건수. [{"term":..., "count":...}, ...]

        데이터 점검용입니다. 2x2 집계에는 쓰지 않습니다.
        """
        key = f"{search} ||count={field} ||limit={limit}"
        rec = self._load(key)
        if rec is None:
            if self.offline:
                raise OpenFDAError(f"캐시에 없는 집계인데 offline 모드다: {key}")
            rec = self._fetch_terms(search, field, limit, key)
            self._save(key, rec)
            self.n_http += 1
        else:
            self.n_cached += 1
        if rec.get("api_last_updated"):
            self.last_updated = rec["api_last_updated"]
        return rec["terms"]

    def date_counts(self, search: str, field: str = "receivedate") -> list[dict]:
        """`search` 안에서 날짜 필드별 신고 건수. [{"date":"20260423","count":N}, ...]

        날짜 집계는 값 집계와 두 군데가 다릅니다. 직접 던져 보고 알았습니다 (SPEC_변화 4절).

        * **`limit` 를 같이 보내면 HTTP 403 입니다.** 빼야 합니다. 빼도 전 기간을 다 줍니다.
        * 결과의 키가 `term` 이 아니라 **`time`** 입니다.

        그래서 `terms()` 를 고치지 않고 따로 둡니다. `terms()` 의 캐시 키를 바꾸면 이미
        받아 둔 질의가 전부 무효가 됩니다.
        """
        key = f"{search} ||date_count={field}"
        rec = self._load(key)
        if rec is None:
            if self.offline:
                raise OpenFDAError(f"캐시에 없는 날짜 집계인데 offline 모드다: {key}")
            rec = self._fetch_date_counts(search, field, key)
            self._save(key, rec)
            self.n_http += 1
        else:
            self.n_cached += 1
        if rec.get("api_last_updated"):
            self.last_updated = rec["api_last_updated"]
        return rec["dates"]

    def _fetch_date_counts(self, search: str, field: str, key: str) -> dict:
        params = {"count": field}
        if search:
            params["search"] = search
        url = BASE_URL + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        delay = 2.0
        for attempt in range(1, MAX_RETRY + 1):
            self._throttle()
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                return {
                    "search": key,
                    "query": search,
                    "count_field": field,
                    "dates": [{"date": str(r["time"]), "count": int(r["count"])}
                              for r in body.get("results", [])],
                    "http_status": 200,
                    "api_last_updated": body.get("meta", {}).get("last_updated"),
                    "fetched_at": _now(),
                }
            except urllib.error.HTTPError as e:
                if e.code == 404:                      # 0건
                    return {"search": key, "query": search, "count_field": field,
                            "dates": [], "http_status": 404,
                            "api_last_updated": None, "fetched_at": _now()}
                if e.code in (429, 500, 502, 503, 504) and attempt < MAX_RETRY:
                    time.sleep(delay); delay *= 2; continue
                raise OpenFDAError(f"HTTP {e.code} / {key}") from e
            except (urllib.error.URLError, TimeoutError):
                if attempt < MAX_RETRY:
                    time.sleep(delay); delay *= 2; continue
                raise OpenFDAError(f"네트워크 실패 / {key}")
        raise OpenFDAError(f"재시도 소진 / {key}")

    # ------------------------------------------------------------------ 내부

    def _fetch_terms(self, search: str, field: str, limit: int, key: str) -> dict:
        params = {"search": search, "count": field, "limit": limit}
        url = BASE_URL + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        delay = 2.0
        for attempt in range(1, MAX_RETRY + 1):
            self._throttle()
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                return {
                    "search": key,
                    "query": search,
                    "count_field": field,
                    "terms": [{"term": str(t["term"]), "count": int(t["count"])}
                              for t in body.get("results", [])],
                    "http_status": 200,
                    "api_last_updated": body.get("meta", {}).get("last_updated"),
                    "fetched_at": _now(),
                }
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return {"search": key, "query": search, "count_field": field,
                            "terms": [], "http_status": 404,
                            "api_last_updated": None, "fetched_at": _now()}
                if e.code in (429, 500, 502, 503, 504) and attempt < MAX_RETRY:
                    time.sleep(delay); delay *= 2; continue
                raise OpenFDAError(f"HTTP {e.code} / {key}") from e
            except (urllib.error.URLError, TimeoutError):
                if attempt < MAX_RETRY:
                    time.sleep(delay); delay *= 2; continue
                raise OpenFDAError(f"네트워크 실패 / {key}")
        raise OpenFDAError(f"재시도 소진 / {key}")

    def _path(self, search: str) -> Path:
        return self.cache_dir / f"{cache_key(search)}.json"

    def _load(self, search: str) -> dict | None:
        p = self._path(search)
        if not p.exists():
            return None
        rec = json.loads(p.read_text(encoding="utf-8"))
        if rec.get("search") != search:          # 해시 충돌 방어
            raise OpenFDAError(f"캐시 파일의 질의가 다르다: {p}")
        return rec

    def _save(self, search: str, rec: dict) -> None:
        self._path(search).write_text(
            json.dumps(rec, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8", newline="\n")

    def _throttle(self) -> None:
        gap = time.monotonic() - self._last_call
        if gap < MIN_INTERVAL:
            time.sleep(MIN_INTERVAL - gap)
        self._last_call = time.monotonic()

    def _fetch(self, search: str) -> dict:
        url = BASE_URL + "?" + urllib.parse.urlencode({"search": search, "limit": 1})
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        delay = 2.0
        for attempt in range(1, MAX_RETRY + 1):
            self._throttle()
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                meta = body.get("meta", {})
                return {
                    "search": search,
                    "total": int(meta.get("results", {}).get("total", 0)),
                    "http_status": 200,
                    "api_last_updated": meta.get("last_updated"),
                    "fetched_at": _now(),
                }
            except urllib.error.HTTPError as e:
                if e.code == 404:        # 결과 0건
                    return {
                        "search": search,
                        "total": 0,
                        "http_status": 404,
                        "api_last_updated": None,
                        "fetched_at": _now(),
                    }
                if e.code in (429, 500, 502, 503, 504) and attempt < MAX_RETRY:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise OpenFDAError(f"HTTP {e.code} / {search}") from e
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < MAX_RETRY:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise OpenFDAError(f"네트워크 실패 / {search}") from e
        raise OpenFDAError(f"재시도 소진 / {search}")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- 질의 문자열 만들기

def q_and(*parts: str) -> str:
    return " AND ".join(f"({p})" for p in parts if p)


def q_or_field(field: str, values) -> str:
    """같은 필드에 여러 값을 OR 로 묶는다. 신고 단위 OR 이므로 중복 집계가 없다."""
    vals = list(values)
    if not vals:
        raise ValueError("빈 목록")
    return " OR ".join(f'{field}:"{v}"' for v in vals)


def q_not_field(field: str, values) -> str:
    """해당 값들이 **없는** 신고. openFDA 는 `NOT` 을 지원한다."""
    return " AND ".join(f'NOT ({field}:"{v}")' for v in values)
