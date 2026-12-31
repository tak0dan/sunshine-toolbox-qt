import io, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__)); TOP = os.path.dirname(HERE); sys.path.insert(0, TOP)
os.environ["SUNSHINE_TOOLBOX_CATALOGUE"] = os.path.join(TOP, "catalogue")
# the older look tests are about the built-in look, whatever is installed on this machine
os.environ["SUNSHINE_LIB"] = "/nonexistent"
from sunshine_toolbox import catalogue, cli, runner

CATS, ACTIONS = catalogue.load()


def setUpModule():
    """No test asks this computer anything: window status probes get a quiet fake, so threads end at once."""
    from unittest import mock
    try:
        from sunshine_toolbox import gui
    except ImportError:
        return
    patcher = mock.patch.object(gui, "output", lambda command, timeout=20: (1, ""))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


class GetStartedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_start_page_survives_missing_catalogue_actions(self):
        from sunshine_toolbox import gui
        actions = dict(ACTIONS)
        del actions["doctor.check"]
        win = gui.Toolbox(CATS, actions, home_probes=False)
        self.assertIn("home", win.page_keys)
        win.close()

    def test_visit_is_inert_and_workflows_only_queue_actions(self):
        from dataclasses import replace
        from PyQt6.QtWidgets import QPushButton
        from sunshine_toolbox import gui
        actions = dict(ACTIONS)
        actions["gaming.setup"] = replace(ACTIONS["gaming.setup"], requires=[])
        win = gui.Toolbox(CATS, actions, home_probes=False)
        win.show_page("start")
        self.assertEqual(win.queue, [])

        apps = win.findChild(QPushButton, "start_apps")
        apps.click()
        self.assertEqual(win.page_keys[win.nav.currentRow()], "apps")
        self.assertEqual(win.queue, [])

        win.show_page("start")
        games = win.findChild(QPushButton, "start_games")
        games.click()
        self.assertEqual([item["id"] for item in win.queue], ["gaming.setup"])
        win.clear_queue()

        network = win.findChild(QPushButton, "start_network")
        network.click()
        self.assertEqual(win.page_keys[win.nav.currentRow()], "network")
        self.assertEqual(win.queue, [])

        recovery = win.findChild(QPushButton, "start_recovery")
        recovery.click()
        self.assertEqual(win.page_keys[win.nav.currentRow()], "recovery")
        self.assertEqual(win.queue, [])
        win.close()


class NetworkParserTests(unittest.TestCase):
    def test_device_rows_include_only_device_type_and_state(self):
        from sunshine_toolbox.network import parse_nmcli_devices
        self.assertEqual(parse_nmcli_devices(0, "wlan0:wifi:connected\nenp3s0:ethernet:disconnected\n"),
                         [("wlan0", "wifi", "connected"), ("enp3s0", "ethernet", "disconnected")])

    def test_failure_empty_and_extra_fields_are_not_displayed(self):
        from sunshine_toolbox.network import parse_nmcli_devices
        self.assertEqual(parse_nmcli_devices(1, "wlan0:wifi:connected"), [])
        self.assertEqual(parse_nmcli_devices(0, ""), [])
        self.assertEqual(parse_nmcli_devices(0, "wlan0:wifi:connected:CafeSecretSSID\nmalformed\n"), [])


class NetworkPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_page_queries_limited_fields_and_shows_existing_actions(self):
        from PyQt6.QtWidgets import QPlainTextEdit, QPushButton
        from sunshine_toolbox import gui
        calls = []
        def probe(command, timeout=20):
            calls.append(command)
            return 0, "wlan0:wifi:connected\nenp3s0:ethernet:disconnected\n"
        win = gui.Toolbox(CATS, ACTIONS, probe=probe, home_probes=False)
        win._async = lambda fn, then: then(fn())
        self.assertIn("network", win.page_keys)
        win.show_page("network")
        self.assertEqual(calls, [["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device", "status"]])
        devices = win.findChild(QPlainTextEdit, "network_devices").toPlainText()
        self.assertIn("wlan0 · wifi · connected", devices)
        self.assertNotIn("CafeSecretSSID", devices)
        ids = {button.property("action-id") for button in win.findChildren(QPushButton) if button.property("action-id")}
        self.assertTrue({"fix.network", "dns.default", "dns.cloudflare", "dns.quad9"} <= ids)
        win.close()

    def test_probe_failure_is_explained_without_connection_details(self):
        from PyQt6.QtWidgets import QLabel
        from sunshine_toolbox import gui
        win = gui.Toolbox(CATS, ACTIONS, probe=lambda command, timeout=20: (127, ""), home_probes=False)
        win._async = lambda fn, then: then(fn())
        win.show_page("network")
        self.assertIn("unavailable", win.findChild(QLabel, "network_status").text().lower())
        win.close()


class RecoverySummaryTests(unittest.TestCase):
    def test_known_backends_get_plain_language_labels(self):
        from sunshine_toolbox.recovery import snapshot_backend_summary
        self.assertIn("Snapper", snapshot_backend_summary(0, "snapper\n"))
        self.assertIn("Timeshift", snapshot_backend_summary(0, "timeshift\n"))
        self.assertIn("switched off", snapshot_backend_summary(0, "none\n"))

    def test_unknown_or_failed_probe_is_reported_as_unavailable(self):
        from sunshine_toolbox.recovery import snapshot_backend_summary
        self.assertIn("not configured", snapshot_backend_summary(0, ""))
        self.assertIn("could not be identified", snapshot_backend_summary(0, "new-backend"))
        self.assertIn("could not be identified", snapshot_backend_summary(0, "Snapper"))
        self.assertIn("could not be identified", snapshot_backend_summary(0, "TIMESHIFT"))
        self.assertIn("unavailable", snapshot_backend_summary(127, "snapper"))


class CatalogueTests(unittest.TestCase):
    def test_parity_areas_present(self):
        have = {c["id"] for c in CATS}
        self.assertTrue({"maintenance", "repair", "components", "settings", "gaming", "kernels", "bootopts", "diagnostics", "configs", "services"} <= have)
        for needed in ("update.system", "mirrors.arch", "pacman.keys", "clean.cache", "clean.orphans", "pacman.reinstall-native", "reset.bash",
                       "dns.cloudflare", "service.enable", "kernel.install", "grub.timeout", "diag.report", "containers.docker", "firewall.ufw"):
            self.assertIn(needed, ACTIONS)

    def test_recovery_actions_declare_commands_and_privilege(self):
        self.assertIn("sunshine-doctor", ACTIONS["doctor.check"].requires)
        self.assertIn("sunshine-doctor", ACTIONS["doctor.fix"].requires)
        self.assertTrue(ACTIONS["doctor.check"].root)
        self.assertIn("sunshine-boot-repair", ACTIONS["boot.repair"].requires)
        self.assertTrue(ACTIONS["snapshot.status"].root)

    def test_gaming_system_actions_use_polkit_and_setup_confirms_changes(self):
        for action_id in ("gaming.setup", "gaming.status"):
            action = ACTIONS[action_id]
            self.assertTrue(action.root, action_id)
            self.assertIn("sunshine-gaming", action.requires)
        self.assertTrue(ACTIONS["gaming.setup"].confirm)
        self.assertTrue(ACTIONS["drivers.detect"].root)
        self.assertIn("sunshine-drivers", ACTIONS["drivers.detect"].requires)
        self.assertFalse(ACTIONS["drivers.detect"].live)
        self.assertIn("GameMode group membership", ACTIONS["gaming.setup"].description)

    def test_every_action_builds(self):
        sample = {"unit": "sshd.service", "packages": ["vim"], "username": "u", "group": "wheel", "kernel": "linux-zen", "first": "1", "second": "2", "seconds": "5", "level": "5", "label": "x", "desktop": "xfce"}
        for a in ACTIONS.values():
            params = {k: sample[k] for k in a.placeholders()}
            catalogue.build(a, params)
            if a.kind == "toggle":
                catalogue.build(a, params, off=True)

    def test_injection_and_option_smuggling_refused(self):
        for aid, params in [("service.stop", {"unit": "a.service; rm -rf /"}), ("service.stop", {"unit": "--user.service"}),
                            ("package.install", {"packages": ["--overwrite=*"]}), ("package.install", {"packages": ["a b"]}), ("package.install", {"packages": []}),
                            ("grub.timeout", {"seconds": "999"}), ("user.add-group", {"username": "u", "group": "../x"}),
                            ("kernel.install", {"kernel": "bash"}), ("clean.cache", {"extra": "1"}), ("service.stop", {})]:
            with self.assertRaises(catalogue.CatalogueError, msg=(aid, params)):
                catalogue.build(ACTIONS[aid], params)

    def test_whole_queue_is_checked_before_anything_runs(self):
        with self.assertRaises(catalogue.CatalogueError):
            runner.plan([{"id": "clean.cache"}, {"id": "nope.x"}], ACTIONS)
        with self.assertRaises(catalogue.CatalogueError):
            runner.plan([{"id": "clean.cache", "off": True}], ACTIONS)
        with self.assertRaises(catalogue.CatalogueError):
            runner.plan([{"id": "clean.cache", "run": [["rm", "-rf", "/"]]}], ACTIONS)

    def test_catalogue_rejects_dangerous_definitions(self):
        for bad in ({"id": "a.b", "title": "t", "description": "d", "run": [["bash", "-c", "echo {x}"]], "params": {"x": ".*"}},
                    {"id": "a.b", "title": "t", "description": "d", "run": [["{x}"]], "params": {"x": ".*"}},
                    {"id": "a.b", "title": "t", "description": "d", "run": [["true", "{x}"]]},
                    {"id": "a.b", "title": "t", "description": "d", "run": [["true"]], "surprise": 1}):
            with self.assertRaises(catalogue.CatalogueError):
                catalogue.parse(bad, "c", "s", "test")


class RunnerTests(unittest.TestCase):
    def steps(self, *cmds):
        acts = {f"t.{i}": catalogue.parse({"id": f"t.{i}", "title": f"T{i}", "description": "d", "run": [list(c)], "root": False, "live": True}, "c", "s", "t") for i, c in enumerate(cmds)}
        return runner.plan([{"id": k} for k in acts], acts)

    def test_sequential_and_stop_on_failure(self):
        mark = tempfile.mktemp()
        out = io.StringIO()
        res = runner.run_steps(self.steps(["true"], ["false"], ["touch", mark]), out=out, live=False)
        self.assertEqual([r["rc"] for r in res], [0, 1, None])
        self.assertFalse(os.path.exists(mark))
        res = runner.run_steps(self.steps(["false"], ["touch", mark]), out=io.StringIO(), live=False, keep_going=True)
        self.assertEqual([r["rc"] for r in res], [1, 0]); self.assertTrue(os.path.exists(mark))

    def test_missing_program_and_live_refusal(self):
        res = runner.run_steps(self.steps(["definitely-not-a-program"]), out=io.StringIO(), live=False)
        self.assertEqual(res[0]["rc"], 127)
        a = {"x.y": catalogue.parse({"id": "x.y", "title": "t", "description": "d", "run": [["true"]]}, "c", "s", "t")}
        res = runner.run_steps(runner.plan([{"id": "x.y"}], a), out=io.StringIO(), live=True)
        self.assertEqual(res[0]["rc"], 3)

    def test_root_environment_is_clean(self):
        os.environ["LD_PRELOAD_TEST"] = "x"
        self.assertNotIn("LD_PRELOAD_TEST", runner.environment(root=True))

    def test_segments_keep_order(self):
        q = [{"id": "clean.cache"}, {"id": "clean.journal"}, {"id": "diag.info"}, {"id": "update.system"}, {"id": "boot.menu"}]
        self.assertEqual([k for k, _ in cli.segments(q, ACTIONS)], ["root", "user", "terminal", "root"])


class HelperTests(unittest.TestCase):
    def test_helper_refuses_without_root(self):
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {TOP!r}); from sunshine_toolbox.helper import main; sys.exit(main())"], input="{}", capture_output=True, text=True)
        self.assertEqual(r.returncode, 126)


class SysToolTests(unittest.TestCase):
    TOOL = os.path.join(TOP, "bin", "sunshine-toolbox-sys")

    def run_tool(self, root, *args, home=None):
        env = dict(os.environ, SUNSHINE_ROOT=root, HOME=home or root)
        return subprocess.run([sys.executable, self.TOOL, *args], capture_output=True, text=True, env=env)

    def test_grub_edits(self):
        root = tempfile.mkdtemp(); os.makedirs(root + "/etc/default")
        open(root + "/etc/default/grub", "w").write('GRUB_TIMEOUT=5\nGRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 nowatchdog"\n')
        self.assertEqual(self.run_tool(root, "grub-timeout", "10").returncode, 0)
        self.assertEqual(self.run_tool(root, "grub-loglevel", "5").returncode, 0)
        text = open(root + "/etc/default/grub").read()
        self.assertIn("GRUB_TIMEOUT=10", text); self.assertIn('GRUB_CMDLINE_LINUX_DEFAULT="loglevel=5 nowatchdog"', text)
        self.assertNotEqual(self.run_tool(root, "grub-loglevel", "345").returncode, 0)

    def test_reset_config_keeps_backup_and_never_deletes_without_default(self):
        root = tempfile.mkdtemp(); home = tempfile.mkdtemp(); os.makedirs(root + "/etc/skel")
        open(home + "/.bashrc", "w").write("mine")
        self.assertNotEqual(self.run_tool(root, "reset-config", "bash", home=home).returncode, 0)
        self.assertEqual(open(home + "/.bashrc").read(), "mine")
        open(root + "/etc/skel/.bashrc", "w").write("default")
        self.assertEqual(self.run_tool(root, "reset-config", "bash", home=home).returncode, 0)
        self.assertEqual(open(home + "/.bashrc").read(), "default")
        found = [os.path.join(d, f) for d, _, fs in os.walk(home + "/.config/sunshine-backup") for f in fs]
        self.assertEqual([open(p).read() for p in found], ["mine"])


class RecoveryPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def make_window(self, live=False, home_probes=False):
        from sunshine_toolbox import gui
        calls = []
        def probe(command, timeout=20):
            calls.append(command)
            return 0, "snapper"
        win = gui.Toolbox(CATS, ACTIONS, probe=probe, live=live, home_probes=home_probes)
        win._async = lambda fn, then: then(fn())
        return win, calls

    def test_recovery_page_uses_only_unprivileged_backend_probe(self):
        from PyQt6.QtWidgets import QLabel
        win, calls = self.make_window(home_probes=False)
        self.assertIn("recovery", win.page_keys)
        self.assertIn("not backup", win.findChild(QLabel, "recovery_disclaimer").text().lower())
        win.refresh_recovery()
        self.assertEqual(calls, [["sunshine-snapshot", "backend"]])
        self.assertIn("Snapper", win.snapshot_backend_label.text())
        win.close()

    def test_home_opens_recovery_and_uses_only_backend_probe(self):
        from PyQt6.QtWidgets import QPushButton
        win, calls = self.make_window(home_probes=False)
        win._async = lambda fn, then: then(fn())
        summary = win.snapshot_backend_status()
        self.assertIn("Snapper", summary)
        self.assertEqual(calls, [["sunshine-snapshot", "backend"]])
        button = win.findChild(QPushButton, "open_recovery")
        self.assertIsNotNone(button)
        button.click()
        self.assertEqual(win.page_keys[win.nav.currentRow()], "recovery")
        self.assertEqual(calls, [["sunshine-snapshot", "backend"], ["sunshine-snapshot", "backend"]])
        win.close()

    def test_installed_home_startup_uses_only_backend_probe(self):
        import time
        win, calls = self.make_window(live=False, home_probes=True)
        deadline = time.monotonic() + 2
        while not calls and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertEqual(calls, [["sunshine-snapshot", "backend"]])
        self.app.processEvents()
        self.assertIn("Snapper", win.status_labels["snapshots"].text())
        win.close()

    def test_live_home_never_labels_live_backend_as_installed_status(self):
        import time
        win, calls = self.make_window(live=True, home_probes=True)
        deadline = time.monotonic() + 2
        while "checking" in win.status_labels["snapshots"].text().lower() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertEqual(calls, [])
        self.assertIn("live session", win.status_labels["snapshots"].text().lower())
        win.close()

    def test_home_content_does_not_force_horizontal_clipping(self):
        win, _ = self.make_window(home_probes=False)
        win.resize(1280, 800)
        win.show()
        self.app.processEvents()
        home = win.pages.widget(win.page_keys.index("home"))
        self.assertLessEqual(home.widget().width(), home.viewport().width())
        win.close()

    def test_recovery_view_fits_compact_window_without_overlapping_queue(self):
        from PyQt6.QtWidgets import QFrame
        from sunshine_toolbox import gui
        win, _ = self.make_window(home_probes=False)
        win.resize(960, 600)
        win.setStyleSheet(gui.STYLE)
        win.show_page("recovery")
        win.show()
        self.app.processEvents()
        page = win.pages.widget(win.page_keys.index("recovery"))
        self.assertLessEqual(page.widget().width(), page.viewport().width())
        queue = win.findChild(QFrame, "side")
        self.assertLessEqual(queue.geometry().right(), win.rect().right())
        win.close()

    def test_navigation_and_queue_controls_fit_normal_window(self):
        win, _ = self.make_window(home_probes=False)
        win.resize(1280, 800)
        win.show()
        self.app.processEvents()
        nav = win.nav
        for row in range(nav.count()):
            text = nav.item(row).text()
            self.assertLessEqual(nav.fontMetrics().horizontalAdvance(text), nav.width() - 24, text)
        self.assertLessEqual(win.keep_going.fontMetrics().horizontalAdvance(win.keep_going.text()) + 34,
                             win.keep_going.width())
        win.close()

    def test_recovery_explains_actions_and_disables_missing_commands(self):
        from dataclasses import replace
        from PyQt6.QtWidgets import QLabel, QPushButton
        from sunshine_toolbox import gui
        actions = dict(ACTIONS)
        actions["boot.repair"] = replace(ACTIONS["boot.repair"], requires=["missing-sunshine-boot-repair"])
        win = gui.Toolbox(CATS, actions, probe=lambda command, timeout=20: (0, "snapper"), live=False, home_probes=False)
        descriptions = {widget.text() for widget in win.recovery_page.findChildren(QLabel)}
        self.assertTrue(any(text.startswith("Reinstall GRUB and rebuild the boot files.") for text in descriptions))
        repair = next(button for button in win.recovery_page.findChildren(QPushButton)
                      if button.property("action-id") == "boot.repair")
        self.assertFalse(repair.isEnabled())
        self.assertTrue(any("missing-sunshine-boot-repair" in text for text in descriptions))
        win.close()

        actions = dict(ACTIONS)
        del actions["boot.repair"]
        win = gui.Toolbox(CATS, actions, probe=lambda command, timeout=20: (0, "snapper"), live=False, home_probes=False)
        self.assertFalse(any(button.property("action-id") == "boot.repair"
                             for button in win.recovery_page.findChildren(QPushButton)))
        win.close()

    def test_recovery_routes_match_installed_and_live_modes(self):
        from PyQt6.QtWidgets import QPushButton
        from sunshine_toolbox import gui
        installed, _ = self.make_window(live=False, home_probes=False)
        installed_ids = {b.property("action-id") for b in installed.findChildren(QPushButton) if b.property("action-id")}
        self.assertIn("boot.repair", installed_ids)
        self.assertIn("doctor.check", installed_ids)
        self.assertNotIn("rescue.installed", installed_ids)
        installed.close()

        live, _ = self.make_window(live=True, home_probes=False)
        live_ids = {b.property("action-id") for b in live.findChildren(QPushButton) if b.property("action-id")}
        self.assertIn("rescue.installed", live_ids)
        self.assertIn("doctor.check", live_ids)
        self.assertNotIn("doctor.fix", live_ids)
        self.assertNotIn("boot.repair", live_ids)
        live.close()


class GuiTests(unittest.TestCase):
    """The window, offscreen: queueing, reordering and a real run of harmless user steps."""

    def test_queue_and_run(self):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        os.environ["XDG_STATE_HOME"] = tempfile.mkdtemp()
        try:
            from PyQt6.QtCore import QEventLoop, QTimer
            from PyQt6.QtWidgets import QApplication
            from sunshine_toolbox import gui
        except ImportError:
            self.skipTest("PyQt6 not installed")
        app = QApplication.instance() or QApplication([])
        acts = dict(ACTIONS)
        for n, cmd in (("t.ok", ["true"]), ("t.bad", ["false"]), ("t.after", ["true"])):
            acts[n] = catalogue.parse({"id": n, "title": n, "description": "d", "run": [cmd], "root": False, "live": True}, "maintenance", "Test", "t")
        win = gui.Toolbox(CATS, acts, home_probes=False)
        for n in ("t.ok", "t.after", "t.bad"):
            self.assertTrue(win.enqueue(n))
        win.queue_list.setCurrentRow(2); win.move(-1)
        self.assertEqual([q["id"] for q in win.queue], ["t.ok", "t.bad", "t.after"])
        # run user steps in this process (the packaged command is not installed during tests)
        def fake_segment():
            st = win.running
            if not st["segments"] or (st["failed"] and not st["keep"]):
                return win._finish()
            kind, items = st["segments"].pop(0)
            st["segment"] = {"kind": kind, "items": items, "ended": 0, "buffer": ""}
            buf = io.StringIO()
            runner.run_steps(runner.plan(items, acts), out=buf, live=False)
            for line in buf.getvalue().splitlines():
                win._line(line)
            st["done_before"] += len(items); fake_segment()
        win._next_segment = fake_segment
        win.start_queue(confirmed=True)
        marks = [win.step_list.item(i).text()[0] for i in range(win.step_list.count())]
        self.assertEqual(marks, ["✔", "✘", "–"])
        self.assertEqual([q["id"] for q in win.queue], ["t.bad", "t.after"])   # what failed or did not run stays queued
        win.close()


class WarningCodeTests(unittest.TestCase):
    def test_preflight_warnings_do_not_hold_back_the_queue_but_blockers_do(self):
        self.assertEqual(ACTIONS["update.preflight"].warn_codes, [1])
        for code, expected in ((1, [0, 0]), (2, [2, None])):
            acts = {i: catalogue.parse({"id": i, "title": i, "description": "d", "run": [c], "root": False, "warn_codes": [1]}, "c", "s", "t")
                    for i, c in (("t.check", ["sh", "-c", f"exit {code}"]), ("t.next", ["true"]))}
            res = runner.run_steps(runner.plan([{"id": i} for i in acts], acts), out=io.StringIO(), live=False)
            self.assertEqual([r["rc"] for r in res], expected)


class RestorePointActionTests(unittest.TestCase):
    def test_list_and_preview_are_numeric_only_and_go_through_polkit(self):
        self.assertTrue(ACTIONS["snapshot.list"].root)
        self.assertEqual(catalogue.build(ACTIONS["snapshot.changes"], {"first": "3", "second": "7"}),
                         [["sunshine-snapshot", "changes", "3", "7"]])
        for bad in ("-1", "1..2", "x"):
            with self.assertRaises(catalogue.CatalogueError):
                catalogue.build(ACTIONS["snapshot.changes"], {"first": bad, "second": "7"})


class KeepHealthyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_safe_update_orders_the_check_first_and_stops_on_failure(self):
        from dataclasses import replace
        from sunshine_toolbox import gui
        acts = dict(ACTIONS)
        for i in ("update.preflight", "update.system", "doctor.check"):
            acts[i] = replace(ACTIONS[i], requires=[])
        win = gui.Toolbox(CATS, acts, live=False, home_probes=False)
        win.enqueue("update.system")
        win.keep_going.setChecked(True)
        win.queue_safe_update()
        self.assertEqual([q["id"] for q in win.queue], ["update.preflight", "update.system", "doctor.check"])
        self.assertFalse(win.keep_going.isChecked())
        win.close()


class StructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def window(self, reply):
        from sunshine_toolbox import gui
        win = gui.Toolbox(CATS, ACTIONS, probe=lambda c, timeout=20: reply, live=False, home_probes=False)
        win._async = lambda fn, then: then(fn())
        self.addCleanup(win.close)
        return win

    def test_every_action_is_on_some_page(self):
        from PyQt6.QtWidgets import QPushButton
        from sunshine_toolbox import gui
        shown = set()
        for live in (False, True):
            win = gui.Toolbox(CATS, ACTIONS, live=live, home_probes=False)
            shown |= {b.property("action-id") for b in win.findChildren(QPushButton) if b.property("action-id")}
            win.close()
        # services and apps are driven from their tables
        missing = {a.id for a in ACTIONS.values() if a.category != "services"} - shown
        self.assertEqual(missing, set())

    def test_old_page_names_still_open_a_page(self):
        win = self.window((1, ""))
        for old, new in (("maintenance", "update"), ("repair", "recovery"), ("bootopts", "kernels"), ("healthy", "home")):
            win.show_page(old)
            self.assertEqual(win.page_keys[win.nav.currentRow()], new)

    def test_unused_packages_are_listed_before_removal(self):
        win = self.window((0, "liba\nlibb"))
        win.show_page("update")
        self.assertIn("liba, libb", win.orphan_label.text())
        self.assertTrue(win.orphan_button.isEnabled() or ACTIONS["clean.orphans"].missing())
        self.assertEqual(win.queue, [])

    def test_no_unused_packages_and_failed_check_cannot_be_queued(self):
        for reply, word in (((1, ""), "None"), ((127, ""), "Could not")):
            win = self.window(reply)
            win.show_page("update")
            self.assertIn(word, win.orphan_label.text())
            self.assertFalse(win.orphan_button.isEnabled())

    def test_queue_panel_shows_only_with_content_and_search_spans_pages(self):
        from PyQt6.QtWidgets import QPushButton
        win = self.window((1, ""))
        self.assertTrue(win.side.isHidden())
        win.enqueue("clean.journal", params={})
        self.assertFalse(win.side.isHidden())
        win.search.setText("dns")
        ids = {b.property("action-id") for b in win.results_page.findChildren(QPushButton)}
        self.assertIn("dns.quad9", ids)
        win.search.setText("journal")
        self.assertEqual([b.text() for b in win.results_page.findChildren(QPushButton)][:1], ["Queued ✔"])
        win.search.clear()
        win.clear_queue()
        self.assertTrue(win.side.isHidden())


STUB_THEME = """
import json, os
DEFAULT = {"id": "world-sunshine-os", "label": "Sunshine OS", "bg": "#100b20", "surface": "#211a35", "primary": "#ffbd51", "secondary": "#f6e8ce"}
def conf_paths(): return ("/nonexistent", os.environ["STUB_CONF"])
def themes(): return {DEFAULT["id"]: DEFAULT}
def settings():
    values = dict(l.split("=", 1) for l in (open(conf_paths()[1]).read().splitlines() if os.path.exists(conf_paths()[1]) else []))
    return {"palette": values.get("palette", DEFAULT["id"]), "opacity": int(values.get("opacity", 70)), "theme": "auto"}
def save(values):
    if os.environ.get("STUB_READONLY"): return False
    with open(conf_paths()[1], "a") as f: f.writelines(f"{k}={v}\\n" for k, v in values.items())
    return True
def roles(theme): return {"text": "#111111", "text_muted": "#222222", "accent": "#333333", "on_accent": "#ffffff", "success_text": "#444444", "danger_text": "#555555"}
def alphas(theme, opacity): return {"window": opacity, "rail": 78, "card": 85}
"""


class SharedThemeTests(unittest.TestCase):
    def setUp(self):
        from sunshine_toolbox import theme
        self.theme = theme
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        (self.dir / "sunshine_theme.py").write_text(STUB_THEME)
        self.old = self.dir / "look.json"
        self.conf = self.dir / "tools.conf"
        patches = [mock.patch.dict(os.environ, {"STUB_CONF": str(self.conf)}), mock.patch.object(theme, "SHARED", theme._load_shared(self.dir)),
                   mock.patch.object(theme, "CONFIG", self.old)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_missing_or_broken_module_is_not_used(self):
        self.assertIsNone(self.theme._load_shared(self.dir / "nowhere"))
        (self.dir / "sunshine_theme.py").write_text("raise RuntimeError('broken')")
        self.assertIsNone(self.theme._load_shared(self.dir))

    def test_colours_and_settings_come_from_it(self):
        self.assertEqual(self.theme.palette(self.theme.SHARED.DEFAULT)["muted"], "#222222")
        self.theme.save({"theme": "nordic", "opacity": 90})
        self.assertEqual(self.theme.load(), {"theme": "nordic", "opacity": 90})

    def test_old_look_file_is_moved_once(self):
        self.old.write_text('{"theme": "gruvbox", "opacity": 85}')
        self.assertEqual(self.theme.load(), {"theme": "gruvbox", "opacity": 85})
        self.assertFalse(self.old.exists())
        self.assertTrue(self.old.with_name("look.json.migrated").exists())

    def test_migration_keeps_the_persons_setting_and_drops_the_old_default(self):
        self.conf.write_text("opacity=60\n")
        self.old.write_text('{"theme": "sunshine", "opacity": 85}')
        self.assertEqual(self.theme.load(), {"theme": "world-sunshine-os", "opacity": 60})

    def test_old_file_stays_when_it_cannot_be_saved(self):
        self.old.write_text('{"theme": "gruvbox", "opacity": 85}')
        with mock.patch.dict(os.environ, {"STUB_READONLY": "1"}):
            self.theme.load()
        self.assertTrue(self.old.exists())


class LookTests(unittest.TestCase):
    def test_saved_look_is_read_back_and_bad_values_fall_back(self):
        from sunshine_toolbox import theme
        path = os.path.join(tempfile.mkdtemp(), "look.json")
        self.assertEqual(theme.load(path), {"theme": "sunshine", "opacity": 70})
        theme.save({"theme": "x", "opacity": 85}, path)
        self.assertEqual(theme.load(path), {"theme": "x", "opacity": 85})
        for bad in ('{"opacity": 5}', '{"opacity": "a"}', "[1]", "junk"):
            open(path, "w").write(bad)
            self.assertIn(theme.load(path)["opacity"], (40, 70), bad)

    def test_every_theme_keeps_text_readable(self):
        from sunshine_toolbox import theme
        for key, entry in theme.themes().items():
            colours = theme.palette(entry)
            for role in ("text", "muted"):
                self.assertGreaterEqual(theme.contrast(colours[role], colours["surface"]), 4.5, (key, role))
            self.assertGreaterEqual(theme.contrast(colours["on_accent"], colours["accent"]), 3.0, key)

    def test_only_backgrounds_are_see_through(self):
        from sunshine_toolbox import theme
        self.assertEqual(theme.window_colour(theme.DEFAULT, 70)[3], round(255 * 0.7))
        self.assertIn("QMessageBox, QInputDialog, QDialog { background: #1d1526; }", theme.stylesheet(theme.DEFAULT, 70))


class LogDumpTests(unittest.TestCase):
    """The sender runs against a fake gh, so nothing leaves the machine."""

    def run_dump(self, report_text, answer, *extra):
        work = tempfile.mkdtemp()
        calls = os.path.join(work, "calls")
        with open(os.path.join(work, "gh"), "w") as f:
            f.write(f"""#!/bin/sh
echo "$@" >> {calls}
case "$*" in
  *permissions.push*) echo true;;
  *"api user"*) echo someone;;
  *"git/ref/heads/log_dump"*) echo abc123;;
  "pr create"*) echo https://example.invalid/pr/1;;
esac
[ -t 0 ] || cat >/dev/null
""")
        os.chmod(os.path.join(work, "gh"), 0o755)
        for name, text in (("report.txt", report_text), ("tty", answer)):
            open(os.path.join(work, name), "w").write(text)
        env = dict(os.environ, PATH=work + os.pathsep + os.environ["PATH"], SUNSHINE_LOG_TTY=os.path.join(work, "tty"))
        r = subprocess.run([sys.executable, os.path.join(TOP, "bin", "sunshine-log-dump"), os.path.join(work, "report.txt"), *extra],
                           capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
        sent = open(calls).read() if os.path.exists(calls) else ""
        return r, sent

    def test_sends_only_after_a_typed_yes(self):
        r, sent = self.run_dump("all clean\n", "y\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("pr create -R tak0dan/SunshineOS_Development-Testing --base log_dump", sent)
        self.assertIn("contents/logs/dumps/support-", sent)
        for answer in ("\n", "n\n", "yes please\n"):
            r, sent = self.run_dump("all clean\n", answer)
            self.assertEqual(r.returncode, 1)
            self.assertNotIn("pr create", sent)
            self.assertNotIn("-X PUT", sent)

    def test_dry_run_and_leftover_secrets_send_nothing(self):
        r, sent = self.run_dump("all clean\n", "y\n", "--dry-run")
        self.assertEqual((r.returncode, sent), (0, ""))
        for text in ("-----BEGIN OPENSSH PRIVATE KEY-----\n", "token ghp_" + "a" * 30 + "\n"):
            r, sent = self.run_dump(text, "y\n")
            self.assertEqual(r.returncode, 1)
            self.assertNotIn("pr create", sent)


class VisualsButtonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_button_follows_whether_the_chooser_is_installed(self):
        from unittest import mock
        from PyQt6.QtWidgets import QPushButton
        from sunshine_toolbox import gui
        for found, enabled in ((None, False), ("/usr/bin/sunshine-visuals-gui", True)):
            with mock.patch.object(gui.shutil, "which", return_value=found):
                win = gui.Toolbox(CATS, ACTIONS, home_probes=False)
            button = win.findChild(QPushButton, "start_visuals")
            self.assertEqual(button.isEnabled(), enabled)
            with mock.patch.object(gui.QProcess, "startDetached") as start:
                button.click()
            self.assertEqual(start.called, enabled)
            win.close()


class CompactLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_pages_neither_cut_text_nor_scroll_sideways_at_the_smallest_size(self):
        from PyQt6.QtWidgets import QLabel
        from sunshine_toolbox import gui
        self.app.setStyleSheet(gui.STYLE)
        self.addCleanup(self.app.setStyleSheet, "")
        for live in (False, True):
            win = gui.Toolbox(CATS, ACTIONS, probe=lambda c, timeout=20: (0, "snapper"), live=live, home_probes=False)
            win._async = lambda fn, then: then(fn())
            win.resize(960, 600)
            win.show()
            for key in ("home", "update", "recovery", "network", "kernels"):
                win.show_page(key)
                for _ in range(5):
                    self.app.processEvents()
                page = win.pages.widget(win.page_keys.index(key))
                self.assertLessEqual(page.widget().minimumSizeHint().width(), page.viewport().width(), key)
                for text in page.widget().findChildren(QLabel):
                    if text.wordWrap() and text.isVisible():
                        self.assertGreaterEqual(text.height(), text.heightForWidth(text.width()), (key, text.text()))
            win.close()

if __name__ == "__main__":
    unittest.main()
