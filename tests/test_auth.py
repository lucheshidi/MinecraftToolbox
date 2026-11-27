# -*- coding: utf-8 -*-
import base64
import json
import os
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
import unittest
from unittest.mock import patch

from src.auth import (
    AuthSession,
    AuthenticationError,
    _request_json,
    microsoft_login,
    refresh_yggdrasil_oauth_session,
    yggdrasil_oauth_login,
    yggdrasil_login,
)
from src.app_config import redact_launch_command, save_last_launch
from src.controller import AppController, AppError
from src.game.launcher import JavaInfo, LaunchOptions, build_command


class AuthenticationTests(unittest.TestCase):
    def test_json_request_sends_bearer_token(self):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return b'{"ok": true}'

        with patch("src.auth.urllib.request.urlopen", return_value=Response()) as urlopen:
            self.assertEqual(
                _request_json("https://example.test/profile", bearer="access-token"),
                {"ok": True},
            )
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer access-token")

    def test_json_request_reports_auth_service_and_xbox_error(self):
        error = urllib.error.HTTPError(
            "https://xsts.auth.xboxlive.com/xsts/authorize",
            401,
            "Unauthorized",
            {},
            None,
        )
        error.read = lambda: b'{"Message":"Account requires setup","XErr":2148916233}'
        with patch("src.auth.urllib.request.urlopen", side_effect=error):
            with self.assertRaisesRegex(
                AuthenticationError,
                r"xsts\.auth\.xboxlive\.com/xsts/authorize.*401.*Xbox error 2148916233",
            ):
                _request_json(
                    "https://xsts.auth.xboxlive.com/xsts/authorize", {}
                )

    def test_yggdrasil_authentication_uses_configured_api_root(self):
        calls = []

        def request(url, payload=None, **kwargs):
            calls.append((url, payload))
            return {
                "accessToken": "ygg-token",
                "selectedProfile": {"id": "a" * 32, "name": "Alex"},
                "user": {"properties": [{"name": "textures", "value": "signed"}]},
            }

        with patch("src.auth._request_json", side_effect=request):
            session = yggdrasil_login(
                "https://auth.example/api/yggdrasil", "alex", "password"
            )
        self.assertEqual(calls[0][0],
                         "https://auth.example/api/yggdrasil/authserver/authenticate")
        self.assertEqual(session.username, "Alex")
        self.assertEqual(session.access_token, "ygg-token")
        self.assertEqual(session.auth_type, "yggdrasil")
        self.assertIn("textures", session.user_properties)

    def test_littleskin_oauth_device_flow_creates_yggdrasil_session(self):
        profile = {"id": "a" * 32, "name": "Alex"}
        id_payload = base64.urlsafe_b64encode(
            json.dumps({"selectedProfile": profile}).encode()
        ).decode().rstrip("=")
        id_token = "header." + id_payload + ".signature"
        form_calls = []
        json_calls = []

        def request_form(url, payload, **kwargs):
            form_calls.append((url, payload, kwargs))
            if url.endswith("/device_code"):
                return {
                    "device_code": "device",
                    "user_code": "ABCD",
                    "verification_uri": "https://open.littleskin.cn/oauth/link",
                    "verification_uri_complete":
                        "https://open.littleskin.cn/oauth/link?user_code=ABCD",
                    "expires_in": 300,
                    "interval": 1,
                }
            if payload["grant_type"].endswith(":device_code"):
                poll_count = sum(
                    1 for _, item, _ in form_calls if item.get("grant_type")
                )
                if poll_count == 1:
                    return {"error": "authorization_pending"}
                return {
                    "access_token": "oauth-access",
                    "refresh_token": "oauth-refresh",
                    "id_token": id_token,
                    "expires_in": 3600,
                }
            raise AssertionError(payload)

        def request_json(url, payload=None, bearer="", method="POST", **kwargs):
            json_calls.append((url, payload, bearer, method))
            if url == "https://littleskin.cn/api/yggdrasil":
                return {"meta": {"feature": {
                    "openid_configuration_url":
                        "https://open.littleskin.cn/.well-known/openid-configuration"
                }}}
            if url.endswith(".well-known/openid-configuration"):
                return {
                    "device_authorization_endpoint":
                        "https://open.littleskin.cn/oauth/device_code",
                    "token_endpoint": "https://open.littleskin.cn/oauth/token",
                }
            if url.endswith("/authserver/oauth"):
                return {
                    "accessToken": "minecraft-access",
                    "selectedProfile": {
                        **profile,
                        "properties": [{"name": "textures", "value": "signed"}],
                    },
                }
            raise AssertionError(url)

        opened = []
        session = yggdrasil_oauth_login(
            "https://littleskin.cn/api/yggdrasil",
            "public-client-id",
            request_json=request_json,
            request_form=request_form,
            open_browser=opened.append,
            sleeper=lambda _seconds: None,
        )
        self.assertEqual(session.username, "Alex")
        self.assertEqual(session.access_token, "minecraft-access")
        self.assertEqual(session.refresh_token, "oauth-refresh")
        self.assertEqual(session.client_id, "public-client-id")
        self.assertIn("textures", session.user_properties)
        self.assertEqual(
            opened,
            ["https://open.littleskin.cn/oauth/link?user_code=ABCD"],
        )
        self.assertIn(
            "Yggdrasil.PlayerProfiles.Select Yggdrasil.MinecraftToken.Create",
            form_calls[0][1]["scope"],
        )
        self.assertEqual(json_calls[-1][2], "oauth-access")

    def test_yggdrasil_oauth_refresh_rotates_session_tokens(self):
        session = AuthSession(
            "Alex", "a" * 32, "old-minecraft-token", "mojang", "yggdrasil",
            client_id="client-id",
            yggdrasil_server="https://littleskin.cn/api/yggdrasil",
            refresh_token="old-refresh",
        )
        form_calls = []

        def request_form(url, payload, **kwargs):
            form_calls.append((url, payload))
            return {
                "access_token": "new-oauth-token",
                "refresh_token": "new-refresh",
                "expires_in": 7200,
            }

        def request_json(url, payload=None, bearer="", method="POST", **kwargs):
            if url.endswith("/api/yggdrasil"):
                return {"meta": {"feature": {
                    "openid_configuration_url": "https://open.example/config"
                }}}
            if url.endswith("/config"):
                return {
                    "device_authorization_endpoint": "https://open.example/device",
                    "token_endpoint": "https://open.example/token",
                }
            if url.endswith("/authserver/oauth"):
                self.assertEqual(bearer, "new-oauth-token")
                return {
                    "accessToken": "new-minecraft-token",
                    "selectedProfile": {"id": "a" * 32, "name": "Alex"},
                }
            raise AssertionError(url)

        refreshed = refresh_yggdrasil_oauth_session(
            session,
            request_json=request_json,
            request_form=request_form,
        )
        self.assertEqual(refreshed.access_token, "new-minecraft-token")
        self.assertEqual(refreshed.refresh_token, "new-refresh")
        self.assertEqual(form_calls[0][1]["grant_type"], "refresh_token")

    def test_controller_saves_yggdrasil_oauth_account_without_tokens(self):
        with tempfile.TemporaryDirectory() as root:
            config = os.path.join(root, "config.json")
            controller = AppController("", config_file=config)
            controller.yggdrasil_server = "https://littleskin.cn/api/yggdrasil"
            controller.yggdrasil_client_id = "public-client"
            session = AuthSession(
                "Alex", "a" * 32, "minecraft-secret", "mojang", "yggdrasil",
                client_id="public-client",
                yggdrasil_server=controller.yggdrasil_server,
                refresh_token="oauth-refresh-secret",
            )
            with patch(
                "src.controller.yggdrasil_oauth_login",
                return_value=session,
            ) as login:
                self.assertIs(controller.login_yggdrasil_oauth(), session)
            login.assert_called_once_with(
                "https://littleskin.cn/api/yggdrasil",
                "public-client",
                None,
                None,
            )

            with open(config, encoding="utf-8") as file:
                saved = json.load(file)
            self.assertEqual(saved["accounts"][0]["client_id"], "public-client")
            self.assertNotIn("minecraft-secret", json.dumps(saved))
            self.assertNotIn("oauth-refresh-secret", json.dumps(saved))

    def test_microsoft_authorization_code_pkce_checks_entitlement(self):
        form_calls = []
        json_calls = []
        callback_threads = []

        def post_form(url, payload, **kwargs):
            form_calls.append((url, payload))
            self.assertTrue(url.endswith("/token"))
            self.assertEqual(payload["grant_type"], "authorization_code")
            self.assertEqual(payload["code"], "authorization-code")
            self.assertTrue(payload["code_verifier"])
            self.assertTrue(payload["redirect_uri"].startswith("http://localhost:"))
            return {"access_token": "msa-token", "refresh_token": "refresh"}

        def open_browser(url):
            authorization = urllib.parse.urlsplit(url)
            parameters = urllib.parse.parse_qs(authorization.query)
            self.assertEqual(parameters["response_type"], ["code"])
            self.assertEqual(parameters["code_challenge_method"], ["S256"])
            self.assertEqual(parameters["scope"], ["XboxLive.signin offline_access"])

            def authorize():
                callback = (
                    parameters["redirect_uri"][0]
                    + "/?"
                    + urllib.parse.urlencode({
                        "code": "authorization-code",
                        "state": parameters["state"][0],
                    })
                )
                with urllib.request.urlopen(callback, timeout=5) as response:
                    self.assertEqual(response.status, 200)

            thread = threading.Thread(target=authorize)
            callback_threads.append(thread)
            thread.start()
            return True

        def post_json(url, payload=None, bearer="", method="POST", **kwargs):
            json_calls.append((url, bearer, method))
            if url.endswith("/user/authenticate"):
                return {"Token": "xbl-token"}
            if url.endswith("/xsts/authorize"):
                self.assertEqual(
                    payload["RelyingParty"], "rp://api.minecraftservices.com/"
                )
                return {"Token": "xsts-token", "DisplayClaims": {"xui": [{"uhs": "hash", "xid": "xuid"}]}}
            if url.endswith("/login_with_xbox"):
                return {"access_token": "minecraft-token", "expires_in": 3600}
            if url.endswith("/entitlements/mcstore"):
                return {"items": [{"name": "game_minecraft"}]}
            if url.endswith("/minecraft/profile"):
                return {"id": "b" * 32, "name": "Steve"}
            raise AssertionError(url)

        session = microsoft_login(
            "client-id",
            request_form=post_form,
            request_json=post_json,
            open_browser=open_browser,
        )
        for thread in callback_threads:
            thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
        self.assertEqual(session.username, "Steve")
        self.assertEqual(session.uuid, "b" * 32)
        self.assertEqual(session.access_token, "minecraft-token")
        self.assertEqual(session.refresh_token, "refresh")
        self.assertTrue(any("xsts/authorize" in call[0] for call in json_calls))
        self.assertEqual(json_calls[-1][1:], ("minecraft-token", "GET"))
        self.assertEqual(len(form_calls), 1)

    def test_launch_command_uses_authenticated_profile_and_injector(self):
        with tempfile.TemporaryDirectory() as root:
            jar = os.path.join(root, "authlib-injector.jar")
            with open(jar, "wb") as file:
                file.write(b"jar")
            version = {
                "id": "1.20",
                "type": "release",
                "_clientJar": "1.20",
                "libraries": [],
                "arguments": {
                    "game": ["--username", "${auth_player_name}", "--uuid", "${auth_uuid}",
                             "--accessToken", "${auth_access_token}", "--userType", "${user_type}"],
                    "jvm": [],
                },
                "mainClass": "Main",
            }
            session = AuthSession(
                "Alex", "a" * 32, "secret-token", "mojang", "yggdrasil",
                yggdrasil_server="https://auth.example/api/yggdrasil",
            )
            options = LaunchOptions(
                auth_uuid=session.uuid,
                access_token=session.access_token,
                user_type=session.user_type,
                auth_type="yggdrasil",
                yggdrasil_server=session.yggdrasil_server,
                authlib_injector_path=jar,
            )
            plan = build_command(root, version, options, JavaInfo("java", 17),
                                 {"index": "12", "root": "assets", "game_assets": "assets"},
                                 "linux", "x64")
            self.assertIn(
                f"-javaagent:{jar}=https://auth.example/api/yggdrasil",
                plan.command,
            )
            self.assertEqual(plan.command[plan.command.index("--accessToken") + 1], "secret-token")

    def test_config_persists_settings_but_not_auth_tokens(self):
        with tempfile.TemporaryDirectory() as root:
            config = os.path.join(root, ".MCTB", "config.json")
            controller = AppController("", config_file=config)
            controller.player_name = "Alex"
            controller.auth_type = "microsoft"
            controller.microsoft_client_id = "public-client"
            controller.auth_session = AuthSession(
                "Alex", "a" * 32, "must-not-be-saved", "msa", "microsoft",
                refresh_token="also-secret",
            )
            controller.save_config()
            with open(config, encoding="utf-8") as file:
                saved = json.load(file)
            self.assertEqual(saved["player_name"], "Alex")
            self.assertNotIn("must-not-be-saved", json.dumps(saved))
            self.assertNotIn("also-secret", json.dumps(saved))
            restored = AppController("", config_file=config)
            self.assertEqual(restored.microsoft_client_id, "public-client")
            self.assertIsNone(restored.auth_session)

    def test_saved_accounts_restore_without_persisting_sessions(self):
        with tempfile.TemporaryDirectory() as root:
            config = os.path.join(root, "config.json")
            controller = AppController("", config_file=config)
            session = AuthSession(
                "Alex", "a" * 32, "access-secret", "msa", "microsoft",
                client_id="public-client", refresh_token="refresh-secret",
            )
            controller._remember_account(session)

            with open(config, encoding="utf-8") as file:
                saved = json.load(file)
            self.assertEqual(saved["accounts"][0]["username"], "Alex")
            self.assertNotIn("access-secret", json.dumps(saved))
            self.assertNotIn("refresh-secret", json.dumps(saved))

            restored = AppController("", config_file=config)
            self.assertEqual(restored.selected_account_id, saved["accounts"][0]["id"])
            self.assertIsNone(restored.auth_session)
            with self.assertRaisesRegex(AppError, "Sign in to the saved microsoft account"):
                restored.launch("1.20")

    def test_offline_account_can_be_saved_selected_and_launched(self):
        with tempfile.TemporaryDirectory() as root:
            config = os.path.join(root, "config.json")
            controller = AppController("", config_file=config)
            account = controller.use_offline_account("OfflinePlayer")
            self.assertEqual(account["auth_type"], "offline")
            self.assertEqual(controller.launch_options().player_name, "OfflinePlayer")

            restored = AppController("", config_file=config)
            self.assertEqual(restored.selected_account_id, account["id"])
            self.assertEqual(restored.player_name, "OfflinePlayer")
            self.assertIsNone(restored.auth_session)
            self.assertEqual(restored.launch_options().auth_type, "offline")

            with self.assertRaisesRegex(AppError, "1 to 16 characters"):
                restored.use_offline_account("bad name")

    def test_last_launch_exports_command_without_leaking_access_token(self):
        with tempfile.TemporaryDirectory() as root:
            command = ["java", "--accessToken", "secret", "--username", "Alex"]
            save_last_launch(command, root, root)
            with open(os.path.join(root, "last_launch.json"), encoding="utf-8") as file:
                saved = json.load(file)
            self.assertNotIn("secret", json.dumps(saved))
            self.assertEqual(
                redact_launch_command(["java", "--accessToken", "0"]),
                ["java", "--accessToken", "0"],
            )
            filename = "last_launch.bat" if os.name == "nt" else "last_launch.sh"
            with open(os.path.join(root, filename), encoding="utf-8") as file:
                self.assertNotIn("secret", file.read())

    def test_yggdrasil_rejects_plain_http_remote_host(self):
        with self.assertRaisesRegex(AuthenticationError, "HTTPS"):
            yggdrasil_login("http://auth.example/api", "alex", "password")


if __name__ == "__main__":
    unittest.main()
