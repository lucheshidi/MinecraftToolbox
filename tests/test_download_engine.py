# -*- coding: utf-8 -*-
import hashlib
import json
import os
import tempfile
import threading
import unittest
from io import BytesIO
from unittest.mock import patch

from src.download.downloader import Downloader, sha1_of_file
from src.api.endpoints import DownloadSource, convert_url, parse_source, version_manifest_url
from src.download.versions import (DownloadTask, ManifestError, build_asset_tasks, build_version_tasks,
                                   fetch_version_list, filter_versions, parse_manifest)

MANIFEST = {"latest": {"release": "1.21", "snapshot": "24w01a"}, "versions": [
    {"id": "1.21", "type": "release", "url": "https://piston-meta.mojang.com/v1/packages/a/1.21.json",
     "releaseTime": "2024-06-13"},
    {"id": "24w01a", "type": "snapshot", "url": "https://piston-meta.mojang.com/v1/packages/b/x.json"},
    {"id": "b1.7", "type": "old_beta", "url": "https://launcher.mojang.com/v1/objects/c/b1.7.json"}]}


class SourceTests(unittest.TestCase):
    def test_parse_source(self):
        self.assertEqual(parse_source("BMCLAPI"), DownloadSource.BMCLAPI)
        self.assertEqual(parse_source(DownloadSource.MOJANG), DownloadSource.MOJANG)
        with self.assertRaises(ValueError):
            parse_source("nope")

    def test_convert_url(self):
        u = "https://piston-data.mojang.com/v1/objects/ab/client.jar"
        self.assertEqual(convert_url(u, DownloadSource.MOJANG), u)
        self.assertEqual(convert_url(u, DownloadSource.BMCLAPI),
                         "https://bmclapi2.bangbang93.com/v1/objects/ab/client.jar")
        self.assertEqual(convert_url("https://libraries.minecraft.net/a/b.jar", DownloadSource.BMCLAPI),
                         "https://bmclapi2.bangbang93.com/maven/a/b.jar")
        self.assertEqual(convert_url("https://example.com/x", DownloadSource.BMCLAPI), "https://example.com/x")


class ManifestTests(unittest.TestCase):
    def test_parse_and_filter(self):
        vs = parse_manifest(json.dumps(MANIFEST))
        self.assertEqual([v.id for v in vs], ["1.21", "24w01a", "b1.7"])
        self.assertEqual([v.id for v in filter_versions(vs)], ["1.21"])
        self.assertEqual(len(filter_versions(vs, ("release", "snapshot"))), 2)

    def test_invalid(self):
        for bad in ["not json", "{}", json.dumps({"versions": [{"id": "x"}]}), json.dumps({"versions": [1]})]:
            with self.assertRaises(ManifestError):
                parse_manifest(bad)

    def test_fetch_uses_source_url(self):
        calls = []

        def fetch(url):
            calls.append(url)
            return json.dumps(MANIFEST).encode()

        for s in DownloadSource:
            fetch_version_list(fetch, s)
        self.assertEqual(calls, [version_manifest_url(s) for s in DownloadSource])
        self.assertIn("bmclapi2", calls[1])

    def test_version_tasks(self):
        vj = {"id": "1.21", "downloads": {"client": {"url": "https://piston-data.mojang.com/v1/objects/c/client.jar",
                                                      "sha1": "aa", "size": 5}},
              "libraries": [
                  {"downloads": {"artifact": {"path": "a/b/1/b-1.jar",
                                              "url": "https://libraries.minecraft.net/a/b/1/b-1.jar", "sha1": "bb"}}},
                  {"downloads": {"artifact": {"path": "n/n.jar", "url": "https://libraries.minecraft.net/n/n.jar"}},
                   "rules": [{"action": "allow", "os": {"name": "osx"}}]},
                  {"name": "no-artifact", "downloads": {}}]}
        t = build_version_tasks(vj, DownloadSource.BMCLAPI)
        self.assertEqual([x.path for x in t], ["versions/1.21/1.21.jar", "libraries/a/b/1/b-1.jar"])
        self.assertTrue(all(x.url.startswith("https://bmclapi2") for x in t))
        self.assertEqual(len(build_version_tasks(vj, DownloadSource.MOJANG, "osx")), 3)
        with self.assertRaises(ManifestError):
            build_version_tasks({}, DownloadSource.MOJANG)

    def test_asset_tasks_dedupe(self):
        h = "ab" + "0" * 38
        idx = {"objects": {"a": {"hash": h, "size": 1}, "b": {"hash": h, "size": 1}}}
        t = build_asset_tasks(idx, DownloadSource.BMCLAPI)
        self.assertEqual(len(t), 1)
        self.assertEqual(t[0].url, "https://bmclapi2.bangbang93.com/assets/ab/" + h)


class DownloaderTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.addCleanup(self._tmp.cleanup)

    def test_download_and_verify_multithread(self):
        files = {f"http://x/{i}": os.urandom(50) for i in range(30)}
        threads = set()

        def fetch(url):
            threads.add(threading.get_ident())
            return files[url]

        tasks = [DownloadTask(u, f"d/{i}.bin", hashlib.sha1(b).hexdigest()) for i, (u, b) in enumerate(files.items())]
        progress = []
        res = Downloader(self.root, fetch, threads=4).download_all(tasks, lambda d, t: progress.append((d, t)))
        self.assertTrue(all(r.ok for r in res))
        self.assertEqual(progress[-1], (30, 30))
        for t in tasks:
            self.assertEqual(sha1_of_file(os.path.join(self.root, t.path)), t.sha1)
        self.assertFalse([n for n in os.listdir(os.path.join(self.root, "d")) if n.endswith(".part")])

    def test_default_worker_count_is_conservative(self):
        self.assertEqual(Downloader(self.root).threads, 4)

    def test_sha1_mismatch_fails_and_retries(self):
        n = []

        def fetch(url):
            n.append(1)
            return b"bad"

        r = Downloader(self.root, fetch, retries=3).download_one(DownloadTask("u", "f.bin", "0" * 40))
        self.assertFalse(r.ok)
        self.assertIn("SHA1", r.error)
        self.assertEqual(len(n), 3)
        self.assertFalse(os.path.exists(os.path.join(self.root, "f.bin")))

    def test_retry_then_success(self):
        n = []

        def fetch(url):
            n.append(1)
            if len(n) < 2:
                raise OSError("boom")
            return b"ok"

        r = Downloader(self.root, fetch).download_one(DownloadTask("u", "f.bin", hashlib.sha1(b"ok").hexdigest()))
        self.assertTrue(r.ok)

    def test_skip_existing_valid(self):
        data = b"hello"
        with open(os.path.join(self.root, "f.bin"), "wb") as f:
            f.write(data)

        def fetch(url):
            raise AssertionError("should not fetch")

        r = Downloader(self.root, fetch).download_one(DownloadTask("u", "f.bin", hashlib.sha1(data).hexdigest()))
        self.assertTrue(r.ok and r.skipped)

    def test_corrupt_existing_redownloaded(self):
        p = os.path.join(self.root, "f.bin")
        with open(p, "wb") as f:
            f.write(b"corrupt")
        r = Downloader(self.root, lambda u: b"good").download_one(
            DownloadTask("u", "f.bin", hashlib.sha1(b"good").hexdigest()))
        self.assertTrue(r.ok and not r.skipped)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), b"good")

    def test_path_traversal_rejected(self):
        r = Downloader(self.root, lambda u: b"x").download_one(DownloadTask("u", "../evil.bin"))
        self.assertFalse(r.ok)

    def test_no_sha1_allowed(self):
        r = Downloader(self.root, lambda u: b"x").download_one(DownloadTask("u", "a/b.bin"))
        self.assertTrue(r.ok)

    def test_default_downloader_streams_and_verifies(self):
        data = b"large streamed response" * 100
        response = BytesIO(data)
        with patch("src.api.http.urllib.request.urlopen", return_value=response):
            result = Downloader(self.root).download_one(
                DownloadTask("https://example.test/file", "stream.bin",
                             hashlib.sha1(data).hexdigest())
            )
        self.assertTrue(result.ok, result.error)
        self.assertEqual(sha1_of_file(os.path.join(self.root, "stream.bin")),
                         hashlib.sha1(data).hexdigest())


if __name__ == "__main__":
    unittest.main()
