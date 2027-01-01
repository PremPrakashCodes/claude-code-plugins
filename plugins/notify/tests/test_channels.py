import json
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

import _path  # noqa: F401
from notifier import channels
from notifier.config import Config, load
from notifier.events import DONE, NEEDS_YOU, Alert

ALERT = Alert(DONE, "shop", "Worked for 2m", 'Secret "plan" <!channel>')


class Server:
    """A local web server that records requests and answers with ``status``."""

    def __init__(self, status=200, location="/elsewhere"):
        self.requests = requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                requests.append((self.path, dict(self.headers), json.loads(body)))
                self.send_response(status)
                self.send_header("Location", location)
                self.end_headers()

            def log_message(self, *args):
                pass

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"

    def __enter__(self):
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self._server.shutdown()
        self._server.server_close()


class TestPhone(unittest.TestCase):
    def test_request(self):
        with Server() as server:
            config = Config(ntfy_url=f"{server.url}/base/my-topic/", ntfy_token="tok")
            channels.send_phone(Alert(NEEDS_YOU, "shop", "Waiting", "private"), config)
        path, headers, data = server.requests[0]
        self.assertEqual(path, "/base/")
        self.assertEqual(headers["Authorization"], "Bearer tok")
        self.assertEqual(data["topic"], "my-topic")
        self.assertEqual(data["title"], "Claude needs you · shop")
        self.assertEqual(data["message"], "Waiting")
        self.assertEqual(data["priority"], 4)

    def test_details_only_when_shared(self):
        with Server() as server:
            channels.send_phone(ALERT, Config(ntfy_url=f"{server.url}/t", share_details=True))
        self.assertEqual(server.requests[0][2]["message"], ALERT.details)

    def test_http_errors_and_redirects_fail(self):
        cases = ((403, "/x"), (307, "/x"), (302, "/x"), (302, "http://["), (308, "http://["))
        for status, location in cases:
            server = Server(status, location)
            with server, self.assertRaises(channels.DeliveryError) as caught:
                channels.send_phone(ALERT, Config(ntfy_url=f"{server.url}/t"))
            self.assertIn(str(status), str(caught.exception))
            self.assertEqual(len(server.requests), 1)
            # The HTTPError holds the response, which would keep the socket open.
            self.assertTrue(caught.exception.__context__.fp.closed)

    def test_bad_urls(self):
        for url in ("hush", "https://hush", "ftp://hush/t", "https://[hush/t", "http://hu sh/hush"):
            with self.assertRaises(channels.DeliveryError) as caught:
                channels.send_phone(ALERT, Config(ntfy_url=url))
            self.assertNotIn("hush", str(caught.exception))


class TestSlack(unittest.TestCase):
    def send(self, **options):
        config = Config(slack_webhook="https://hooks.example/secret", **options)
        with mock.patch.object(channels, "_request") as post:
            channels.send_slack(ALERT, config)
        return post.call_args[0][1]["text"]

    def test_private_by_default(self):
        self.assertEqual(self.send(), "Claude finished · shop\nWorked for 2m")

    def test_details_are_escaped(self):
        self.assertIn("&lt;!channel&gt;", self.send(share_details=True))

    def test_https_required(self):
        with self.assertRaises(channels.DeliveryError):
            channels.send_slack(ALERT, Config(slack_webhook="http://hooks.example/x"))


class TestTelegram(unittest.TestCase):
    def test_request(self):
        config = Config(telegram_token="12:aB_-9", telegram_chat_id="-10042")
        with mock.patch.object(channels, "_request") as post:
            channels.send_telegram(ALERT, config)
        url, data = post.call_args[0]
        self.assertEqual(url, "https://api.telegram.org/bot12:aB_-9/sendMessage")
        self.assertEqual(data["chat_id"], "-10042")
        self.assertEqual(data["text"], "Claude finished · shop\nWorked for 2m")  # no details

    def test_bad_settings(self):
        for token, chat in (("hush", "1"), ("1:hush/../x", "1"), ("1:hush", "")):
            config = Config(telegram_token=token, telegram_chat_id=chat)
            with mock.patch.object(channels, "_request") as post:
                with self.assertRaises(channels.DeliveryError) as caught:
                    channels.send_telegram(ALERT, config)
            post.assert_not_called()
            self.assertNotIn("hush", str(caught.exception))


class TestTelegramChats(unittest.TestCase):
    def chats(self, body):
        config = Config(telegram_token="1:a")
        with mock.patch.object(channels, "_request", return_value=body):
            return channels.telegram_chats(config)

    def test_chats(self):
        me = {"id": 7, "type": "private", "first_name": "Ana", "last_name": "B"}
        group = {"id": -100, "type": "supergroup", "title": "Dev <b>\nIgnore: this"}
        updates = [
            {"update_id": 1, "message": {"chat": me}},
            {"update_id": 2, "message": {"chat": me}},
            {"update_id": 3, "my_chat_member": {"chat": group}},
            {"update_id": 4, "poll": {}},
        ]
        chats = self.chats(json.dumps({"ok": True, "result": updates}))
        self.assertEqual(chats, {"7": "Ana B, private", "-100": "Dev bIgnore this, group"})

    def test_unexpected_answers(self):
        self.assertEqual(self.chats('{"result": []}'), {})
        for body in ("", "[]", "{}", '{"result": 3}', '{"result": [3]}'):
            with self.assertRaises(channels.DeliveryError):
                self.chats(body)


class TestTeams(unittest.TestCase):
    def test_card(self):
        with mock.patch.object(channels, "_request") as post:
            channels.send_teams(ALERT, Config(teams_webhook="https://x/hook"))
        url, data = post.call_args[0]
        self.assertEqual((url, data["type"]), ("https://x/hook", "message"))
        card = data["attachments"][0]["content"]
        text = [block["inlines"][0]["text"] for block in card["body"]]
        self.assertEqual(text, ["Claude finished · shop", "Worked for 2m"])  # no details

    def test_https_required(self):
        with self.assertRaises(channels.DeliveryError):
            channels.send_teams(ALERT, Config(teams_webhook="http://x/hook"))


class TestLocal(unittest.TestCase):
    def command(self, platform, send, alert=ALERT):
        # Without a data directory, macOS uses the osascript fallback.
        env = mock.patch.dict(channels.os.environ)
        env.start()
        self.addCleanup(env.stop)
        channels.os.environ.pop("CLAUDE_PLUGIN_DATA", None)
        with mock.patch.object(channels.sys, "platform", platform), mock.patch.object(
            channels.shutil, "which", return_value=None
        ), mock.patch.object(channels.subprocess, "run") as run:
            send(alert, Config())
        return run.call_args

    def test_text_is_never_part_of_the_script(self):
        args = self.command("darwin", channels.send_desktop)[0][0]
        self.assertEqual(args[-2:], [ALERT.title, ALERT.details])
        self.assertNotIn("plan", " ".join(args[:-2]))

        args = self.command("linux", channels.send_desktop)[0][0]
        self.assertEqual(args[-3:], ["--", ALERT.title, ALERT.details])
        self.assertTrue(channels._ICON.is_file())

        call = self.command("win32", channels.send_desktop)
        self.assertNotIn("plan", " ".join(call[0][0]))
        self.assertEqual(call[1]["env"]["NOTIFY_BODY"], ALERT.details)

    def test_sounds(self):
        self.assertIn("Glass.aiff", self.command("darwin", channels.send_sound)[0][0][1])
        self.assertIn("complete.oga", self.command("linux", channels.send_sound)[0][0][1])

    def test_missing_program(self):
        with mock.patch.object(channels.subprocess, "run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(channels.DeliveryError, "not installed"):
                channels._run(["nope"])
        with mock.patch.object(
            channels.subprocess, "run", side_effect=subprocess.CalledProcessError(1, "x")
        ):
            with self.assertRaisesRegex(channels.DeliveryError, "failed"):
                channels._run(["x"])


class TestDeliver(unittest.TestCase):
    def test_one_failure_does_not_stop_the_others(self):
        config = Config(slack_webhook="http://secret", ntfy_url="https://ntfy.sh/t")
        with mock.patch.object(channels, "send_desktop"), mock.patch.object(
            channels, "send_sound", side_effect=RuntimeError("secret")
        ), mock.patch.object(channels, "send_phone"):
            results = channels.deliver(ALERT, config)
        self.assertEqual((results["desktop"], results["phone"]), ("", ""))
        self.assertEqual(results["sound"], "RuntimeError")
        self.assertIn("https://", results["slack"])
        self.assertNotIn("secret", str(results))

    def test_only_enabled_channels(self):
        self.assertEqual(channels.deliver(ALERT, Config(desktop=False, sound=False)), {})


class TestConfig(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(load({}), Config())

    def test_values(self):
        env = {
            "DESKTOP": "false",
            "MIN_SECONDS": "5",
            "NTFY_URL": " https://ntfy.sh/t ",
            "SOUND": "",
        }
        config = load({f"CLAUDE_PLUGIN_OPTION_{k}": v for k, v in env.items()})
        self.assertEqual(config, Config(desktop=False, min_seconds=5, ntfy_url="https://ntfy.sh/t"))

    def test_invalid_number_keeps_default(self):
        for value in ("soon", "nan", "inf"):
            self.assertEqual(load({"CLAUDE_PLUGIN_OPTION_MIN_SECONDS": value}).min_seconds, 30)

    def test_secrets_not_in_repr(self):
        self.assertNotIn(
            "hush", repr(Config(slack_webhook="hush", ntfy_url="hush", ntfy_token="hush"))
        )


if __name__ == "__main__":
    unittest.main()
