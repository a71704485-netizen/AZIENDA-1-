import base64
import json
import os
import re
import time
from urllib.parse import quote

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding


GOOGLE_API = "https://sheets.googleapis.com/v4/spreadsheets"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
SHEETS_SCOPE = "https://www.googleapis.com/auth/spreadsheets"


class GoogleSheetsError(RuntimeError):
    pass


def normalize_spreadsheet_id(value):
    value = str(value or "").strip()
    if value.startswith("https://docs.google.com/spreadsheets/"):
        match = re.search(r"/spreadsheets/d/([A-Za-z0-9_-]+)", value)
        value = match.group(1) if match else ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,200}", value):
        raise ValueError("Enter a valid Google Sheets spreadsheet ID or URL")
    return value


def parse_sheet_values(values):
    if not values:
        return [], []
    headers = [str(value).strip() for value in values[0]]
    records = []
    for row_number, values_row in enumerate(values[1:], start=2):
        row = {
            header: values_row[index] if index < len(values_row) else ""
            for index, header in enumerate(headers)
            if header
        }
        if any(value not in ("", None) for value in row.values()):
            records.append((row_number, row))
    if len(records) > 5000:
        raise ValueError("A worksheet import may contain at most 5,000 non-empty records")
    return headers, records


def map_sheet_row(headers, row, allowed_fields):
    normalized_fields = {field.casefold(): field for field in allowed_fields}
    mapped = {}
    unknown_headers = []
    for header in headers:
        field = normalized_fields.get(header.strip().casefold())
        if not header.strip():
            continue
        if field:
            mapped[field] = row.get(header, "")
        else:
            unknown_headers.append(header)
    return mapped, unknown_headers


def contains_formula(values):
    return any(
        isinstance(value, str) and value.lstrip().startswith("=")
        for value in values
    )


def _b64url(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _service_account():
    raw = os.environ.get("GOOGLE_SHEETS_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        raise GoogleSheetsError("Google Sheets service account is not configured on the server")
    try:
        account = json.loads(raw)
        if (
            not isinstance(account, dict)
            or not isinstance(account.get("client_email"), str)
            or not account["client_email"].strip()
            or not isinstance(account.get("private_key"), str)
            or not account["private_key"].strip()
        ):
            raise ValueError("Missing service account identity")
        return account
    except (json.JSONDecodeError, ValueError) as error:
        raise GoogleSheetsError("Google Sheets service account configuration is invalid") from error


def _access_token():
    account = _service_account()
    now = int(time.time())
    header = _b64url(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode())
    claims = _b64url(json.dumps({
        "iss": account["client_email"],
        "scope": SHEETS_SCOPE,
        "aud": account.get("token_uri") or GOOGLE_TOKEN_URL,
        "iat": now,
        "exp": now + 3600,
    }, separators=(",", ":")).encode())
    unsigned = f"{header}.{claims}".encode()
    try:
        private_key = serialization.load_pem_private_key(
            account["private_key"].encode(), password=None,
        )
        signature = private_key.sign(unsigned, padding.PKCS1v15(), hashes.SHA256())
    except (TypeError, ValueError) as error:
        raise GoogleSheetsError("Google Sheets service account private key is invalid") from error
    assertion = f"{unsigned.decode()}.{_b64url(signature)}"
    try:
        response = requests.post(
            account.get("token_uri") or GOOGLE_TOKEN_URL,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
            timeout=20,
        )
        response.raise_for_status()
        token_response = response.json()
        token = token_response.get("access_token") if isinstance(token_response, dict) else None
        if not token:
            raise GoogleSheetsError("Google did not return an access token")
        return token
    except requests.RequestException as error:
        raise GoogleSheetsError("Could not authenticate with Google Sheets") from error
    except ValueError as error:
        raise GoogleSheetsError("Google returned an invalid authentication response") from error


class GoogleSheetsClient:
    def __init__(self, spreadsheet_id):
        self.spreadsheet_id = normalize_spreadsheet_id(spreadsheet_id)
        self.token = _access_token()

    def _request(self, method, path, *, params=None, body=None):
        url = f"{GOOGLE_API}/{quote(self.spreadsheet_id, safe='')}{path}"
        try:
            response = requests.request(
                method,
                url,
                headers={"Authorization": f"Bearer {self.token}"},
                params=params,
                json=body,
                timeout=30,
            )
            response.raise_for_status()
            return response.json() if response.content else {}
        except requests.HTTPError as error:
            status = error.response.status_code if error.response is not None else "unknown"
            raise GoogleSheetsError(f"Google Sheets request failed (HTTP {status})") from error
        except requests.RequestException as error:
            raise GoogleSheetsError("Could not communicate with Google Sheets") from error
        except ValueError as error:
            raise GoogleSheetsError("Google Sheets returned an invalid response") from error

    def metadata(self):
        return self._request("GET", "", params={"fields": "spreadsheetId,properties.title,sheets.properties"})

    def values(self, sheet_title):
        escaped = "'" + str(sheet_title).replace("'", "''") + "'!A:ZZ"
        return self._request(
            "GET",
            f"/values/{quote(escaped, safe='')}",
            params={"valueRenderOption": "FORMULA"},
        )

    def update_values(self, data):
        return self._request(
            "POST",
            "/values:batchUpdate",
            body={"valueInputOption": "RAW", "data": data},
        )
