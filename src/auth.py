# -*- coding: utf-8 -*-
"""Microsoft and Yggdrasil authentication for Minecraft Java accounts."""
import json
import base64
import binascii
import hashlib
import hmac
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from dataclasses import dataclass, field
from typing import Callable, Optional
from urllib.parse import urlparse

from src.download.cancellation import TaskCancelled


class AuthenticationError(Exception):
    """Authentication failed or the account is not entitled to launch Minecraft."""


def _require_secure_url(url: str, description: str):
    parsed = urlparse(url)
    if parsed.scheme != "https" and not (
        parsed.scheme == "http"
        and parsed.hostname in ("localhost", "127.0.0.1", "::1")
    ):
        raise AuthenticationError(
            f"{description} must use HTTPS (HTTP is allowed only on localhost)"
        )


@dataclass
class AuthSession:
    username: str
    uuid: str
    access_token: str
    user_type: str
    auth_type: str
    user_properties: str = "{}"
    xuid: str = ""
    client_id: str = ""
    yggdrasil_server: str = ""
    refresh_token: str = field(default="", repr=False)
    expires_at: float = 0


def _request_json(url: str, payload: dict = None, bearer: str = "",
                  method: str = "POST", timeout: float = 30) -> dict:
    headers = {"Accept": "application/json", "User-Agent": "MinecraftToolbox/0.1"}
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        message = ""
        try:
            result = json.loads(detail)
            if isinstance(result, dict):
                message = (
                    result.get("errorMessage")
                    or result.get("error_description")
                    or result.get("Message")
                    or result.get("error")
                    or ""
                )
                if result.get("XErr"):
                    message = f"{message} (Xbox error {result['XErr']})".strip()
        except ValueError:
            pass
        endpoint = urllib.parse.urlsplit(url)
        location = f"{endpoint.hostname}{endpoint.path}"
        raise AuthenticationError(
            f"Authentication request to {location} failed ({error.code}): "
            f"{message or detail or error.reason}"
        )
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise AuthenticationError(f"Could not reach authentication service: {error}")
    if not data:
        return {}
    try:
        result = json.loads(data)
    except ValueError as error:
        raise AuthenticationError(f"Authentication service returned invalid JSON: {error}")
    if not isinstance(result, dict):
        raise AuthenticationError("Authentication service returned an invalid response")
    return result


def _request_form(url: str, payload: dict, timeout: float = 30,
                  allow_oauth_error: bool = False,
                  service_name: str = "Microsoft sign-in") -> dict:
    body = urllib.parse.urlencode(payload).encode("ascii")
    request = urllib.request.Request(
        url,
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "MinecraftToolbox/0.1",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        try:
            result = json.loads(detail)
            if allow_oauth_error and result.get("error"):
                return result
            message = result.get("error_description") or result.get("error") or detail
        except ValueError:
            message = detail
        raise AuthenticationError(f"{service_name} failed: {message}")
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise AuthenticationError(f"Could not reach {service_name}: {error}")
    try:
        result = json.loads(data)
    except ValueError as error:
        raise AuthenticationError(f"{service_name} returned invalid JSON: {error}")
    if "error" in result and not allow_oauth_error:
        raise AuthenticationError(
            result.get("error_description") or result["error"]
        )
    return result


def microsoft_login(client_id: str, progress: Optional[Callable] = None,
                    cancellation=None, request_json=_request_json,
                    request_form=_request_form, open_browser=webbrowser.open,
                    sleeper=time.sleep) -> AuthSession:
    client_id = client_id.strip()
    if not client_id:
        raise AuthenticationError(
            "Enter a Microsoft Entra application client ID on the Home page before signing in."
        )
    report = progress or (lambda *_: None)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).decode("ascii").rstrip("=")
    state = secrets.token_urlsafe(32)
    callback_result = []

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            callback = urllib.parse.urlsplit(self.path)
            parameters = urllib.parse.parse_qs(callback.query)
            states = parameters.get("state", [])
            if callback.path != "/" or len(states) != 1 or not hmac.compare_digest(
                states[0], state
            ):
                self.send_error(400, "Invalid OAuth callback")
                return

            codes = parameters.get("code", [])
            errors = parameters.get("error", [])
            descriptions = parameters.get("error_description", [])
            if len(codes) == 1 and not errors:
                callback_result.append({"code": codes[0]})
                message = "Microsoft sign-in complete. You can close this window."
            elif len(errors) == 1 and not codes:
                callback_result.append({
                    "error": errors[0],
                    "error_description": descriptions[0] if descriptions else "",
                })
                message = "Microsoft sign-in was not completed. You can close this window."
            else:
                self.send_error(400, "Invalid OAuth response")
                return

            body = (
                "<!doctype html><html><meta charset=utf-8><title>MinecraftToolbox</title>"
                f"<body>{message}</body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format, *_args):
            return

    try:
        callback_server = HTTPServer(("localhost", 0), CallbackHandler)
    except OSError as error:
        raise AuthenticationError(f"Could not start Microsoft sign-in callback: {error}")
    callback_server.timeout = 0.5
    redirect_uri = f"http://localhost:{callback_server.server_port}"
    authorization_url = "https://login.microsoftonline.com/consumers/oauth2/v2.0/authorize"
    query = urllib.parse.urlencode({
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "response_mode": "query",
        "scope": "XboxLive.signin offline_access",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    report("Opening Microsoft sign-in in your browser...", 0, 0)
    try:
        if not open_browser(f"{authorization_url}?{query}"):
            raise AuthenticationError("Could not open a browser for Microsoft sign-in")
        deadline = time.monotonic() + 300
        while not callback_result and time.monotonic() < deadline:
            if cancellation:
                cancellation.check()
            callback_server.handle_request()
    finally:
        callback_server.server_close()

    if not callback_result:
        raise AuthenticationError("Microsoft sign-in timed out")
    result = callback_result[0]
    if "error" in result:
        description = result["error_description"] or result["error"]
        raise AuthenticationError(f"Microsoft sign-in failed: {description}")
    token = request_form(
        "https://login.microsoftonline.com/consumers/oauth2/v2.0/token",
        {
            "client_id": client_id,
            "grant_type": "authorization_code",
            "code": result["code"],
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
            "scope": "XboxLive.signin offline_access",
        },
    )

    return _minecraft_session_from_token(token, client_id, report, request_json)


def _minecraft_session_from_token(token: dict, client_id: str, report: Callable,
                                  request_json: Callable) -> AuthSession:
    report("Verifying Xbox account...", 0, 0)
    xbox = request_json(
        "https://user.auth.xboxlive.com/user/authenticate",
        {
            "Properties": {
                "AuthMethod": "RPS",
                "SiteName": "user.auth.xboxlive.com",
                "RpsTicket": "d=" + token["access_token"],
            },
            "RelyingParty": "http://auth.xboxlive.com",
            "TokenType": "JWT",
        },
    )
    xsts = request_json(
        "https://xsts.auth.xboxlive.com/xsts/authorize",
        {
            "Properties": {
                "SandboxId": "RETAIL",
                "UserTokens": [xbox.get("Token", "")],
            },
            "RelyingParty": "rp://api.minecraftservices.com/",
            "TokenType": "JWT",
        },
    )
    claims = xsts.get("DisplayClaims", {}).get("xui", [])
    if not claims:
        raise AuthenticationError("Xbox XSTS response did not contain user claims")
    user_hash = claims[0].get("uhs", "")
    xuid = claims[0].get("xid", "")
    if not user_hash or not xsts.get("Token"):
        raise AuthenticationError("Xbox XSTS response was incomplete")

    minecraft = request_json(
        "https://api.minecraftservices.com/authentication/login_with_xbox",
        {"identityToken": f"XBL3.0 x={user_hash};{xsts['Token']}"},
    )
    mc_access_token = minecraft.get("access_token")
    if not mc_access_token:
        raise AuthenticationError("Minecraft Services did not return an access token")
    entitlements = request_json(
        "https://api.minecraftservices.com/entitlements/mcstore",
        None,
        bearer=mc_access_token,
        method="GET",
    )
    if not entitlements.get("items"):
        raise AuthenticationError("This Microsoft account does not own Minecraft Java Edition")
    profile = request_json(
        "https://api.minecraftservices.com/minecraft/profile",
        None,
        bearer=mc_access_token,
        method="GET",
    )
    if not profile.get("id") or not profile.get("name"):
        raise AuthenticationError("No Minecraft Java profile is associated with this account")
    report(f"Signed in as {profile['name']}", 1, 1)
    return AuthSession(
        username=profile["name"],
        uuid=profile["id"],
        access_token=mc_access_token,
        user_type="msa",
        auth_type="microsoft",
        xuid=xuid,
        client_id=client_id,
        refresh_token=token.get("refresh_token", ""),
        expires_at=time.time() + int(minecraft.get("expires_in", 0)),
    )


def refresh_microsoft_session(session: AuthSession, cancellation=None) -> AuthSession:
    if not session.refresh_token:
        raise AuthenticationError("Microsoft session expired; sign in again")
    if cancellation:
        cancellation.check()
    token = _request_form(
        "https://login.microsoftonline.com/consumers/oauth2/v2.0/token",
        {
            "client_id": session.client_id,
            "grant_type": "refresh_token",
            "refresh_token": session.refresh_token,
            "scope": "XboxLive.signin offline_access",
        },
    )
    refreshed = _minecraft_session_from_token(
        token, session.client_id, lambda *_: None, _request_json
    )
    refreshed.refresh_token = token.get("refresh_token", session.refresh_token)
    return refreshed


def yggdrasil_login(server_url: str, username: str, password: str,
                    progress: Optional[Callable] = None,
                    cancellation=None) -> AuthSession:
    server_url = server_url.strip().rstrip("/")
    parsed_url = urlparse(server_url)
    if parsed_url.scheme != "https" and not (
        parsed_url.scheme == "http" and parsed_url.hostname in ("localhost", "127.0.0.1", "::1")
    ):
        raise AuthenticationError("Yggdrasil server must use HTTPS (HTTP is allowed only on localhost)")
    if not username.strip() or not password:
        raise AuthenticationError("Enter your Yggdrasil username and password")
    if cancellation:
        cancellation.check()
    (progress or (lambda *_: None))("Signing in to Yggdrasil server...", 0, 0)
    response = _request_json(
        server_url + "/authserver/authenticate",
        {
            "agent": {"name": "Minecraft", "version": 1},
            "username": username.strip(),
            "password": password,
            "requestUser": True,
        },
    )
    selected = response.get("selectedProfile")
    if not isinstance(selected, dict) or not selected.get("id") or not selected.get("name"):
        raise AuthenticationError(
            "Yggdrasil login succeeded but the server returned no selected Minecraft profile"
        )
    if not response.get("accessToken"):
        raise AuthenticationError("Yggdrasil server returned no access token")
    properties = response.get("user", {}).get("properties", [])
    if isinstance(properties, list):
        properties = json.dumps(properties, separators=(",", ":"))
    elif not isinstance(properties, str):
        properties = "{}"
    (progress or (lambda *_: None))(f"Signed in as {selected['name']}", 1, 1)
    return AuthSession(
        username=selected["name"],
        uuid=selected["id"],
        access_token=response["accessToken"],
        user_type="mojang",
        auth_type="yggdrasil",
        user_properties=properties,
        yggdrasil_server=server_url,
    )


def _yggdrasil_oauth_metadata(server_url: str, request_json: Callable):
    root = request_json(server_url, method="GET")
    metadata_url = (
        root.get("meta", {})
        .get("feature", {})
        .get("openid_configuration_url")
    )
    if not metadata_url:
        raise AuthenticationError(
            "This Yggdrasil server does not advertise OAuth device authorization"
        )
    _require_secure_url(metadata_url, "Yggdrasil OAuth metadata URL")
    metadata = request_json(metadata_url, method="GET")
    device_endpoint = metadata.get("device_authorization_endpoint")
    token_endpoint = metadata.get("token_endpoint")
    if not device_endpoint or not token_endpoint:
        raise AuthenticationError(
            "Yggdrasil OAuth discovery metadata is missing required endpoints"
        )
    _require_secure_url(device_endpoint, "Yggdrasil OAuth device endpoint")
    _require_secure_url(token_endpoint, "Yggdrasil OAuth token endpoint")
    return device_endpoint, token_endpoint


def _jwt_payload(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise AuthenticationError("Yggdrasil OAuth returned an invalid ID token")
    try:
        encoded = parts[1] + "=" * (-len(parts[1]) % 4)
        payload = json.loads(base64.urlsafe_b64decode(encoded))
    except (ValueError, binascii.Error) as error:
        raise AuthenticationError("Yggdrasil OAuth returned an invalid ID token") from error
    if not isinstance(payload, dict):
        raise AuthenticationError("Yggdrasil OAuth returned an invalid ID token")
    return payload


def yggdrasil_oauth_login(
    server_url: str,
    client_id: str,
    progress: Optional[Callable] = None,
    cancellation=None,
    request_json=_request_json,
    request_form=_request_form,
    open_browser=webbrowser.open,
    sleeper=time.sleep,
) -> AuthSession:
    server_url = server_url.strip().rstrip("/")
    parsed_url = urlparse(server_url)
    if parsed_url.scheme != "https" and not (
        parsed_url.scheme == "http"
        and parsed_url.hostname in ("localhost", "127.0.0.1", "::1")
    ):
        raise AuthenticationError(
            "Yggdrasil server must use HTTPS (HTTP is allowed only on localhost)"
        )
    client_id = client_id.strip()
    if not client_id:
        raise AuthenticationError(
            "Create a LittleSkin OAuth application and enter its client ID"
        )

    report = progress or (lambda *_: None)
    device_endpoint, token_endpoint = _yggdrasil_oauth_metadata(
        server_url, request_json
    )
    device = request_form(
        device_endpoint,
        {
            "client_id": client_id,
            "scope": (
                "openid offline_access Yggdrasil.PlayerProfiles.Select "
                "Yggdrasil.MinecraftToken.Create"
            ),
        },
        service_name="Yggdrasil OAuth",
    )
    user_code = device.get("user_code")
    verification_uri = device.get("verification_uri")
    device_code = device.get("device_code")
    if not user_code or not verification_uri or not device_code:
        raise AuthenticationError(
            device.get("error_description")
            or device.get("error")
            or "Yggdrasil OAuth did not return valid device authorization data"
        )
    browser_uri = device.get("verification_uri_complete") or verification_uri
    _require_secure_url(browser_uri, "Yggdrasil OAuth verification URL")
    report(f"Open {verification_uri} and enter code {user_code}", 0, 0)
    open_browser(browser_uri)

    deadline = time.monotonic() + int(device.get("expires_in", 300))
    interval = max(1, int(device.get("interval", 5)))
    while time.monotonic() < deadline:
        if cancellation:
            cancellation.check()
        sleeper(interval)
        if cancellation:
            cancellation.check()
        token = request_form(
            token_endpoint,
            {
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": client_id,
                "device_code": device_code,
            },
            allow_oauth_error=True,
            service_name="Yggdrasil OAuth",
        )
        if token.get("access_token"):
            break
        error = token.get("error")
        if error == "authorization_pending":
            continue
        if error == "slow_down":
            interval += 5
            continue
        if error == "expired_token":
            raise AuthenticationError("Yggdrasil device authorization code expired")
        raise AuthenticationError(
            token.get("error_description") or error or "Yggdrasil OAuth failed"
        )
    else:
        raise AuthenticationError("Yggdrasil device authorization code expired")

    if not token.get("id_token"):
        raise AuthenticationError(
            "Yggdrasil OAuth returned no ID token; ensure the openid scope is enabled"
        )
    selected = _jwt_payload(token["id_token"]).get("selectedProfile")
    if not isinstance(selected, dict) or not selected.get("id"):
        raise AuthenticationError(
            "No selected Minecraft profile was returned. Ensure "
            "Yggdrasil.PlayerProfiles.Select is enabled for the OAuth application."
        )

    report("Creating Yggdrasil Minecraft session...", 0, 0)
    minecraft = request_json(
        server_url + "/authserver/oauth",
        {"uuid": str(selected["id"]).replace("-", "")},
        bearer=token["access_token"],
    )
    profile = minecraft.get("selectedProfile")
    if (
        not isinstance(profile, dict)
        or not profile.get("id")
        or not profile.get("name")
        or str(profile["id"]).replace("-", "").lower()
        != str(selected["id"]).replace("-", "").lower()
    ):
        raise AuthenticationError(
            "Yggdrasil OAuth did not return the authorized Minecraft profile"
        )
    if not minecraft.get("accessToken"):
        raise AuthenticationError(
            "Yggdrasil OAuth server did not create a Minecraft access token"
        )
    properties = profile.get("properties", [])
    if not isinstance(properties, str):
        properties = json.dumps(properties, separators=(",", ":"))
    report(f"Signed in as {profile['name']}", 1, 1)
    return AuthSession(
        username=profile["name"],
        uuid=str(profile["id"]).replace("-", ""),
        access_token=minecraft["accessToken"],
        user_type="mojang",
        auth_type="yggdrasil",
        user_properties=properties,
        client_id=client_id,
        yggdrasil_server=server_url,
        refresh_token=token.get("refresh_token", ""),
        expires_at=time.time() + int(token.get("expires_in", 0)),
    )


def refresh_yggdrasil_oauth_session(
    session: AuthSession, request_json=_request_json, request_form=_request_form
) -> AuthSession:
    if not session.refresh_token or not session.client_id:
        raise AuthenticationError("Yggdrasil OAuth session expired; sign in again")
    _, token_endpoint = _yggdrasil_oauth_metadata(
        session.yggdrasil_server, request_json
    )
    token = request_form(
        token_endpoint,
        {
            "grant_type": "refresh_token",
            "refresh_token": session.refresh_token,
            "client_id": session.client_id,
        },
        service_name="Yggdrasil OAuth refresh",
    )
    minecraft = request_json(
        session.yggdrasil_server + "/authserver/oauth",
        {"uuid": session.uuid},
        bearer=token.get("access_token", ""),
    )
    profile = minecraft.get("selectedProfile")
    if (
        not minecraft.get("accessToken")
        or not isinstance(profile, dict)
        or str(profile.get("id", "")).replace("-", "").lower()
        != session.uuid.replace("-", "").lower()
    ):
        raise AuthenticationError(
            "Yggdrasil OAuth could not refresh the Minecraft profile session"
        )
    properties = profile.get("properties", session.user_properties)
    if not isinstance(properties, str):
        properties = json.dumps(properties, separators=(",", ":"))
    return AuthSession(
        username=profile.get("name", session.username),
        uuid=session.uuid,
        access_token=minecraft["accessToken"],
        user_type="mojang",
        auth_type="yggdrasil",
        user_properties=properties,
        client_id=session.client_id,
        yggdrasil_server=session.yggdrasil_server,
        refresh_token=token.get("refresh_token", session.refresh_token),
        expires_at=time.time() + int(token.get("expires_in", 0)),
    )
