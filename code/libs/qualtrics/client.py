# client.py
from __future__ import annotations

import io
import json
import os
import re
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple, Set
import random
import requests

@dataclass(frozen=True)
class QualtricsConfig:
    api_token: str
    datacenter: str  # e.g., "eu1", "iad1", "yul1"
    base_url: Optional[str] = None  # override if needed

    @property
    def api_base(self) -> str:
        if self.base_url:
            return self.base_url.rstrip("/")
        return f"https://{self.datacenter}.qualtrics.com/API/v3"


class Qualtrics:
    """
    Minimal Qualtrics API helper for:
      - finding surveyId by survey name
      - exporting responses (JSON) and iterating them
      - extracting uploaded file IDs from responses
      - downloading uploaded files and saving to disk by responseId

    Notes:
      - Response export is job-based: start -> poll -> download file.
      - File Upload download requires (surveyId, responseId, fileId).
    """

    _FILE_ID_PATTERN = re.compile(r"\bF_[A-Za-z0-9]+\b")

    def __init__(
        self,
        config: QualtricsConfig,
        session: Optional[requests.Session] = None,
        timeout_s: int = 60,
    ) -> None:
        if not config.api_token.strip():
            raise ValueError("api_token is empty.")
        if not config.datacenter.strip() and not config.base_url:
            raise ValueError("datacenter is empty (or provide base_url).")

        self.config = config
        self.timeout_s = timeout_s
        self.session = session or requests.Session()
        self.session.headers.update(
            {"X-API-TOKEN": config.api_token, "Accept": "application/json"}
        )

    # -------------------------
    # Low-level HTTP
    # -------------------------
    # def _request(self, method: str, url: str, **kwargs) -> requests.Response:
    #     r = self.session.request(method, url, timeout=self.timeout_s, **kwargs)
    #     r.raise_for_status()
    #     return r
    def _request(self, method: str, url: str, **kwargs) -> requests.Response:
        """
        Retries transient Qualtrics failures (500/502/503/504, 429) with backoff.
        On error, raises with response body included for debugging (errorCode, requestId).
        """
        max_attempts = kwargs.pop("max_attempts", 6)
        base_sleep = kwargs.pop("base_sleep", 1.0)

        last_exc = None
        for attempt in range(1, max_attempts + 1):
            try:
                r = self.session.request(method, url, timeout=self.timeout_s, **kwargs)

                # Retry rate limit
                if r.status_code == 429:
                    retry_after = r.headers.get("Retry-After")
                    sleep_s = float(retry_after) if retry_after else base_sleep * (2 ** (attempt - 1))
                    time.sleep(sleep_s)
                    continue

                # Retry common transient server errors
                if r.status_code in (500, 502, 503, 504):
                    # small jitter helps avoid thundering herd
                    sleep_s = base_sleep * (2 ** (attempt - 1)) + random.random() * 0.25
                    if attempt < max_attempts:
                        time.sleep(sleep_s)
                        continue

                # Non-retriable or success: raise with body if needed
                if not r.ok:
                    body = r.text[:4000]  # keep it bounded
                    raise requests.HTTPError(
                        f"{r.status_code} error for {r.url}\nResponse body:\n{body}",
                        response=r,
                    )

                return r

            except (requests.Timeout, requests.ConnectionError) as e:
                last_exc = e
                sleep_s = base_sleep * (2 ** (attempt - 1)) + random.random() * 0.25
                if attempt < max_attempts:
                    time.sleep(sleep_s)
                    continue
                raise

        # Should not reach here
        if last_exc:
            raise last_exc
        raise RuntimeError("Request failed without exception.")

    def _get_json(self, url: str, **kwargs) -> Dict[str, Any]:
        return self._request("GET", url, **kwargs).json()

    def _post_json(self, url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self._request("POST", url, json=payload).json()

    # -------------------------
    # Survey discovery
    # -------------------------
    def find_survey_id_by_name(self, survey_name: str) -> str:
        """
        Exact match by name. If you want fuzzy matching, implement it explicitly.
        """
        if not survey_name.strip():
            raise ValueError("survey_name is empty.")

        url = f"{self.config.api_base}/surveys"
        params = {"pageSize": 100}

        while True:
            data = self._get_json(url, params=params)
            elements = (data.get("result") or {}).get("elements") or []
            for s in elements:
                if (s.get("name") or "").strip() == survey_name.strip():
                    return str(s["id"])

            next_page = (data.get("result") or {}).get("nextPage")
            if not next_page:
                break

            # Qualtrics returns an absolute nextPage URL
            url = next_page
            params = None

        raise ValueError(f"Survey not found by exact name match: {survey_name!r}")

    # -------------------------
    # Response export
    # -------------------------
    def start_response_export(
        self,
        survey_id: str,
        fmt: str = "json",
        payload_overrides: Optional[Dict[str, Any]] = None,
    ) -> str:
        url = f"{self.config.api_base}/surveys/{survey_id}/export-responses"
        payload: Dict[str, Any] = {"format": fmt}
        if payload_overrides:
            payload.update(payload_overrides)

        data = self._post_json(url, payload)
        return str(data["result"]["progressId"])

    def poll_export_until_complete(
        self,
        survey_id: str,
        progress_id: str,
        poll_interval_s: float = 2.0,
        max_wait_s: float = 15 * 60,
    ) -> str:
        """
        Returns export fileId when complete.
        """
        url = f"{self.config.api_base}/surveys/{survey_id}/export-responses/{progress_id}"
        t0 = time.time()

        while True:
            data = self._get_json(url)
            status = ((data.get("result") or {}).get("status") or "").lower()

            if status == "complete":
                return str(data["result"]["fileId"])
            if status == "failed":
                raise RuntimeError(f"Qualtrics export failed: {json.dumps(data)[:2000]}")
            if (time.time() - t0) > max_wait_s:
                raise TimeoutError(
                    f"Export not complete after {max_wait_s} seconds (status={status!r})."
                )

            time.sleep(poll_interval_s)

    def download_export_file(self, survey_id: str, file_id: str) -> bytes:
        """
        Downloads the exported responses file (typically a ZIP).
        """
        url = f"{self.config.api_base}/surveys/{survey_id}/export-responses/{file_id}/file"
        r = self._request("GET", url, stream=True)
        return r.content

    def iter_exported_responses_from_zip(self, zip_bytes: bytes) -> Iterable[Dict[str, Any]]:
        """
        Yields response objects from the ZIP content.

        Handles common export shapes:
          - JSON file: {"responses":[...]}
          - JSON file: [...]
          - JSONL/NDJSON
        """
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
        infos = [i for i in zf.infolist() if not i.is_dir() and i.file_size > 0]
        if not infos:
            return

        infos.sort(key=lambda i: i.file_size, reverse=True)
        data_name = infos[0].filename
        raw = zf.read(data_name)

        # JSON first
        try:
            obj = json.loads(raw.decode("utf-8"))
            if isinstance(obj, dict) and isinstance(obj.get("responses"), list):
                for resp in obj["responses"]:
                    if isinstance(resp, dict):
                        yield resp
                return
            if isinstance(obj, list):
                for resp in obj:
                    if isinstance(resp, dict):
                        yield resp
                return
        except Exception:
            pass

        # NDJSON fallback
        text = raw.decode("utf-8", errors="replace")
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                resp = json.loads(line)
                if isinstance(resp, dict):
                    yield resp
            except Exception:
                continue

    def export_responses_json(
        self,
        survey_id: str,
        payload_overrides: Optional[Dict[str, Any]] = None,
        poll_interval_s: float = 2.0,
        max_wait_s: float = 15 * 60,
    ) -> Iterable[Dict[str, Any]]:
        """
        High-level generator: starts export, waits, downloads, yields response dicts.
        """
        progress_id = self.start_response_export(
            survey_id=survey_id, fmt="json", payload_overrides=payload_overrides
        )
        file_id = self.poll_export_until_complete(
            survey_id=survey_id,
            progress_id=progress_id,
            poll_interval_s=poll_interval_s,
            max_wait_s=max_wait_s,
        )
        zip_bytes = self.download_export_file(survey_id=survey_id, file_id=file_id)
        yield from self.iter_exported_responses_from_zip(zip_bytes)

    # -------------------------
    # Uploaded file handling
    # -------------------------

    def extract_uploaded_file_ids(
        self,
        response_obj: Dict[str, Any],
        export_tag: str = "ND",
    ) -> List[str]:
        """
        Extract file IDs ONLY from the File Upload question identified by `export_tag`
        (Question Export Tag / label id), e.g. "ND".

        Handles common representations:
          - list[str] of fileIds
          - string containing fileIds
          - list[dict] or dict with fileId fields
        """
        if not export_tag or not export_tag.strip():
            raise ValueError("export_tag is empty.")

        # 1) Collect candidate values for this question from likely locations
        candidates: List[Any] = []

        # Most common: response_obj["values"] is a dict of question keys to values
        values = response_obj.get("values")
        if isinstance(values, dict):
            # exact key
            if export_tag in values:
                candidates.append(values[export_tag])
            # common variants for multi-part / multi-upload
            for k, v in values.items():
                if isinstance(k, str) and (k == export_tag or k.startswith(export_tag + "_")):
                    candidates.append(v)

        # Fallback: sometimes the keys are flat on the response object
        if export_tag in response_obj:
            candidates.append(response_obj[export_tag])
        for k, v in response_obj.items():
            if isinstance(k, str) and (k == export_tag or k.startswith(export_tag + "_")):
                candidates.append(v)

        # 2) Parse candidates into file IDs
        file_ids: Set[str] = set()
        for c in candidates:
            file_ids |= self._parse_file_upload_value_to_ids(c)

        return sorted(file_ids)

    def _parse_file_upload_value_to_ids(self, value: Any) -> Set[str]:
        """
        Converts one exported File Upload value into a set of Qualtrics file IDs.
        """
        out: Set[str] = set()

        if value is None:
            return out

        # Case A: list (could be list[str] or list[dict])
        if isinstance(value, list):
            for item in value:
                out |= self._parse_file_upload_value_to_ids(item)
            return out

        # Case B: dict with known keys
        if isinstance(value, dict):
            # common keys seen in some exports / metadata objects
            for key in ("fileId", "fileID", "id"):
                v = value.get(key)
                if isinstance(v, str):
                    out |= set(self._FILE_ID_PATTERN.findall(v))
            # also search the whole dict serialized (robust, still scoped to this question only)
            out |= set(self._FILE_ID_PATTERN.findall(json.dumps(value, ensure_ascii=False)))
            return out

        # Case C: string (often comma/semicolon separated, or embedded JSON string)
        if isinstance(value, str):
            out |= set(self._FILE_ID_PATTERN.findall(value))
            return out

        # Case D: anything else (numbers etc.) -> stringify and search
        out |= set(self._FILE_ID_PATTERN.findall(str(value)))
        return out

    def download_uploaded_file(
        self, survey_id: str, response_id: str, file_id: str
    ) -> Tuple[bytes, Optional[str]]:
        """
        Returns (file_bytes, filename_if_present).
        """
        url = (
            f"{self.config.api_base}/surveys/{survey_id}/responses/"
            f"{response_id}/uploaded-files/{file_id}"
        )
        r = self._request("GET", url, stream=True)

        cd = r.headers.get("Content-Disposition", "") or ""
        filename = None

        # Prefer plain filename="..."
        m = re.search(r'filename="([^"]+)"', cd, flags=re.IGNORECASE)
        if m:
            filename = m.group(1)
        else:
            # Fallback: filename=... (until semicolon)
            m = re.search(r"filename=([^;]+)", cd, flags=re.IGNORECASE)
            if m:
                filename = m.group(1).strip().strip('"')

        # (Optional) If plain filename is absent, fall back to RFC 5987 filename*=...
        if not filename:
            m = re.search(r"filename\*\s*=\s*utf-8''([^;]+)", cd, flags=re.IGNORECASE)
            if m:
                filename = m.group(1).strip().strip('"')

        return r.content, filename

        

    @staticmethod
    def _safe_filename(name: str) -> str:
        name = name.strip().replace("\\", "_").replace("/", "_")
        name = re.sub(r"[\x00-\x1f]+", "_", name)
        return name[:200]

    def get_answers_from_questions(self, responses: List[Dict[str, Any]], questions: List[str], kind: str = 'values', question_mapping: Dict[str, str] = None) -> Dict[str, Any]:

        if kind not in ('labels', 'values'):
            raise ValueError("kind must be 'labels' or 'values'.")
        
        results = {}
        for response in responses:
            answers = response.get(kind, {})
            response_id = response.get('responseId', None)
            results[response_id] = {}
            for question in questions:
                key = question_mapping.get(question, question) if question_mapping else question
                results[response_id][key] = answers.get(question, None)
            
        return results
    
    # def get_columns(
    #     self,
    #     survey_id: str,
    #     responses: Iterable[Dict[str, Any]],
    #     response_id_keys: Tuple[str, ...] = ("responseId", "ResponseID", "responseID"),
    #     reponses_to_skip: Optional[Set[str]] = None,
    #     columns: list = [],
    # ) -> int:
        
    #     for response_obj in responses:
    #         response_id = None
    #         for k in response_id_keys:
    #             if k in response_obj and response_obj.get(k):
    #                 response_id = str(response_obj.get(k))
    #                 break
    #         if not response_id:
    #             continue

    #         if reponses_to_skip and response_id in reponses_to_skip:
    #             # print(f"Skipping already downloaded responseId: {response_id}")
    #             continue

    #         if not columns or not len(columns) == 0:
    #             raise ValueError("columns is empty.")

    #         # 1) Collect candidate values for this question from likely locations
    #         candidates: List[Any] = []

    #         # Most common: response_obj["values"] is a dict of question keys to values
    #         values = response_obj.get("values")
    #         if isinstance(values, dict):
    #             # exact keys
    #             for col in columns:
    #                 if col in values:
    #                     candidates.append(values[col])
                
    #         # Fallback: sometimes the keys are flat on the response object
    #         for col in columns:
    #             if col in response_obj:
    #                 candidates.append(response_obj[col])
    #         for k, v in response_obj.items():
    #             for col in columns:
    #                 if (k == col):
    #                     candidates.append(v)
                    
    

    def save_uploaded_files_by_response_id(
        self,
        survey_id: str,
        responses: Iterable[Dict[str, Any]],
        out_dir: Path,
        response_id_keys: Tuple[str, ...] = ("responseId", "ResponseID", "responseID"),
        reponses_to_skip: Optional[Set[str]] = None,
        export_tag: str = "fileUpload",
    ) -> int:
        """
        Downloads all uploaded files found in each response and saves:

            out_dir/<responseId>/<original_filename or fileId>.bin

        Returns the number of files saved.
        """
        out_dir.mkdir(parents=True, exist_ok=True)
        saved = 0

        for r in responses:
            response_id = None
            for k in response_id_keys:
                if k in r and r.get(k):
                    response_id = str(r.get(k))
                    break
            if not response_id:
                continue

            if reponses_to_skip and response_id in reponses_to_skip:
                # print(f"Skipping already downloaded responseId: {response_id}")
                continue

            file_ids = self.extract_uploaded_file_ids(r, export_tag=export_tag)
            if not file_ids:
                continue

            resp_dir = out_dir / response_id
            resp_dir.mkdir(parents=True, exist_ok=True)

            for fid in file_ids:
                content, fname = self.download_uploaded_file(survey_id, response_id, fid)
                if not fname:
                    fname = f"{fid}.bin"
                path = resp_dir / self._safe_filename(fname)
                path.write_bytes(content)
                saved += 1

        return saved


# def config_from_env() -> QualtricsConfig:
#     """
#     Convenience for local runs.
#     """
#     token = os.environ.get("QUALTRICS_API_TOKEN", "").strip()
#     dc = os.environ.get("QUALTRICS_DATACENTER", "").strip()
#     base_url = os.environ.get("QUALTRICS_BASE_URL", "").strip() or None
#     return QualtricsConfig(api_token=token, datacenter=dc, base_url=base_url)
