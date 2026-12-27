import hashlib
import json
import os
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import httpx

DEFAULT_BASE = "https://d2fx6o52qv8n2b.cloudfront.net"
IST = ZoneInfo("Asia/Kolkata")

class TMSClient:
    def __init__(self, api_key: str | None = None, base_url: str | None = None, rpm: int = 28):
        self.base_url = (base_url or os.getenv("TMS_BASE_URL") or DEFAULT_BASE).rstrip("/")
        self.api_key = api_key or os.getenv("TMS_API_KEY", "")
        self.min_interval = 60.0 / max(rpm, 1)
        self._last_req = 0.0

    def _pace(self) -> None:
        now = time.monotonic()
        wait = self.min_interval - (now - self._last_req)
        if wait > 0:
            time.sleep(wait)
        self._last_req = time.monotonic()

    def _request(self, method: str, path: str, *, params=None, json_body=None, idem_key: str | None = None, max_attempts: int = 4):
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if json_body is not None:
            headers["Content-Type"] = "application/json"
        if idem_key:
            headers["Idempotency-Key"] = idem_key

        last_err = None
        for attempt in range(max_attempts):
            self._pace()
            try:
                with httpx.Client(timeout=20.0) as client:
                    resp = client.request(method, f"{self.base_url}{path}", params=params, json=json_body, headers=headers)
                if resp.status_code == 429:
                    retry_after = float(resp.headers.get("Retry-After", "2"))
                    time.sleep(min(max(retry_after, 1.0), 15.0))
                    continue
                if resp.status_code >= 500:
                    time.sleep(min(0.8 * (2 ** attempt), 8.0))
                    continue
                data = resp.json() if resp.text else {}
                if isinstance(data, dict) and "error" in data and resp.status_code == 200:
                    time.sleep(min(0.8 * (2 ** attempt), 8.0))
                    continue
                resp.raise_for_status()
                return resp.status_code, data
            except Exception as exc:
                last_err = exc
                time.sleep(min(0.8 * (2 ** attempt), 8.0))
        raise RuntimeError(f"TMS request failed after retries ({method} {path}): {last_err}")

    def list_ndr(self, status: str = "open", page: int = 1, per_page: int = 50, awb: str | None = None) -> dict:
        params = {"status": status, "page": page, "per_page": per_page}
        if awb:
            params["awb"] = awb
        _, data = self._request("GET", "/v1/ndr", params=params)
        return data

    def get_shipment(self, awb: str) -> dict:
        _, data = self._request("GET", f"/v1/shipments/{awb}")
        return data

    def check_pincode(self, pincode: str) -> dict:
        _, data = self._request("GET", f"/v1/pincodes/{pincode}")
        return data

    def create_sandbox_ndr(self, reason_code: str, language: str, customer_name: str) -> dict:
        _, data = self._request("POST", "/v1/sandbox/ndr", json_body={
            "reason_code": reason_code,
            "language": language,
            "customer_name": customer_name,
        })
        return data

    @staticmethod
    def make_idem_key(awb: str, action: str, payload: dict) -> str:
        canon = json.dumps({"awb": awb, "action": action, "payload": payload}, sort_keys=True)
        return "ndr-" + hashlib.sha256(canon.encode()).hexdigest()[:32]

    @staticmethod
    def valid_ist_reattempt_date(date_str: str) -> tuple[bool, str]:
        try:
            target = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return False, "Use YYYY-MM-DD format."
        today_ist = datetime.now(IST).date()
        if target < today_ist or target > today_ist + timedelta(days=3):
            return False, f"Date must be between {today_ist} and {today_ist + timedelta(days=3)} (IST)."
        if target.weekday() == 6:
            return False, "Re-attempts cannot be scheduled on Sunday."
        return True, "ok"

    def write_action(self, awb: str, action: str, payload: dict, idem_key: str | None = None) -> tuple[int, dict]:
        path_map = {
            "reattempt": f"/v1/shipments/{awb}/reattempt",
            "address": f"/v1/shipments/{awb}/address",
            "payment-mode": f"/v1/shipments/{awb}/payment-mode",
            "rto": f"/v1/shipments/{awb}/rto",
            "opt-out": f"/v1/shipments/{awb}/opt-out",
        }
        if action not in path_map:
            raise ValueError(f"Unsupported TMS action: {action}")
        key = idem_key or self.make_idem_key(awb, action, payload)
        return self._request("POST", path_map[action], json_body=payload, idem_key=key)
