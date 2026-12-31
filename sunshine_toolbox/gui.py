"""The window: grouped pages on the left, tools in the middle, the queue on the right when it holds something; a run view with live progress."""
from __future__ import annotations

import getpass
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import tomllib
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFontDatabase, QIcon, QPainter, QTextCursor
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
                             QComboBox, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                             QScrollArea, QSlider, QStackedWidget, QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import catalogue, cli, runner, theme
from .network import parse_nmcli_devices
from .recovery import snapshot_backend_summary

HISTORY = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "sunshine-toolbox" / "history.json"
APP_CATALOGUES = [os.environ.get("SUNSHINE_APP_CATALOGUE", ""), "/usr/share/sunshine/catalogue.toml"]
# the visuals chooser is a separate command (sunshine-visuals-gui); the button only starts it
VISUALS_COMMAND = ["sunshine-visuals-gui"]
USUAL = ["update.preflight", "pacman.keys", "mirrors.arch", "update.system", "clean.cache", "doctor.check"]
# navigation: group heading, then (page key, title); a heading has no page of its own
NAV = [(None, [("home", "Home")]),
       ("Care", [("update", "Update and clean"), ("recovery", "Fix and recover"), ("diagnostics", "Reports")]),
       ("System", [("network", "Network"), ("kernels", "Kernels and boot"), ("services", "Services"), ("settings", "Settings"), ("components", "Components")]),
       ("Software", [("apps", "Apps"), ("gaming", "Games")]),
       ("More", [("configs", "Config reset"), ("history", "History")])]
# older page names (other tools may still pass them to --page)
ALIASES = {"start": "home", "healthy": "home", "maintenance": "update", "repair": "recovery", "bootopts": "kernels"}

# the built-in look, before the person's choice is applied
STYLE = theme.stylesheet(theme.DEFAULT, theme.DEFAULT_OPACITY)


class WrapLabel(QLabel):
    """A wrapped label that keeps the height its text needs; scrolled pages would otherwise squeeze it and cut lines off."""

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.wordWrap():
            self.setMinimumHeight(self.heightForWidth(self.width()))


def label(text, name=None, wrap=True):
    w = WrapLabel(text)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.TextFormat.PlainText)
    if name:
        w.setObjectName(name)
    return w


def output(cmd, timeout=20):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


class Bridge(QObject):
    """Carries results from background threads to the window's thread."""
    done = pyqtSignal(object, object)


class Toolbox(QWidget):
    def __init__(self, categories, actions, probe=output, live=None, home_probes=True):
        super().__init__()
        self.categories, self.actions = categories, actions
        self.probe = probe
        self.home_probes = home_probes
        self.queue: list[dict] = []
        self.workers: list[threading.Thread] = []
        self.bridge = Bridge(self)
        self.bridge.done.connect(lambda then, result: then(result))
        self.running = None
        self.live = os.path.isdir("/run/archiso") if live is None else bool(live)
        self.setWindowTitle("Sunshine Toolbox")
        self.setObjectName("root")
        self.resize(1180, 760)
        self.setMinimumSize(960, 600)

        self.queue_buttons: list[QPushButton] = []
        self.orphans: list[str] = []
        self.look = theme.load()
        self.themes = theme.themes()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        rail = QFrame(objectName="rail")
        rail.setFixedWidth(220)
        rail_col = QVBoxLayout(rail)
        rail_col.setContentsMargins(0, 12, 0, 8)
        self.search = QLineEdit(placeholderText="Search all tools", objectName="search")
        self.search.setClearButtonEnabled(True)
        rail_col.addWidget(self.search)
        self.nav = QListWidget(objectName="nav")
        rail_col.addWidget(self.nav, 1)
        self.pages = QStackedWidget()
        row.addWidget(rail)
        middle = QStackedWidget()
        middle.addWidget(self.pages)
        self.middle = middle
        row.addWidget(middle, 1)
        self.side = self._queue_panel()
        row.addWidget(self.side)

        builders = {"home": self._home_page, "update": self._update_page, "recovery": self._recovery_page,
                    "diagnostics": lambda: self._category_page("diagnostics", "Reports", "Read what this computer says about itself. Reports stay on this computer."),
                    "network": self._network_page, "kernels": self._kernels_page, "services": self._services_page,
                    "settings": self._settings_page,
                    "components": lambda: self._category_page("components", "Components", "Add or remove parts of the system."),
                    "apps": self._apps_page,
                    "gaming": lambda: self._category_page("gaming", "Games", "Launchers, compatibility tools and drivers."),
                    "configs": lambda: self._category_page("configs", "Config reset", "Go back to the Sunshine defaults. Your current file is kept as a backup."),
                    "history": self._history_page}
        self.page_keys = []
        for group, entries in NAV:
            if group:
                self._add_page(None, group, QWidget())
            for key, title in entries:
                widget = builders[key]()
                if key == "recovery":
                    self.recovery_page = widget
                if key == "network":
                    self.network_page = widget
                self._add_page(key, title, widget)
        self.results_page = QWidget()
        self.pages.addWidget(self.results_page)
        self.search.textChanged.connect(self._search)
        self.nav.currentRowChanged.connect(self._show_page)
        self.nav.setCurrentRow(0)
        self.run_view = self._run_view()
        middle.addWidget(self.run_view)
        self.refresh_queue()

    # ------------------------------------------------------------ frame
    def _add_page(self, key, title, widget):
        self.page_keys.append(key)
        item = QListWidgetItem(title)
        if key is None:
            item.setFlags(Qt.ItemFlag.NoItemFlags)
        self.nav.addItem(item)
        self.pages.addWidget(widget)

    def show_page(self, key):
        key = ALIASES.get(key, key)
        if key in self.page_keys:
            self.search.clear()
            self.nav.setCurrentRow(self.page_keys.index(key))

    def _show_page(self, index):
        if index < 0:
            return
        self.pages.setCurrentIndex(index)
        if self.running is None:
            self.middle.setCurrentIndex(0)
        key = self.page_keys[index]
        if key == "services" and not self.service_table.rowCount():
            self.load_services()
        if key == "apps" and not self.app_tree.topLevelItemCount():
            self.load_apps()
        if key == "history":
            self.load_history()
        if key == "recovery":
            self.refresh_recovery()
        if key == "network":
            self.refresh_network()
        if key == "update":
            self.load_orphans()

    def _search(self, text):
        """Results from every page at once; clearing the box returns to the page you were on."""
        words = text.lower().split()
        if not words:
            self.pages.setCurrentIndex(max(self.nav.currentRow(), 0))
            return
        found = [a for a in self.actions.values() if all(w in f"{a.title} {a.description} {a.section}".lower() for w in words)]
        page, col = self._page("Search results", f"{len(found)} tool(s) match “{text.strip()}”." if found else "Nothing matches. Try a shorter word.")
        if found:
            col.addWidget(self._panel([self._row(a) for a in found]))
        col.addStretch(1)
        index = self.pages.indexOf(self.results_page)
        self.pages.removeWidget(self.results_page)
        self.results_page.deleteLater()
        self.results_page = self._scroll(page)
        self.queue_buttons = [b for b in self.queue_buttons if not sip.isdeleted(b)]
        self.pages.insertWidget(index, self.results_page)
        self.pages.setCurrentIndex(index)
        if self.running is None:
            self.middle.setCurrentIndex(0)

    # ------------------------------------------------------------ building blocks: every page is made of these
    def _page(self, title, subtitle):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(24, 18, 24, 16)
        col.setSpacing(8)
        col.addWidget(label(title, "h1"))
        col.addWidget(label(subtitle, "lead"))
        return page, col

    def _panel(self, rows):
        """One bordered group; the rows inside are divided by hairlines."""
        panel = QFrame(objectName="card")
        panel.setMaximumWidth(860)
        col = QVBoxLayout(panel)
        col.setContentsMargins(16, 4, 16, 4)
        col.setSpacing(0)
        for n, row in enumerate(rows):
            if n:
                col.addWidget(QFrame(objectName="rule"))
            col.addWidget(row)
        return panel

    def _line_row(self, title, detail, *controls):
        """Title and explanation on the left, controls on the right. Returns the row and its detail label."""
        row = QWidget(objectName="row")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 10, 0, 10)
        layout.setSpacing(12)
        text = QVBoxLayout()
        text.setSpacing(2)
        text.setAlignment(Qt.AlignmentFlag.AlignVCenter)      # spare height goes around the pair, not between them
        text.addWidget(label(title, "rowtitle"))
        below = label(detail, "muted")
        text.addWidget(below)
        layout.addLayout(text, 1)
        for control in controls:
            layout.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        return row, below

    def _button(self, text, then, name=None, width=140):
        button = QPushButton(text)
        if name:
            button.setObjectName(name)
        button.setMinimumWidth(width)
        button.clicked.connect(lambda _=False: then())
        return button

    def _row(self, action, title=None, button_name=None, primary=False):
        missing = action.missing() if action.kind != "toggle" or not action.packages else []
        blocked = ""
        if missing:
            blocked = "Unavailable: requires " + ", ".join(missing)
        elif self.live and not action.live:
            blocked = "Unavailable in a live session"
        description = action.description + (f"\n{blocked}" if blocked else "")
        button = QPushButton("Add to queue")
        button.setProperty("action-id", action.id)
        button.setMinimumWidth(140)
        button.setObjectName(button_name or ("primary" if primary else ""))
        button.setEnabled(not blocked)
        controls = [button]
        if action.kind == "toggle":
            state = label("", "muted", wrap=False)
            state.setMinimumWidth(40)
            button.setText("Turn on")
            button.setEnabled(False)
            controls = [state, button]
            if not blocked:
                def got(on, state=state, button=button):
                    if sip.isdeleted(button):
                        return
                    on = on is True
                    state.setText("On" if on else "Off")
                    state.setObjectName("good" if on else "muted")
                    state.style().polish(state)
                    button.setText("Turn off" if on else "Turn on")
                    button.setEnabled(True)
                    button.setProperty("on", on)
                self._async(lambda a=action: output(a.state)[0] == 0, got)
                button.clicked.connect(lambda _=False, a=action, b=button: self.enqueue(a.id, off=bool(b.property("on"))))
        else:
            button.clicked.connect(lambda _=False, a=action: self.enqueue(a.id))
            if not blocked and not action.placeholders():
                self.queue_buttons.append(button)
                self._mark_queued(button)
        return self._line_row(title or action.title, description, *controls)[0]

    def _mark_queued(self, button):
        queued = any(q["id"] == button.property("action-id") for q in self.queue)
        button.setText("Queued ✓" if queued else "Add to queue")

    def _sections(self, col, actions):
        """Actions grouped under their catalogue section titles."""
        sections = {}
        for a in actions:
            sections.setdefault(a.section, []).append(a)
        for title, group in sections.items():
            col.addWidget(label(title, "section"))
            col.addWidget(self._panel([self._row(a) for a in group]))

    def _of(self, category):
        return [a for a in self.actions.values() if a.category == category]

    def _category_page(self, category, title, subtitle):
        page, col = self._page(title, subtitle)
        self._sections(col, self._of(category))
        col.addStretch(1)
        return self._scroll(page)

    def _usable(self, action_id):
        action = self.actions.get(action_id)
        return bool(action) and not action.missing() and (action.live or not self.live)

    def queue_safe_update(self):
        """The check must come first, so earlier copies of these steps are moved, and a blocker must stop the update."""
        if self.running is not None:
            return
        steps = [i for i in ("update.preflight", "update.system", "doctor.check") if self._usable(i)]
        self.queue = [q for q in self.queue if q["id"] not in steps]
        self.keep_going.setChecked(False)
        for action_id in steps:
            self.enqueue(action_id)

    def _network_page(self):
        page, col = self._page("Network", "See whether devices are connected and fix what is not. Connection and Wi-Fi names are never read or shown.")
        status = QFrame(objectName="card")
        status.setMaximumWidth(860)
        status_col = QVBoxLayout(status)
        status_col.setContentsMargins(16, 10, 16, 12)
        top, self.network_status_label = self._line_row("Devices", "Network status has not been checked.", self._button("Check again", self.refresh_network))
        self.network_status_label.setObjectName("network_status")
        status_col.addWidget(top)
        self.network_devices = QPlainTextEdit(readOnly=True, objectName="network_devices")
        self.network_devices.setMaximumHeight(130)
        status_col.addWidget(self.network_devices)
        col.addWidget(status)
        for title, ids in (("Troubleshoot", ("fix.network",)), ("DNS server", ("dns.default", "dns.cloudflare", "dns.quad9", "dns.google"))):
            rows = [self._row(self.actions[i]) for i in ids if i in self.actions]
            if rows:
                col.addWidget(label(title, "section"))
                col.addWidget(self._panel(rows))
        col.addStretch(1)
        return self._scroll(page)

    def refresh_network(self):
        command = ["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device", "status"]

        def loaded(result):
            if isinstance(result, Exception):
                rc, text = 127, ""
            else:
                rc, text = result
            devices = parse_nmcli_devices(rc, text)
            self.network_devices.setPlainText("\n".join(" · ".join(row) for row in devices))
            if rc != 0:
                message = "NetworkManager status is unavailable. Check that NetworkManager is running."
            elif devices:
                message = f"NetworkManager reported {len(devices)} device(s)."
            else:
                message = "NetworkManager did not report any network devices."
            self.network_status_label.setText(message)

        self._async(lambda: self.probe(command, timeout=20), loaded)

    def _recovery_page(self):
        page, col = self._page("Fix and recover", "Check the computer, repair what is broken, or go back to a restore point.")
        top, self.snapshot_backend_label = self._line_row("Restore points", "Checking configuration…", *(
            [] if self.live else [self._button("Check again", self.refresh_recovery, "refresh_recovery")]))
        self.snapshot_backend_label.setObjectName("snapshot_backend")
        note, self.recovery_disclaimer = self._line_row(
            "Not a backup", "Restore points are not backups. They may not include your home files; keep a separate backup of important data.")
        self.recovery_disclaimer.setObjectName("recovery_disclaimer")
        col.addWidget(self._panel([top, note]))

        have = self.actions
        if self.live:
            col.addWidget(label("Live USB session", "section"))
            col.addWidget(label("Use Rescue to find and repair the Sunshine system on your disk. The health check here examines the live USB session itself.", "muted"))
            rows = [self._row(have[i], t) for i, t in (("rescue.installed", "Find and repair an installed system"), ("doctor.check", "Check this live session")) if i in have]
            if rows:
                col.addWidget(self._panel(rows))
        else:
            for title, ids in (("Health", ("doctor.check", "doctor.fix")),
                               ("Restore points", ("snapshot.create", "snapshot.status", "snapshot.list", "snapshot.changes", "snapshot.browse"))):
                rows = [self._row(have[i], primary=i == "doctor.fix") for i in ids if i in have]
                if rows:
                    col.addWidget(label(title, "section"))
                    col.addWidget(self._panel(rows))
        skip = {"doctor.check", "doctor.fix", "rescue.installed"} | ({"boot.repair"} if self.live else set())
        self._sections(col, [a for a in self._of("repair") if a.id not in skip and (a.live or not self.live)])
        col.addStretch(1)
        return self._scroll(page)

    def refresh_recovery(self):
        if self.live:
            self.snapshot_backend_label.setText("Restore point status is available from the installed Sunshine system.")
            return

        def loaded(result):
            if isinstance(result, Exception):
                text = snapshot_backend_summary(127, "")
            else:
                text = result
            self.snapshot_backend_label.setText(text)

        self._async(self.snapshot_backend_status, loaded)

    def snapshot_backend_status(self):
        return snapshot_backend_summary(*self.probe(["sunshine-snapshot", "backend"], timeout=20))

    def home_snapshot_status(self):
        if self.live:
            return "The live session cannot check restore points on the installed system. Open Recover and choose Rescue."
        return self.snapshot_backend_status()

    def _scroll(self, inner):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(inner)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return area

    def _async(self, fn, then):
        """Status probes can take long (checkupdates): daemon threads, so closing the window never waits for them or crashes."""
        bridge = self.bridge

        def work():
            try:
                result = fn()
            except Exception as e:  # shown instead of crashing the window
                result = e
            try:
                bridge.done.emit(then, result)
            except RuntimeError:
                pass  # the window is already gone
        thread = threading.Thread(target=work, daemon=True)
        self.workers.append(thread)
        thread.start()

    # ------------------------------------------------------------ pages
    def _home_page(self):
        page, col = self._page("Sunshine Toolbox", "Add tools to the queue, check the order, then run them. Nothing changes before you run it.")
        self.status_labels = {}
        probes = [("updates", "Updates", self._count_updates, None),
                  ("orphans", "Unused packages", self._count_orphans, self._button("Review", lambda: self.show_page("update"), "review_orphans")),
                  ("snapshots", "Restore points", self.home_snapshot_status, self._button("Recover", lambda: self.show_page("recovery"), "open_recovery")),
                  ("failed", "Failed services", self._failed, self._button("Services", lambda: self.show_page("services"))),
                  ("disk", "Free space", lambda: f"{shutil.disk_usage('/').free / 1e9:.1f} GB of {shutil.disk_usage('/').total / 1e9:.0f} GB", None),
                  ("kernel", "Kernel", lambda: output(["uname", "-r"])[1], None)]
        self.home_probe_list = [(key, fn) for key, _title, fn, _button in probes]
        rows = []
        for key, title, _fn, button in probes:
            if button is None:
                button = QWidget()
                button.setFixedWidth(140)
            row, self.status_labels[key] = self._line_row(title, "checking…", button)
            rows.append(row)
        col.addWidget(label("This computer", "section"))
        col.addWidget(self._panel(rows))
        if self.home_probes:
            self.refresh_home()

        safe = self._button("Queue safe update", self.queue_safe_update, "primary")
        safe.setProperty("action-id", "safe-update")
        safe.setEnabled(all(self._usable(i) for i in ("update.preflight", "update.system")) and not self.live)
        rows = [self._line_row("Safe update", "Checks that updating is safe, updates with restore points, then checks health. A blocker stops the rest.", safe)[0],
                self._line_row("Free up space", "See unused packages and old downloads before anything is removed.",
                               self._button("Review", lambda: self.show_page("update"), "home_clean"))[0]]
        if "diag.send-logs" in self.actions:
            rows.append(self._row(self.actions["diag.send-logs"], "Report a problem", "home_report"))
        col.addWidget(label("Keep it healthy", "section"))
        col.addWidget(self._panel(rows))

        rows = []
        if "gaming.setup" in self.actions:
            rows.append(self._row(self.actions["gaming.setup"], "Set up games", "start_games"))
        rows.append(self._line_row("Applications", "Install or remove apps from the Sunshine list.",
                                   self._button("Find apps", lambda: self.show_page("apps"), "start_apps"))[0])
        rows.append(self._line_row("Network", "Check the connection and choose a DNS server.",
                                   self._button("Open", lambda: self.show_page("network"), "start_network"))[0])
        visuals = self._button("Choose", lambda: QProcess.startDetached(VISUALS_COMMAND[0], VISUALS_COMMAND[1:]), "start_visuals")
        visuals.setEnabled(shutil.which(VISUALS_COMMAND[0]) is not None)
        if not visuals.isEnabled():
            visuals.setText("Not installed")
        rows.append(self._line_row("Sun visuals", "Pick the look of the Sunshine animations.", visuals)[0])
        rows.append(self._line_row("Something is wrong", "Health checks, repairs and restore points.",
                                   self._button("Open", lambda: self.show_page("recovery"), "start_recovery"))[0])
        col.addWidget(label("Set up and find things", "section"))
        col.addWidget(self._panel(rows))
        col.addStretch(1)
        return self._scroll(page)

    def refresh_home(self):
        for key, fn in self.home_probe_list:
            def show(result, v=self.status_labels[key]):
                v.setText("could not check" if isinstance(result, Exception) else str(result))
            self._async(fn, show)

    def _settings_page(self):
        page, col = self._page("Settings", "How this window looks, and which background features are on.")
        self.theme_box = QComboBox(objectName="theme_box")
        self.theme_box.setMinimumWidth(220)
        for key, entry in self.themes.items():
            self.theme_box.addItem(str(entry.get("label", key)), key)
        self.theme_box.setCurrentIndex(max(self.theme_box.findData(self.look["theme"]), 0))
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal, objectName="opacity_slider")
        self.opacity_slider.setRange(theme.LOWEST_OPACITY, 100)
        self.opacity_slider.setValue(self.look["opacity"])
        self.opacity_slider.setFixedWidth(180)
        self.opacity_value = label(f"{self.look['opacity']}%", "muted", wrap=False)
        self.opacity_value.setMinimumWidth(40)
        self.theme_box.currentIndexChanged.connect(self.change_look)
        self.opacity_slider.valueChanged.connect(self.change_look)
        source = "The themes of Sunshine Store." if len(self.themes) > 1 else "Install Sunshine Store to get more themes."
        col.addWidget(label("Appearance", "section"))
        col.addWidget(self._panel([
            self._line_row("Theme", source, self.theme_box)[0],
            self._line_row("Opacity", "How solid the window background is. Text always stays solid.", self.opacity_slider, self.opacity_value)[0]]))
        self._sections(col, self._of("settings"))
        col.addStretch(1)
        return self._scroll(page)

    def current_theme(self):
        return self.themes.get(self.look["theme"], theme.DEFAULT)

    def change_look(self, *_):
        self.look = {"theme": self.theme_box.currentData(), "opacity": self.opacity_slider.value()}
        self.opacity_value.setText(f"{self.look['opacity']}%")
        theme.save(self.look)
        self.apply_look()

    def apply_look(self):
        app = QApplication.instance()
        app.setStyleSheet(theme.stylesheet(self.current_theme(), self.look["opacity"]))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(event.rect(), QColor(*theme.window_colour(self.current_theme(), self.look["opacity"])))

    def _update_page(self):
        page, col = self._page("Update and clean", "Keep the system current and free the space you no longer need.")
        col.addWidget(self._panel([self._line_row("Usual maintenance", "Check, keys, mirrors, update, cache clean-up and health check.",
                                                  self._button("Queue all", self.queue_usual, "queue_usual"))[0]]))
        if "clean.orphans" in self.actions:
            self.orphan_button = QPushButton("Remove unused")
            self.orphan_button.setProperty("action-id", "clean.orphans")
            self.orphan_button.setMinimumWidth(140)
            self.orphan_button.setEnabled(False)
            self.orphan_button.clicked.connect(lambda _=False: self.enqueue("clean.orphans"))
            row, self.orphan_label = self._line_row("To remove", "Not checked yet.",
                                                    self._button("Check again", self.load_orphans, width=110), self.orphan_button)
            self.orphan_label.setObjectName("orphan_list")
            col.addWidget(label("Unused packages", "section"))
            col.addWidget(label("Installed only because something else needed them, and nothing needs them now.", "lead"))
            col.addWidget(self._panel([row]))
        self._sections(col, [a for a in self._of("maintenance") if a.id != "clean.orphans" and not a.id.startswith("snapshot.")])
        col.addStretch(1)
        return self._scroll(page)

    def load_orphans(self):
        if "clean.orphans" not in self.actions:
            return

        def loaded(result):
            rc, text = (127, "") if isinstance(result, Exception) else result
            self.orphans = text.split() if rc == 0 else []
            if self.orphans:
                self.orphan_label.setText(f"{len(self.orphans)} to remove: " + ", ".join(self.orphans))
            elif rc in (0, 1):
                self.orphan_label.setText("None. There is nothing to remove.")
            else:
                self.orphan_label.setText("Could not read the package list.")
            self.orphan_button.setEnabled(bool(self.orphans) and self._usable("clean.orphans"))

        self._async(lambda: self.probe(["pacman", "-Qtdq"], timeout=60), loaded)

    def _count_orphans(self):
        rc, out = output(["pacman", "-Qtdq"])
        return "none" if rc == 1 or (rc == 0 and not out) else (str(len(out.split())) if rc == 0 else "could not check")

    def _kernels_page(self):
        page, col = self._page("Kernels and boot", "Choose kernels and drivers, and how the boot menu behaves.")
        self._sections(col, self._of("kernels") + self._of("bootopts"))
        col.addStretch(1)
        return self._scroll(page)

    def queue_usual(self):
        for aid in USUAL:
            a = self.actions.get(aid)
            if a and not a.missing() and (a.live or not self.live) and not any(q["id"] == aid for q in self.queue):
                self.enqueue(aid)

    def _count_updates(self):
        if not shutil.which("checkupdates"):
            return "unknown"
        rc, out = output(["checkupdates", "--nocolor"], timeout=90)
        return f"{len(out.splitlines())} available" if rc == 0 else ("up to date" if rc == 2 else "could not check")

    def _failed(self):
        rc, out = output(["systemctl", "--failed", "--no-legend", "--plain"])
        names = [line.split()[0] for line in out.splitlines() if line.split()]
        return "none" if not names else ", ".join(names[:4])

    # services
    def _services_page(self):
        page, col = self._page("Services", "Select one or more services, then choose what to do with them.")
        self.service_filter = QLineEdit(placeholderText="Filter by name")
        self.service_filter.textChanged.connect(self._filter_services)
        col.addWidget(self.service_filter)
        self.service_table = QTableWidget(0, 3)
        self.service_table.setHorizontalHeaderLabels(["Service", "Now", "At boot"])
        self.service_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.service_table.verticalHeader().setVisible(False)
        self.service_table.setShowGrid(False)
        self.service_table.setAlternatingRowColors(True)
        self.service_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.service_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        col.addWidget(self.service_table, 1)
        buttons = QHBoxLayout()
        for verb, text in (("start", "Start"), ("stop", "Stop"), ("restart", "Restart"), ("enable", "Start at boot"), ("disable", "Not at boot")):
            buttons.addWidget(self._button(text, lambda v=verb: self.queue_services(v), width=0))
        buttons.addStretch(1)
        buttons.addWidget(self._button("Reload list", self.load_services, width=0))
        col.addLayout(buttons)
        return page

    def load_services(self):
        def read():
            files = output(["systemctl", "list-unit-files", "--type=service", "--no-legend", "--plain"])[1]
            active = output(["systemctl", "list-units", "--type=service", "--all", "--no-legend", "--plain"])[1]
            state = {p[0]: p[2] for p in (line.split() for line in active.splitlines()) if len(p) > 2}
            return [(p[0], state.get(p[0], "inactive"), p[1]) for p in (line.split() for line in files.splitlines()) if len(p) > 1 and "@." not in p[0]]
        def show(rows):
            rows = rows if isinstance(rows, list) else []
            self.service_table.setRowCount(len(rows))
            for r, values in enumerate(rows):
                for c, v in enumerate(values):
                    self.service_table.setItem(r, c, QTableWidgetItem(v))
            self._filter_services(self.service_filter.text())
        self._async(read, show)

    def _filter_services(self, text):
        for r in range(self.service_table.rowCount()):
            self.service_table.setRowHidden(r, text.lower() not in self.service_table.item(r, 0).text().lower())

    def queue_services(self, verb):
        for index in self.service_table.selectionModel().selectedRows():
            self.enqueue(f"service.{verb}", params={"unit": self.service_table.item(index.row(), 0).text()})

    # apps
    def _apps_page(self):
        page, col = self._page("Apps", "Tick apps, then queue them. The list is the one the installer and the store use.")
        self.app_filter = QLineEdit(placeholderText="Filter apps")
        self.app_filter.textChanged.connect(self._filter_apps)
        col.addWidget(self.app_filter)
        self.app_tree = QTreeWidget()
        self.app_tree.setHeaderLabels(["App", "State", "Description"])
        self.app_tree.setAlternatingRowColors(True)
        self.app_tree.setColumnWidth(0, 250)
        self.app_tree.setColumnWidth(1, 90)
        col.addWidget(self.app_tree, 1)
        row = QHBoxLayout()
        row.addWidget(self._button("Queue install", lambda: self.queue_apps("package.install")))
        row.addWidget(self._button("Queue removal", lambda: self.queue_apps("package.remove")))
        row.addStretch(1)
        col.addLayout(row)
        return page

    def _filter_apps(self, text):
        for g in range(self.app_tree.topLevelItemCount()):
            group = self.app_tree.topLevelItem(g)
            shown = 0
            for i in range(group.childCount()):
                item = group.child(i)
                hide = text.lower() not in f"{item.text(0)} {item.text(2)}".lower()
                item.setHidden(hide)
                shown += not hide
            group.setHidden(bool(group.childCount()) and not shown)

    def load_apps(self):
        path = next((p for p in APP_CATALOGUES if p and os.path.exists(p)), None)
        if not path:
            QTreeWidgetItem(self.app_tree, ["The app catalogue is not installed", "", ""])
            return
        with open(path, "rb") as f:
            apps = tomllib.load(f).get("app", [])
        have = set(output(["pacman", "-Qq"], timeout=60)[1].split())
        groups = {}
        for app in apps:
            pk = app.get("pacman", [])
            if not pk:
                continue
            g = app.get("group", "Other")
            if g not in groups:
                groups[g] = QTreeWidgetItem(self.app_tree, [g, "", ""])
                groups[g].setExpanded(True)
            item = QTreeWidgetItem(groups[g], [app.get("name", app["id"]), "installed" if set(pk) <= have else "", app.get("desc", "")])
            item.setCheckState(0, Qt.CheckState.Unchecked)
            item.setData(0, Qt.ItemDataRole.UserRole, pk)

    def queue_apps(self, action_id):
        packages = []
        for g in range(self.app_tree.topLevelItemCount()):
            group = self.app_tree.topLevelItem(g)
            for i in range(group.childCount()):
                item = group.child(i)
                if item.checkState(0) == Qt.CheckState.Checked:
                    installed = item.text(1) == "installed"
                    if (action_id == "package.install") != installed:
                        packages += item.data(0, Qt.ItemDataRole.UserRole)
                    item.setCheckState(0, Qt.CheckState.Unchecked)
        if packages:
            self.enqueue(action_id, params={"packages": sorted(set(packages))})

    # history
    def _history_page(self):
        page, col = self._page("History", "What was run, newest first.")
        self.history_view = QPlainTextEdit(readOnly=True)
        col.addWidget(self.history_view, 1)
        return page

    def load_history(self):
        try:
            entries = json.loads(HISTORY.read_text())
        except (OSError, ValueError):
            entries = []
        lines = []
        for e in reversed(entries):
            lines.append(e["time"])
            for r in e["results"]:
                action = self.actions.get(r["id"])
                reason = f" ({r['reason']})" if r.get("reason") else ""
                lines.append(f"   {self._mark(r['rc'])}  {action.title if action else r['id']}{reason}")
            lines.append("")
        self.history_view.setPlainText("\n".join(lines) or "Nothing has been run yet.")

    @staticmethod
    def _mark(rc):
        return "✓" if rc == 0 else ("–" if rc is None else "✗")

    # ------------------------------------------------------------ queue
    def _queue_panel(self):
        side = QFrame(objectName="side")
        side.setFixedWidth(280)
        col = QVBoxLayout(side)
        col.setContentsMargins(12, 16, 12, 12)
        self.queue_title = label("Queue", "section")
        col.addWidget(self.queue_title)
        self.queue_list = QListWidget()
        self.queue_list.setWordWrap(True)
        self.queue_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.queue_list.model().rowsMoved.connect(self._reordered)
        col.addWidget(self.queue_list, 1)
        row = QHBoxLayout()
        for text, fn in (("▲", lambda: self.move(-1)), ("▼", lambda: self.move(1)), ("Remove", self.remove_selected), ("Clear", self.clear_queue)):
            b = QPushButton(text)
            b.setStyleSheet("padding: 5px 8px;")
            b.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b)
        col.addLayout(row)
        self.keep_going = QCheckBox("Continue on failure")
        col.addWidget(self.keep_going)
        self.run_button = QPushButton("Run queue", objectName="primary")
        self.run_button.clicked.connect(lambda: self.start_queue())
        col.addWidget(self.run_button)
        return side

    def ask_params(self, action):
        values = {}
        for name in sorted(action.placeholders()):
            default = getpass.getuser() if name == "username" else ""
            text, ok = QInputDialog.getText(self, action.title, f"{name}:", text=default)
            if not ok:
                return None
            values[name] = text.split() if name == "packages" else text.strip()
        return values

    def enqueue(self, action_id, off=False, params=None):
        if self.running is not None:
            return False
        action = self.actions[action_id]
        if params is None:
            params = self.ask_params(action)
            if params is None:
                return False
        try:
            catalogue.build(action, params, off)
        except catalogue.CatalogueError as e:
            QMessageBox.warning(self, "Not added", str(e))
            return False
        item = {"id": action_id, "params": params, "off": off}
        if item not in self.queue:
            self.queue.append(item)
        self.refresh_queue()
        return True

    def describe(self, item):
        a = self.actions[item["id"]]
        extra = " ".join(" ".join(v) if isinstance(v, list) else v for v in item["params"].values())
        prefix = ("Switch off: " if item.get("off") else "Switch on: ") if a.kind == "toggle" else ""
        flags = " (terminal)" if a.terminal else (" (password)" if a.root else "")
        return f"{prefix}{a.title}{': ' + extra if extra else ''}{flags}"

    def refresh_queue(self, select=None):
        self.queue_list.clear()
        for n, item in enumerate(self.queue, 1):
            li = QListWidgetItem(f"{n}. {self.describe(item)}")
            li.setData(Qt.ItemDataRole.UserRole, item)
            self.queue_list.addItem(li)
        if select is not None:
            self.queue_list.setCurrentRow(select)
        self.queue_title.setText(f"Queue ({len(self.queue)})")
        self.run_button.setEnabled(bool(self.queue) and self.running is None)
        self.run_button.setText(f"Run queue ({len(self.queue)})" if self.queue else "Run queue")
        if hasattr(self, "side"):
            self.side.setVisible(bool(self.queue) or self.running is not None)
        for button in self.queue_buttons:
            self._mark_queued(button)

    def _reordered(self, *_):
        self.queue = [self.queue_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.queue_list.count())]
        self.refresh_queue()

    def move(self, delta):
        i = self.queue_list.currentRow()
        j = i + delta
        if self.running is None and 0 <= i < len(self.queue) and 0 <= j < len(self.queue):
            self.queue[i], self.queue[j] = self.queue[j], self.queue[i]
            self.refresh_queue(select=j)

    def remove_selected(self):
        i = self.queue_list.currentRow()
        if self.running is None and 0 <= i < len(self.queue):
            del self.queue[i]
            self.refresh_queue()

    def clear_queue(self):
        if self.running is None:
            self.queue.clear()
            self.refresh_queue()

    # ------------------------------------------------------------ running
    def _run_view(self):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(20, 16, 20, 12)
        self.run_title = label("Running", "h1")
        col.addWidget(self.run_title)
        self.progress = QProgressBar()
        col.addWidget(self.progress)
        self.step_list = QListWidget()
        self.step_list.setMaximumHeight(190)
        col.addWidget(self.step_list)
        self.log = QPlainTextEdit(readOnly=True)
        self.log.setMaximumBlockCount(5000)
        self.log.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        col.addWidget(self.log, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.close_run = QPushButton("Back")
        self.close_run.clicked.connect(lambda: self.middle.setCurrentIndex(0))
        row.addWidget(self.close_run)
        col.addLayout(row)
        return page

    def confirm_queue(self):
        lines = [f"{n}. {self.describe(q)}" for n, q in enumerate(self.queue, 1)]
        warnings = [f"• {self.actions[q['id']].confirm}" for q in self.queue if self.actions[q["id"]].confirm]
        if self.orphans and any(q["id"] == "clean.orphans" for q in self.queue):
            warnings.append("• Unused packages to be removed: " + ", ".join(self.orphans))
        box = QMessageBox(self)
        box.setWindowTitle("Run the queue?")
        box.setText("These steps run one after another:\n\n" + "\n".join(lines) + ("\n\nPlease note:\n" + "\n".join(warnings) if warnings else ""))
        box.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
        return box.exec() == QMessageBox.StandardButton.Ok

    def start_queue(self, confirmed=False):
        if not self.queue or self.running is not None:
            return
        try:
            runner.plan(self.queue, self.actions)
        except catalogue.CatalogueError as e:
            QMessageBox.warning(self, "The queue was refused", str(e))
            return
        if not confirmed and not self.confirm_queue():
            return
        self.running = {"queue": list(self.queue), "segments": cli.segments(self.queue, self.actions), "results": [None] * len(self.queue),
                        "done_before": 0, "keep": self.keep_going.isChecked(), "failed": False}
        self.log.clear()
        self.step_list.clear()
        for n, q in enumerate(self.queue, 1):
            self.step_list.addItem(f"…  {n}. {self.describe(q)}")
        self.progress.setMaximum(len(self.queue))
        self.progress.setValue(0)
        self.run_title.setText("Running the queue")
        self.close_run.setEnabled(False)
        self.run_button.setEnabled(False)
        self.middle.setCurrentIndex(1)
        self._next_segment()

    def _next_segment(self):
        state = self.running
        if not state["segments"] or (state["failed"] and not state["keep"]):
            return self._finish()
        kind, items = state["segments"].pop(0)
        state["segment"] = {"kind": kind, "items": items, "ended": 0, "buffer": ""}
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(lambda: self._read(proc))
        proc.finished.connect(lambda code, _status: self._segment_done(proc, code))
        proc.errorOccurred.connect(lambda err: self._segment_error(proc, err))
        state["process"] = proc
        if kind == "root":
            cmd = cli.helper_command()
            proc.start(cmd[0], cmd[1:])
            proc.write(json.dumps({"queue": items, "keep_going": state["keep"]}).encode())
            proc.closeWriteChannel()
        elif kind == "user":
            env = QProcessEnvironment.systemEnvironment()
            proc.setProcessEnvironment(env)
            args = ["--run", "--yes"] + (["--keep-going"] if state["keep"] else [])
            for q in items:
                args += ["--off", q["id"]] if q.get("off") else [q["id"]]
                args += [f"{k}={','.join(v) if isinstance(v, list) else v}" for k, v in q["params"].items()]
            proc.start(shutil.which("sunshine-toolbox") or str(Path(__file__).resolve().parent.parent / "bin/sunshine-toolbox"), args)
        else:
            self._start_terminal(proc, items[0])

    def _start_terminal(self, proc, item):
        action = self.actions[item["id"]]
        commands = catalogue.build(action, item["params"], item.get("off", False))
        fd, status = tempfile.mkstemp(prefix="sunshine-toolbox-")
        os.close(fd)
        self.running["segment"]["status_file"] = status
        self.log.appendPlainText(f"Opened a terminal for: {action.title}. This step ends when you close it.")
        self.step_list.item(self.running["done_before"]).setText(f"▶  {self.running['done_before'] + 1}. {self.describe(item)}")
        # arguments are passed as positional parameters; nothing from the queue is ever part of the script text
        script = 'status=$1; shift; "$@"; echo $? > "$status"; echo; read -rp "Press Enter to close this window." _'
        argv = [x for c in commands[:1] for x in c]
        terminal = shutil.which("konsole")
        if terminal:
            proc.start(terminal, ["--nofork", "--hide-menubar", "-p", f"tabtitle={action.title}", "-e", "bash", "-c", script, "toolbox", status, *argv])
        else:
            proc.start(shutil.which("foot") or "xterm", ["-e", "bash", "-c", script, "toolbox", status, *argv])

    def _read(self, proc):
        seg = self.running and self.running.get("segment")
        if not seg:
            return
        seg["buffer"] += bytes(proc.readAllStandardOutput()).decode(errors="replace")
        while "\n" in seg["buffer"]:
            line, seg["buffer"] = seg["buffer"].split("\n", 1)
            self._line(line)

    def _line(self, line):
        if not line.startswith(runner.MARK):
            self.log.appendPlainText(_strip_ansi(line))
            self.log.moveCursor(QTextCursor.MoveOperation.End)
            return
        try:
            data = json.loads(line[len(runner.MARK):])
        except ValueError:
            return
        state = self.running
        seg = state["segment"]
        n = state["done_before"] + seg["ended"]
        if data["event"] == "start" and n < len(state["queue"]):
            self.step_list.item(n).setText(f"▶  {n + 1}. {self.describe(state['queue'][n])}")
            self.log.appendPlainText(f"\n── {data['title']} ──")
        elif data["event"] == "end" and n < len(state["queue"]):
            self._step_result(n, data["rc"], data.get("reason", ""), data.get("seconds", 0))
            seg["ended"] += 1

    def _step_result(self, n, rc, reason, seconds=0):
        state = self.running
        state["results"][n] = {"id": state["queue"][n]["id"], "rc": rc, "reason": reason, "seconds": seconds}
        note = f"  ({seconds:.0f} s{', ' + reason if reason else ''})" if rc == 0 else (f"  — {reason or f'failed with code {rc}'}" if rc is not None else f"  — {reason}")
        self.step_list.item(n).setText(f"{self._mark(rc)}  {n + 1}. {self.describe(state['queue'][n])}{note}")
        if rc not in (0, None):
            state["failed"] = True
        self.progress.setValue(sum(r is not None for r in state["results"]))

    def _segment_error(self, proc, err):
        if err == QProcess.ProcessError.FailedToStart and self.running:
            self.log.appendPlainText(f"could not start {proc.program()}")
            self._segment_done(proc, 127)

    def _segment_done(self, proc, code):
        state = self.running
        if not state or state.get("process") is not proc:
            return
        state["process"] = None
        self._read(proc)
        seg = state["segment"]
        if seg["kind"] == "terminal":
            try:
                with open(seg["status_file"]) as f:
                    text = f.read().strip()
                os.remove(seg["status_file"])
            except OSError:
                text = ""
            rc = int(text) if text.isdigit() else 130
            self._step_result(state["done_before"], rc, "" if text else "the terminal was closed before the task finished")
        else:
            # steps the process never reported (refused queue, cancelled password, crash) are failures, not silence
            if seg["ended"] < len(seg["items"]) and code != 0:
                reason = {126: "the password dialog was cancelled", 127: "not authorised or helper missing", 2: "refused by the helper", 4: "another queue is running"}.get(code, f"exit code {code}")
                first = state["done_before"] + seg["ended"]
                if not state["failed"]:
                    self._step_result(first, code, reason)
        for n in range(state["done_before"], state["done_before"] + len(seg["items"])):
            if state["results"][n] is None:
                self._step_result(n, None, "not run")
        state["done_before"] += len(seg["items"])
        self._next_segment()

    def _finish(self):
        state = self.running
        for n, r in enumerate(state["results"]):
            if r is None:
                self._step_result(n, None, "not run: an earlier step failed")
        failed = [r for r in state["results"] if r["rc"] != 0]
        self.run_title.setText("All steps finished" if not failed else f"Finished: {len(failed)} step(s) did not succeed")
        self._save_history(state["results"])
        self.queue = [] if not failed else [q for q, r in zip(state["queue"], state["results"]) if r["rc"] != 0]
        self.running = None
        self.close_run.setEnabled(True)
        self.refresh_queue()
        if self.home_probes:
            self.refresh_home()
        if self.page_keys[self.nav.currentRow()] == "update":
            self.load_orphans()

    def _save_history(self, results):
        try:
            HISTORY.parent.mkdir(parents=True, exist_ok=True)
            try:
                entries = json.loads(HISTORY.read_text())
            except (OSError, ValueError):
                entries = []
            entries.append({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "results": results})
            HISTORY.write_text(json.dumps(entries[-100:], indent=1))
        except OSError:
            pass

    def closeEvent(self, event):
        if self.running is not None:
            QMessageBox.information(self, "Still working", "A task is running. Closing now could leave the system half way; wait for it to finish.")
            event.ignore()
        else:
            event.accept()


def _strip_ansi(text):
    import re
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\r", "", text)


def run_gui(categories, actions, page=None):
    app = QApplication.instance() or QApplication(["sunshine-toolbox"])
    app.setApplicationName("Sunshine Toolbox")
    app.setDesktopFileName("sunshine-toolbox")
    app.setStyle("Fusion")        # the toolbox paints itself, so it looks the same under every desktop style
    window = Toolbox(categories, actions)
    window.apply_look()
    window.setWindowIcon(QIcon.fromTheme("applications-system"))
    if page:
        window.show_page(page)
    window.show()
    return app.exec()
