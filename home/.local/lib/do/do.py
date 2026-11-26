#!/usr/bin/env python3
"""Do - a tiny task-capture popup for Omarchy / Hyprland.

Runs as one resident process. The popup is a wlr-layer-shell surface, so the
compositor keeps it above normal windows without any tiling or workspace
involvement. Toggling is a D-Bus action call, which is why it feels instant.
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback
import uuid
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple


# GTK's GPU renderers drop the top scanline of every glyph at this card's text
# sizes, beheading capitals. Which monitor scale is in use decides whether it
# lands: 1.2 rasterises clear of it, 1 does not. Cairo gets the same glyphs
# right, and a card this small has no use for the GPU path anyway.
os.environ.setdefault("GSK_RENDERER", "cairo")


def _ensure_layer_shell_preload() -> None:
    """gtk4-layer-shell must be loaded before libwayland-client.

    Python imports them the other way round, so re-exec ourselves once with the
    library preloaded. Without this the popup falls back to a normal window.
    """
    if os.environ.get("DO_PRELOADED") == "1":
        return
    import ctypes.util

    lib = ctypes.util.find_library("gtk4-layer-shell")
    env = dict(os.environ, DO_PRELOADED="1")
    if lib:
        env["LD_PRELOAD"] = ":".join(filter(None, [lib, os.environ.get("LD_PRELOAD", "")]))
    try:
        os.execve(sys.executable, [sys.executable, os.path.abspath(__file__), *sys.argv[1:]], env)
    except OSError as exc:  # keep running unstyled rather than not at all
        print(f"do: could not re-exec with layer-shell preloaded: {exc}", file=sys.stderr)


_ensure_layer_shell_preload()

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")

from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402
from gi.repository import Gtk4LayerShell as LayerShell  # noqa: E402

APP_ID = "org.omarchy.Do"
NAMESPACE = "do"
DATA_DIR = Path(GLib.get_user_data_dir()) / "do"
TASKS_FILE = DATA_DIR / "tasks.json"
STYLE_FILE = Path(__file__).resolve().parent / "style.css"

CARD_WIDTH = 450
SHADOW_MARGIN = 18  # transparent gutter the card's drop shadow is drawn into
LIST_MAX_HEIGHT = 344  # keeps the whole popup within ~400-500px tall
# The bar's own side margin, so the card's left edge lines up with the bar's
# (and so with the checkmark button, which sits in its left section).
BAR_EDGE_GAP = 8
# Drag reorder: how far a press has to travel before it counts as a drag
# rather than a click, then the pointer distance from the scroller edge that
# triggers autoscroll and how fast it scrolls once triggered.
DRAG_THRESHOLD = 6
AUTOSCROLL_ZONE = 34
AUTOSCROLL_STEP = 9
AUTOSCROLL_INTERVAL_MS = 25

DEBUG = os.environ.get("DO_DEBUG") == "1"


def log(*args: object) -> None:
    if DEBUG:
        print("do:", *args, file=sys.stderr, flush=True)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class Store:
    """The task list, persisted as JSON and written atomically."""

    def __init__(self, path: Path = TASKS_FILE) -> None:
        self.path = path
        self.tasks: list[dict] = []
        self.load()

    # -- reading -----------------------------------------------------------

    def load(self) -> None:
        try:
            raw = json.loads(self.path.read_text("utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError) as exc:
            # Never silently overwrite something we failed to parse.
            print(f"do: unreadable {self.path}: {exc}", file=sys.stderr)
            self._quarantine()
            return

        tasks = raw.get("tasks") if isinstance(raw, dict) else raw
        if not isinstance(tasks, list):
            return

        for item in tasks:
            if not isinstance(item, dict) or not isinstance(item.get("title"), str):
                continue
            # Unknown keys are kept as-is so future fields survive this version.
            item.setdefault("id", uuid.uuid4().hex)
            item.setdefault("done", False)
            item.setdefault("created_at", utcnow())
            item.setdefault("completed_at", None)
            item["done"] = bool(item["done"])
            self.tasks.append(item)

    def _quarantine(self) -> None:
        try:
            self.path.rename(self.path.with_name(f"{self.path.name}.corrupt.{int(time.time())}"))
        except OSError:
            pass

    # -- writing -----------------------------------------------------------

    def save(self) -> None:
        """Write via temp file + fsync + rename, so a crash can't truncate data."""
        payload = json.dumps({"version": 1, "tasks": self.tasks}, indent=2, ensure_ascii=False)
        tmp = self.path.with_name(f".{self.path.name}.tmp.{os.getpid()}")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload + "\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
            dir_fd = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError as exc:
            print(f"do: save failed: {exc}", file=sys.stderr)
            try:
                tmp.unlink()
            except OSError:
                pass

    # -- mutations ---------------------------------------------------------

    def add(self, title: str) -> dict | None:
        title = title.strip()
        if not title:
            return None
        task = {
            "id": uuid.uuid4().hex,
            "title": title,
            "done": False,
            "created_at": utcnow(),
            "completed_at": None,
        }
        self.tasks.append(task)
        self.save()
        return task

    def get(self, task_id: str) -> dict | None:
        return next((t for t in self.tasks if t["id"] == task_id), None)

    def set_done(self, task_id: str, done: bool) -> None:
        task = self.get(task_id)
        if task is None or task["done"] == done:
            return
        task["done"] = done
        task["completed_at"] = utcnow() if done else None
        self.save()

    def rename(self, task_id: str, title: str) -> None:
        task = self.get(task_id)
        if task is None or task["title"] == title:
            return
        task["title"] = title
        self.save()

    def remove(self, task_id: str) -> None:
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if t["id"] != task_id]
        if len(self.tasks) != before:
            self.save()

    # -- ordering ----------------------------------------------------------

    def reorder(self, task_id: str, index: int) -> bool:
        """Move an unfinished task to `index` within the active ordering.

        Completed tasks keep their slots; only the relative order of the
        unfinished ones changes. Returns False (and writes nothing) when the
        move is impossible or a no-op.
        """
        task = self.get(task_id)
        if task is None or task["done"]:
            return False
        active = [t for t in self.tasks if not t["done"]]
        old = next((i for i, t in enumerate(active) if t["id"] == task_id), -1)
        if old < 0:
            return False
        index = max(0, min(index, len(active) - 1))
        if index == old:
            return False
        active.insert(index, active.pop(old))
        pending = iter(active)
        rebuilt = []
        for item in self.tasks:
            rebuilt.append(item if item["done"] else next(pending))
        self.tasks = rebuilt
        self.save()
        return True

    def active(self) -> list[dict]:
        """In manual order (drag or Alt + Up/Down); new tasks land at the bottom."""
        return [t for t in self.tasks if not t["done"]]

    def completed(self) -> list[dict]:
        """Most recently finished first."""
        return sorted(
            (t for t in self.tasks if t["done"]),
            key=lambda t: t.get("completed_at") or "",
            reverse=True,
        )


class TaskRow(Gtk.Box):
    """One task: a round checkbox, an inline-editable title, a quiet delete.

    A row draws itself and edits itself; it does not handle the pointer. The
    list owns that (see Popup._init_pointer), because a drag has to outlive the
    row leaving the flow. Alt + Up/Down is the keyboard path to a reorder.
    """

    def __init__(self, task: dict, popup: "Popup") -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.task = task
        self.popup = popup
        self.editing = False

        self.add_css_class("task-row")
        if task["done"]:
            self.add_css_class("done")
        self.set_focusable(True)

        self.check = Gtk.Button(focusable=False, valign=Gtk.Align.START)
        self.check.add_css_class("check")
        self.check.set_tooltip_text("Toggle complete")
        mark = Gtk.Image.new_from_icon_name("object-select-symbolic")
        mark.set_pixel_size(10)
        mark.add_css_class("check-mark")
        self.check.set_child(mark)
        self.check.connect("clicked", self._on_check_clicked)
        self.append(self.check)

        self.stack = Gtk.Stack(hexpand=True, hhomogeneous=False)
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)

        self.label = Gtk.Label(label=task["title"], xalign=0.0, valign=Gtk.Align.CENTER)
        self.label.add_css_class("task-title")
        self.label.set_wrap(True)
        self.label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)  # Pango's, not Gtk.WrapMode
        # Ask for one character, so a long title wraps into whatever width the
        # card gives it rather than stretching the popup.
        self.label.set_max_width_chars(1)
        self.stack.add_named(self.label, "view")

        self.entry = Gtk.Entry(text=task["title"], has_frame=False)
        self.entry.add_css_class("task-edit")
        # An entry sizes itself to its text; pin it so a long task can't widen the popup.
        self.entry.set_width_chars(1)
        self.entry.set_max_width_chars(1)
        self.entry.connect("activate", lambda *_: self.commit_edit())
        edit_keys = Gtk.EventControllerKey()
        edit_keys.connect("key-pressed", self._on_edit_key)
        self.entry.add_controller(edit_keys)
        focus = Gtk.EventControllerFocus()
        focus.connect("leave", lambda *_: self.commit_edit())
        self.entry.add_controller(focus)
        self.stack.add_named(self.entry, "edit")
        self.append(self.stack)

        if not task["done"]:
            self.grip = Gtk.Image.new_from_icon_name("list-drag-handle-symbolic")
            self.grip.set_pixel_size(11)
            self.grip.add_css_class("row-grip")
            self.grip.set_tooltip_text("Drag to reorder")
            self.append(self.grip)

        self.delete = Gtk.Button(focusable=False, valign=Gtk.Align.START)
        self.delete.add_css_class("row-delete")
        self.delete.set_child(Gtk.Image.new_from_icon_name("window-close-symbolic"))
        self.delete.set_tooltip_text("Delete task")
        self.delete.connect("clicked", lambda *_: self.popup.delete_task(self.task["id"]))
        self.append(self.delete)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_row_key)
        self.add_controller(keys)

    # -- editing -----------------------------------------------------------

    def start_edit(self) -> None:
        if self.editing:
            return
        self.editing = True
        self.entry.set_text(self.task["title"])
        self.stack.set_visible_child_name("edit")
        self.entry.grab_focus()
        self.entry.set_position(-1)

    def commit_edit(self) -> None:
        if not self.editing:
            return
        self.editing = False
        title = self.entry.get_text().strip()
        self.stack.set_visible_child_name("view")
        if not title:
            # Emptying the title is not a delete - only the x button removes a
            # task. Treat it as a no-op edit and keep what was there.
            self.entry.set_text(self.task["title"])
            self.grab_focus()
            return
        self.popup.store.rename(self.task["id"], title)
        self.task["title"] = title
        self.label.set_text(title)

    def cancel_edit(self) -> None:
        if not self.editing:
            return
        self.editing = False
        self.entry.set_text(self.task["title"])
        self.stack.set_visible_child_name("view")
        self.grab_focus()

    # -- events ------------------------------------------------------------

    def _on_check_clicked(self, _button: Gtk.Button) -> None:
        # Mouse path: hand focus back to the input so typing continues.
        self.popup.toggle_task(self.task["id"], refocus_input=True)

    def _on_edit_key(self, _c: Gtk.EventControllerKey, keyval: int, _kc: int, _st: Gdk.ModifierType) -> bool:
        if keyval == Gdk.KEY_Escape:
            self.cancel_edit()
            return True
        return False

    def _on_row_key(self, _c: Gtk.EventControllerKey, keyval: int, _kc: int, state: Gdk.ModifierType) -> bool:
        if self.editing:
            return False
        if self.popup.drag_row is not None:
            return True  # a row is being carried; don't mutate the list under it
        if keyval in (Gdk.KEY_space, Gdk.KEY_KP_Space):
            self.popup.toggle_task(self.task["id"], refocus_input=False)
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.start_edit()
            return True
        if keyval == Gdk.KEY_Delete:
            # Delete only - Backspace is too easy to hit while arrowing around,
            # and there is no undo.
            self.popup.delete_task(self.task["id"])
            return True
        if keyval in (Gdk.KEY_Up, Gdk.KEY_Down) and state & Gdk.ModifierType.ALT_MASK:
            self.popup.move_task_relative(self, -1 if keyval == Gdk.KEY_Up else 1)
            return True
        if keyval in (Gdk.KEY_Down, Gdk.KEY_Up):
            self.popup.move_focus(self, forward=keyval == Gdk.KEY_Down)
            return True
        return False


class Shield(Gtk.Window):
    """An invisible fullscreen surface that makes any click outside close the popup.

    Layer surfaces only receive pointer input inside their own bounds, so a
    click elsewhere just lands on whatever window is underneath and the popup
    never knows. The shield sits directly below the popup (TOP vs OVERLAY),
    catches those presses, and dismisses it - like any popover.
    """

    def __init__(self, on_press) -> None:
        super().__init__()
        self.on_press = on_press

        self.add_css_class("do-shield")
        LayerShell.init_for_window(self)
        LayerShell.set_namespace(self, NAMESPACE)
        LayerShell.set_layer(self, LayerShell.Layer.TOP)
        for edge in (
            LayerShell.Edge.TOP,
            LayerShell.Edge.BOTTOM,
            LayerShell.Edge.LEFT,
            LayerShell.Edge.RIGHT,
        ):
            LayerShell.set_anchor(self, edge, True)
        # -1: span the whole screen, ignoring the bar's reserved strip.
        LayerShell.set_exclusive_zone(self, -1)
        # Never touch keyboard input; the popup holds it exclusively.
        LayerShell.set_keyboard_mode(self, LayerShell.KeyboardMode.NONE)

        click = Gtk.GestureClick(button=0)
        click.connect("pressed", self._on_press)
        self.add_controller(click)
        self.connect("close-request", self._on_close_request)

    def _on_press(self, _gesture: Gtk.GestureClick, _n: int, _x: float, _y: float) -> None:
        self.on_press()

    def _on_close_request(self, _window: Gtk.Window) -> bool:
        self.on_press()
        return True


class DragGeometry(NamedTuple):
    """What a drag measures once, at the moment the row is picked up.

    Row heights and the top of the active section cannot change while a row is
    carried, so they are read once. Deriving the landing slot from these rather
    than from live allocations is what keeps it steady: the gap widget moving
    around can never feed back into the slot it is computed from.
    """

    slot: int  # the carried row's own index among the active rows
    above: tuple[float, ...]  # heights of the active rows before it, in order
    below: tuple[float, ...]  # heights of the active rows after it, in order
    row_x: float  # the carried row's geometry, as grabbed
    row_top: float
    row_width: float
    row_height: float
    grab_y: float  # how far down the row the pointer took hold
    scroll: float  # scroll position when the drag started


def landing_slot(
    slot: int, above: Sequence[float], below: Sequence[float], travel: float
) -> int:
    """Slot a row starting at `slot` lands in after moving `travel` pixels.

    Counting the neighbours it has been dragged past - one is passed once the
    row has travelled over half of that neighbour's height - rather than
    reading off an absolute position keeps the answer anchored: no movement
    means no change, whatever the rows around it happen to measure.
    """
    if travel > 0:
        passed = 0.0
        for height in below:
            if travel < passed + height / 2:
                break
            passed += height
            slot += 1
    elif travel < 0:
        passed = 0.0
        for height in reversed(above):
            if -travel < passed + height / 2:
                break
            passed += height
            slot -= 1
    return slot


class Popup(Gtk.Window):
    """The layer-shell surface itself."""

    def __init__(self, app: "DoApp", store: Store) -> None:
        super().__init__(application=app)
        self.store = store
        self.rows: list[TaskRow] = []
        self.active_rows: list[TaskRow] = []  # the reorderable subset, in display order
        self.shield: Shield | None = None  # set by DoApp after construction
        # Drag state. While `drag_row` is set that row is hidden, a gap widget
        # stands in the slot it would land in, and a snapshot of it floats
        # under the pointer.
        self.drag_row: TaskRow | None = None
        self._drag_geometry: DragGeometry | None = None
        self._drag_gap: Gtk.Widget | None = None
        self._drag_ghost: TaskRow | None = None
        self._drag_slot = 0  # where the gap sits, indexed among the other rows
        self._drag_offset = 0.0  # how far the pointer has travelled since grab
        self._autoscroll_id: int | None = None
        # The press being followed, until it turns out to be a click or a drag.
        self._press_row: TaskRow | None = None
        self._press_target: Gtk.Widget | None = None
        self._press_y = 0.0
        self._dragging = False

        self.set_default_size(CARD_WIDTH + 2 * SHADOW_MARGIN, -1)
        self.set_resizable(False)
        self.add_css_class("do-window")

        self._init_layer_shell()
        self._build_ui()

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

        self.connect("close-request", self._on_close_request)

    def _init_layer_shell(self) -> None:
        LayerShell.init_for_window(self)
        LayerShell.set_namespace(self, NAMESPACE)
        LayerShell.set_layer(self, LayerShell.Layer.OVERLAY)
        # Top-left, so it drops out of the checkmark button rather than the
        # middle of the screen. Anchoring beats a computed x: it stays correct
        # on any resolution and follows the focused monitor.
        LayerShell.set_anchor(self, LayerShell.Edge.TOP, True)
        LayerShell.set_anchor(self, LayerShell.Edge.LEFT, True)
        LayerShell.set_margin(self, LayerShell.Edge.TOP, 0)
        LayerShell.set_margin(self, LayerShell.Edge.LEFT, 0)
        # Zero (not -1) means: don't reserve space, but stay clear of whatever
        # already does - i.e. sit directly under the top bar, whatever its height.
        LayerShell.set_exclusive_zone(self, 0)
        # Hyprland does not hand keyboard focus to ON_DEMAND layers when they
        # map, and waiting for a click would defeat the point. EXCLUSIVE gets
        # the caret into the input the instant the surface appears.
        LayerShell.set_keyboard_mode(self, LayerShell.KeyboardMode.EXCLUSIVE)

    # -- layout ------------------------------------------------------------

    def _build_ui(self) -> None:
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        outer.set_margin_top(SHADOW_MARGIN // 2)
        outer.set_margin_bottom(SHADOW_MARGIN)
        outer.set_margin_end(SHADOW_MARGIN)
        # Narrower on the left so the card lands flush with the bar's edge;
        # the shadow points mostly downwards, so it loses little here.
        outer.set_margin_start(BAR_EDGE_GAP)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card.add_css_class("card")
        card.set_size_request(CARD_WIDTH - 2, -1)  # size request excludes the 1px border

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        header.add_css_class("header")
        title = Gtk.Label(label="Tasks", xalign=0.0, hexpand=True)
        title.add_css_class("header-title")
        header.append(title)
        self.count = Gtk.Label(xalign=1.0)
        self.count.add_css_class("header-count")
        header.append(self.count)
        card.append(header)

        self.scroller = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            vscrollbar_policy=Gtk.PolicyType.AUTOMATIC,
            propagate_natural_height=True,
            max_content_height=LIST_MAX_HEIGHT,
        )
        self.scroller.add_css_class("list-scroll")
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.list.add_css_class("list")
        # The carried row's snapshot is drawn in this overlay: it sits above the
        # list and shares its coordinate space, so placing it is just a margin.
        self.drag_layer = Gtk.Overlay()
        self.drag_layer.set_child(self.list)
        self.scroller.set_child(self.drag_layer)
        self._init_pointer()
        card.append(self.scroller)

        self.empty = Gtk.Label(label="Nothing to do")
        self.empty.add_css_class("empty")
        card.append(self.empty)

        input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        input_row.add_css_class("input-row")
        self.bullet = Gtk.Image.new_from_icon_name("list-add-symbolic")
        self.bullet.set_pixel_size(12)
        self.bullet.add_css_class("input-bullet")
        input_row.append(self.bullet)

        self.entry = Gtk.Entry(
            placeholder_text="Add a task...",
            has_frame=False,
            hexpand=True,
        )
        self.entry.add_css_class("input")
        self.entry.set_width_chars(1)
        self.entry.set_max_width_chars(1)
        self.entry.connect("activate", self._on_entry_activate)
        entry_keys = Gtk.EventControllerKey()
        entry_keys.connect("key-pressed", self._on_entry_key)
        self.entry.add_controller(entry_keys)
        input_row.append(self.entry)
        card.append(input_row)

        # Slides down from under the bar, right beneath the checkmark button,
        # so the popup reads as dropping out of it.
        self.revealer = Gtk.Revealer(
            transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN,
            transition_duration=170,
            reveal_child=False,
        )
        self.revealer.set_child(card)
        outer.append(self.revealer)
        self.set_child(outer)

    # -- pointer -----------------------------------------------------------

    def _init_pointer(self) -> None:
        """One capture-phase gesture on the list handles every press in it.

        It lives on the list rather than on the rows for two reasons. A drag
        has to keep receiving motion after the row it started on is taken out
        of the flow, and GTK resets a widget's controllers the moment it is
        unmapped - a row-owned gesture would die at the pickup. And capturing
        at the list means the sequence is only claimed once the pointer has
        travelled far enough to mean a reorder: below that the press is still
        an ordinary click, so the checkbox and the delete button work as usual
        and a click on a title opens its editor.
        """
        gesture = Gtk.GestureDrag()
        gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        gesture.set_button(Gdk.BUTTON_PRIMARY)
        gesture.connect("drag-begin", self._on_press_begin)
        gesture.connect("drag-update", self._on_press_update)
        gesture.connect("drag-end", self._on_press_end)
        gesture.connect("cancel", self._on_press_cancel)
        self.list.add_controller(gesture)

    def _on_press_begin(self, _gesture: Gtk.GestureDrag, x: float, y: float) -> None:
        # Coordinates are the list's own, which is also what the slot maths and
        # the gap are measured in. Nothing happens until the press goes
        # somewhere or comes back up.
        target = self.list.pick(x, y, Gtk.PickFlags.DEFAULT)
        self._press_target = target
        self._press_row = target.get_ancestor(TaskRow) if target is not None else None
        self._press_y = y
        self._dragging = False

    def _on_press_update(self, gesture: Gtk.GestureDrag, dx: float, dy: float) -> None:
        try:
            self._press_update(gesture, dx, dy)
        except Exception:  # noqa: BLE001 - see _recover
            self._recover("drag")

    def _press_update(self, gesture: Gtk.GestureDrag, dx: float, dy: float) -> None:
        if self._dragging:
            self.update_drag(dy)
            return
        row = self._press_row
        if row is None or row.editing or row.task["done"]:
            # Nothing to carry: a completed row keeps its slot, and a row being
            # edited needs its pointer for selecting text.
            return
        if max(abs(dx), abs(dy)) < DRAG_THRESHOLD:
            return  # still near enough the press to be a click
        if not self.begin_drag(row, self._press_y):
            return  # nothing to reorder; leave the press as a click
        # Past the threshold the sequence is ours. Claiming it cancels the
        # gestures underneath, so the release cannot also act as a click.
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        self._dragging = True
        self.update_drag(dy)

    def _on_press_end(self, gesture: Gtk.GestureDrag, dx: float, dy: float) -> None:
        try:
            self._press_end(gesture, dx, dy)
        except Exception:  # noqa: BLE001 - see _recover
            self._recover("drop")

    def _press_end(self, _gesture: Gtk.GestureDrag, dx: float, dy: float) -> None:
        if self._dragging:
            self._dragging = False
            # Release commits the slot the gap is holding; there is no separate
            # drop target to hit and no cancelled state to restore.
            self.finish_drag()
        elif max(abs(dx), abs(dy)) < DRAG_THRESHOLD and self._pressed_title():
            self._press_row.start_edit()
        self._press_row = self._press_target = None

    def _on_press_cancel(self, _gesture: Gtk.GestureDrag, _sequence: Gdk.EventSequence) -> None:
        # Taken away from us, by a button below claiming its own click or by
        # the popup closing. Put the list back the way it was.
        self._press_row = self._press_target = None
        if not self._dragging:
            return
        self._dragging = False
        self.cancel_drag()

    def _recover(self, what: str) -> None:
        """Never leave a half-carried row on screen.

        PyGObject only prints an exception raised inside a signal handler, so
        without this a failed drag would strand a hidden row, a gap and a ghost
        until the popup was restarted - much worse than a reorder that did not
        take. Print what went wrong and put the list back.
        """
        traceback.print_exc()
        print(f"do: {what} failed; the list was put back", file=sys.stderr)
        self._dragging = False
        self._press_row = self._press_target = None
        if self.drag_row is not None:
            self.cancel_drag()

    def _pressed_title(self) -> bool:
        """Did the press land on a row's title, rather than on a control?"""
        row = self._press_row
        return row is not None and self._press_target in (row.label, row.stack, row)

    # -- drag reorder ------------------------------------------------------
    #
    # A drag lifts the row out of the list: the row itself is hidden, a gap of
    # exactly its height is inserted wherever a release would drop it, and a
    # snapshot of it follows the pointer above the list. Nothing is written
    # until the button comes back up.

    def begin_drag(self, row: TaskRow, press_y: float) -> bool:
        """Pick `row` up, held at list-space `press_y`.

        False when there is nothing the row could be moved past.
        """
        if self.drag_row is not None or len(self.active_rows) < 2:
            return False
        geometry = self._measure_drag(row, press_y)
        if geometry is None:  # not laid out yet; leave the press as a click
            return False

        self.drag_row = row
        self._drag_geometry = geometry
        self._drag_offset = 0.0
        self._drag_slot = geometry.slot

        self._drag_ghost = self._build_ghost(row, geometry)  # snapshot while visible
        self._drag_gap = self._build_gap(geometry.row_height)
        self.list.insert_child_after(self._drag_gap, self._sibling_before(self._drag_slot))
        row.set_visible(False)

        self._autoscroll_id = GLib.timeout_add(AUTOSCROLL_INTERVAL_MS, self._autoscroll_tick)
        self._sync_drag()
        log(f"drag begin: {row.task['title']!r} from {self._drag_slot}")
        return True

    def update_drag(self, offset: float) -> None:
        """Feed the pointer's travel since the grab, in pixels."""
        if self.drag_row is None:
            return
        self._drag_offset = offset
        self._sync_drag()

    def finish_drag(self) -> None:
        """Release: the row takes the slot the gap has been holding."""
        row, slot = self.drag_row, self._drag_slot
        if row is None:
            return
        self._end_drag()
        self.store.reorder(row.task["id"], slot)
        # Rebuilt either way: even an unchanged order has a hidden row to restore.
        self.refresh()
        log(f"drag end: {row.task['title']!r} -> {slot}")

    def cancel_drag(self) -> None:
        """Put the list back untouched (Escape, or the popup closing mid-drag)."""
        if self.drag_row is None:
            return
        self._end_drag()
        self.refresh()
        log("drag cancelled")

    # -- drag internals ----------------------------------------------------

    def _measure_drag(self, row: TaskRow, press_y: float) -> DragGeometry | None:
        carried = self._bounds_in_list(row)
        if carried is None:
            return None
        slot = self.active_rows.index(row)
        heights = []
        for other in self.active_rows:
            if other is row:
                continue
            bounds = self._bounds_in_list(other)
            if bounds is None:
                return None
            heights.append(bounds[3])
        return DragGeometry(
            slot=slot,
            above=tuple(heights[:slot]),
            below=tuple(heights[slot:]),
            row_x=carried[0],
            row_top=carried[1],
            row_width=carried[2],
            row_height=carried[3],
            grab_y=press_y - carried[1],
            scroll=self.scroller.get_vadjustment().get_value(),
        )

    def _bounds_in_list(self, widget: Gtk.Widget) -> tuple[float, float, float, float] | None:
        """x, y, width, height of `widget` in the list's coordinate space."""
        ok, rect = widget.compute_bounds(self.list)
        if not ok:
            return None
        return rect.origin.x, rect.origin.y, rect.size.width, rect.size.height

    def _sibling_before(self, slot: int) -> Gtk.Widget | None:
        """The row the gap goes after, or None to put it at the very top."""
        others = [r for r in self.active_rows if r is not self.drag_row]
        return others[slot - 1] if 0 < slot <= len(others) else None

    def _build_gap(self, height: float) -> Gtk.Widget:
        """The space that opens up where the carried row will land."""
        gap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        gap.add_css_class("drop-gap")
        # Exactly the room the row vacated, so nothing else shifts when it
        # eventually takes this slot.
        gap.set_size_request(-1, int(round(height)))
        marker = Gtk.Box(hexpand=True, vexpand=True)
        marker.add_css_class("drop-gap-marker")
        gap.append(marker)
        return gap

    def _build_ghost(self, row: TaskRow, geometry: DragGeometry) -> TaskRow:
        """The lifted copy of the row that follows the pointer.

        A second real row rather than a snapshot of the first: it costs one
        widget, and it stays sharp at any display scale, which a texture
        rendered at one scale and composited at another does not.
        """
        ghost = TaskRow(row.task, self)
        ghost.add_css_class("drag-ghost")
        ghost.set_can_target(False)  # decoration only; never takes the pointer
        ghost.set_can_focus(False)
        ghost.set_focusable(False)
        ghost.set_halign(Gtk.Align.START)
        ghost.set_valign(Gtk.Align.START)
        ghost.set_size_request(int(round(geometry.row_width)), int(round(geometry.row_height)))
        ghost.set_margin_start(int(round(geometry.row_x)))
        self.drag_layer.add_overlay(ghost)
        return ghost

    def _carried_top(self) -> float:
        """List-space y of the carried row's top edge, right now.

        The pointer is fixed to the screen, so anything the autoscroll moves
        under it has to be added back in.
        """
        geometry = self._drag_geometry
        drift = self.scroller.get_vadjustment().get_value() - geometry.scroll
        return geometry.row_top + self._drag_offset + drift

    def _sync_drag(self) -> None:
        """Put the ghost under the pointer and the gap where a release lands."""
        geometry = self._drag_geometry
        if self.drag_row is None or geometry is None:
            return
        top = self._carried_top()
        self._place_ghost(top, geometry)
        self._move_gap(
            landing_slot(geometry.slot, geometry.above, geometry.below, top - geometry.row_top)
        )

    def _place_ghost(self, top: float, geometry: DragGeometry) -> None:
        if self._drag_ghost is None:
            return
        limit = max(self.list.get_height() - geometry.row_height, 0.0)
        self._drag_ghost.set_margin_top(int(round(min(max(top, 0.0), limit))))

    def _move_gap(self, slot: int) -> None:
        if self._drag_gap is None or slot == self._drag_slot:
            return
        self.list.reorder_child_after(self._drag_gap, self._sibling_before(slot))
        self._drag_slot = slot
        log(f"drag slot: {slot}")

    def _autoscroll_tick(self) -> bool:
        """Scroll the list while the pointer rests near either edge."""
        geometry = self._drag_geometry
        if self.drag_row is None or geometry is None:
            self._autoscroll_id = None
            return GLib.SOURCE_REMOVE
        adj = self.scroller.get_vadjustment()
        limit = max(adj.get_upper() - adj.get_page_size(), 0.0)
        if limit <= 0:  # everything fits; nowhere to scroll
            return GLib.SOURCE_CONTINUE
        pointer = self._carried_top() + geometry.grab_y - adj.get_value()
        step = 0
        if pointer < AUTOSCROLL_ZONE:
            step = -AUTOSCROLL_STEP
        elif pointer > self.scroller.get_height() - AUTOSCROLL_ZONE:
            step = AUTOSCROLL_STEP
        if step:
            value = min(max(adj.get_value() + step, 0.0), limit)
            if value != adj.get_value():
                adj.set_value(value)
                self._sync_drag()  # the pointer stood still; the content moved
        return GLib.SOURCE_CONTINUE

    def _end_drag(self) -> None:
        """Take everything begin_drag put on screen back off. Idempotent."""
        if self._autoscroll_id is not None:
            GLib.source_remove(self._autoscroll_id)
            self._autoscroll_id = None
        if self._drag_gap is not None:
            if self._drag_gap.get_parent() is self.list:
                self.list.remove(self._drag_gap)
            self._drag_gap = None
        if self._drag_ghost is not None:
            if self._drag_ghost.get_parent() is not None:
                self.drag_layer.remove_overlay(self._drag_ghost)
            self._drag_ghost = None
        if self.drag_row is not None:
            self.drag_row.set_visible(True)
            self.drag_row = None
        self._drag_geometry = None
        self._drag_offset = 0.0
        self._drag_slot = 0

    # -- rendering ---------------------------------------------------------

    def refresh(self, focus_task_id: str | None = None) -> None:
        # Rebuilding under a carried row would strand the gap and the ghost.
        self._end_drag()
        while (child := self.list.get_first_child()) is not None:
            self.list.remove(child)
        self.rows = []
        self.active_rows = []

        active, completed = self.store.active(), self.store.completed()

        for task in active:
            self._append_row(task)

        if completed:
            if active:
                sep = Gtk.Label(label="Completed", xalign=0.0)
                sep.add_css_class("section")
                self.list.append(sep)
            for task in completed:
                self._append_row(task)

        has_tasks = bool(self.store.tasks)
        self.scroller.set_visible(has_tasks)
        self.empty.set_visible(not has_tasks)
        self.count.set_text(str(len(active)) if active else "")

        if focus_task_id is not None:
            for row in self.rows:
                if row.task["id"] == focus_task_id:
                    row.grab_focus()
                    return
        # Otherwise the input stays the resting place for focus.
        self.focus_input()

    def _append_row(self, task: dict) -> None:
        row = TaskRow(task, self)
        self.list.append(row)
        self.rows.append(row)
        if not task["done"]:
            self.active_rows.append(row)

    def focus_input(self) -> None:
        self.entry.grab_focus()

    def _scroll_to_bottom(self) -> None:
        adj = self.scroller.get_vadjustment()
        adj.set_value(adj.get_upper() - adj.get_page_size())
        return GLib.SOURCE_REMOVE

    # -- actions -----------------------------------------------------------

    def add_task(self) -> None:
        text = self.entry.get_text()
        if not text.strip():
            return
        self.store.add(text)
        self.entry.set_text("")
        self.refresh()
        self.focus_input()
        GLib.idle_add(self._scroll_to_bottom)

    def toggle_task(self, task_id: str, refocus_input: bool) -> None:
        task = self.store.get(task_id)
        if task is None:
            return
        self.store.set_done(task_id, not task["done"])
        self.refresh(focus_task_id=None if refocus_input else task_id)

    def delete_task(self, task_id: str) -> None:
        self.store.remove(task_id)
        self.refresh()

    # -- reordering --------------------------------------------------------

    def move_task(self, task_id: str, index: int) -> None:
        if self.store.reorder(task_id, index):
            self.refresh(focus_task_id=task_id)

    def move_task_relative(self, row: TaskRow, delta: int) -> None:
        try:
            i = self.active_rows.index(row)
        except ValueError:
            return
        self.move_task(row.task["id"], i + delta)

    def move_focus(self, row: TaskRow, forward: bool) -> None:
        try:
            i = self.rows.index(row)
        except ValueError:
            return
        j = i + (1 if forward else -1)
        if j < 0:
            self.focus_input()
        elif j < len(self.rows):
            self.rows[j].grab_focus()

    # -- events ------------------------------------------------------------

    def _on_entry_activate(self, _entry: Gtk.Entry) -> None:
        self.add_task()

    def _on_entry_key(self, _c: Gtk.EventControllerKey, keyval: int, _kc: int, state: Gdk.ModifierType) -> bool:
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and state & Gdk.ModifierType.CONTROL_MASK:
            self.add_task()
            return True
        if keyval == Gdk.KEY_Down and self.rows:
            self.rows[0].grab_focus()
            return True
        return False

    def _on_key(self, _c: Gtk.EventControllerKey, keyval: int, _kc: int, _st: Gdk.ModifierType) -> bool:
        if keyval == Gdk.KEY_Escape:
            if self.drag_row is not None:
                self.cancel_drag()  # drop the row back where it came from
                return True
            focused = self.get_focus()
            row = focused.get_ancestor(TaskRow) if focused else None
            if isinstance(row, TaskRow) and row.editing:
                row.cancel_edit()
            elif isinstance(row, TaskRow):
                self.focus_input()
            else:
                self.hide_popup()
            return True
        return False

    # Closing is deliberate only - Escape, Super + D, the bar button, or a
    # click anywhere outside (the Shield surface reports those). The exclusive
    # keyboard grab keeps typing instant; the shield is what makes it feel
    # like a popover rather than a modal.

    def _on_close_request(self, _window: Gtk.Window) -> bool:
        self.hide_popup()
        return True  # never destroy; the process stays resident

    # -- visibility --------------------------------------------------------

    def show_popup(self) -> None:
        if self.get_visible():
            self.focus_input()
            return
        self.store.tasks = []
        self.store.load()  # pick up edits made while we were hidden
        self.entry.set_text("")
        self.refresh()
        if self.shield is not None:
            self.shield.present()
        self.present()
        self.focus_input()
        GLib.idle_add(self._after_present)
        log("shown")

    def _after_present(self) -> bool:
        self.revealer.set_reveal_child(True)  # slide out from under the bar
        # Open at the top of the list; only adding a task scrolls to the bottom.
        self.scroller.get_vadjustment().set_value(0)
        self._reassert_keyboard_focus()
        return GLib.SOURCE_REMOVE

    _FOCUS_RETRIES = 5
    _FOCUS_RETRY_INTERVAL_MS = 60

    def _reassert_keyboard_focus(self, attempt: int = 0) -> bool:
        """Keep re-grabbing focus for a short window after mapping.

        Hyprland hands an EXCLUSIVE layer surface its keyboard focus
        asynchronously, tied to that surface's own configure/ack cycle. On a
        lightly loaded system that finishes well within present()'s first
        idle turn; right after login, with every autostart program competing
        for CPU and disk, it can take noticeably longer - and a grab_focus()
        issued too early is simply lost. The caret still blinks either way
        (that part is pure GTK-side bookkeeping, not proof the compositor
        agrees), and gtk4-layer-shell exposes no signal for genuine
        keyboard-enter on this surface type to wait on instead. Spreading a
        few retries over a short, bounded window is what closes that gap.
        """
        if not self.get_visible():
            return GLib.SOURCE_REMOVE
        self.focus_input()
        if attempt < self._FOCUS_RETRIES:
            GLib.timeout_add(
                self._FOCUS_RETRY_INTERVAL_MS, self._reassert_keyboard_focus, attempt + 1
            )
        return GLib.SOURCE_REMOVE

    def hide_popup(self) -> None:
        self.cancel_drag()
        focused = self.get_focus()
        row = focused.get_ancestor(TaskRow) if focused else None
        if isinstance(row, TaskRow) and row.editing:
            row.commit_edit()
        # Reset the reveal so the next open slides in again, and drop the
        # shield so normal windows get their clicks back.
        self.revealer.set_reveal_child(False)
        if self.shield is not None:
            self.shield.set_visible(False)
        self.set_visible(False)
        log("hidden")

    def toggle_popup(self) -> None:
        if self.get_visible():
            self.hide_popup()
        else:
            self.show_popup()


class DoApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
        )
        self.popup: Popup | None = None
        self.add_main_option(
            "daemon", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
            "Start resident without showing the popup", None,
        )
        for name, handler in (
            ("toggle", lambda *_: self._with_popup(Popup.toggle_popup)),
            ("show", lambda *_: self._with_popup(Popup.show_popup)),
            ("hide", lambda *_: self._with_popup(Popup.hide_popup)),
            ("quit", lambda *_: self.quit()),
        ):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", handler)
            self.add_action(action)

    def _with_popup(self, method) -> None:
        if self.popup is not None:
            method(self.popup)

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        self._load_css()
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.popup = Popup(self, Store())
        self.popup.shield = Shield(self.popup.hide_popup)
        self.hold()  # stay alive with no visible window

    def _load_css(self) -> None:
        provider = Gtk.CssProvider()
        try:
            provider.load_from_path(str(STYLE_FILE))
        except GLib.Error as exc:
            print(f"do: css: {exc}", file=sys.stderr)
            return
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    def do_command_line(self, command_line: Gio.ApplicationCommandLine) -> int:
        options = command_line.get_options_dict()
        if not options.contains("daemon"):
            self._with_popup(Popup.toggle_popup)
        return 0

    def do_activate(self) -> None:
        self._with_popup(Popup.toggle_popup)


def main() -> int:
    return DoApp().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
