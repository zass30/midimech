"""Song menu using the same pygame_gui theme and button height as the toolbar."""
import pygame as pg
import pygame_gui as gui
from pygame_gui.elements import UIButton, UILabel, UIPanel, UITextEntryLine

from src.constants import TITLE
from src.presets import Songs, apply, capture


class PresetBar:
    page = 5

    def __init__(self, c):
        self.core = c
        self.songs = Songs(c.scale_db)
        self.default = capture(c)
        self.index = None
        self.target = None  # Managed song, independent of the playing song.
        self.popup = ""
        self.panel = self.entry = None
        self.buttons = {}
        self.offset = 0
        self.notice = self.songs.error
        self.until = 0
        self.blocked = set()
        self.dismissed = False
        self.caption = ""
        startup = self.songs.startup
        if startup is not None:
            try:
                apply(c, self.songs.items[startup], starting=True)
                self.index = startup
            except ValueError as exc:
                self.message(str(exc))

    def update_caption(self):
        c = self.core
        song = self.default if self.index is None else self.songs.items[self.index]
        changed = any(song[k] != v for k, v in capture(c).items())
        label = song.get("name", "Default settings") + (" *" if changed else "")
        title = f"{TITLE}   |   {label}   |   {c.NOTES[c.tonic % 12]} {c.mode_name}   |   Octave {c.octave:+d}"
        if self.songs.error or pg.time.get_ticks() < self.until:
            title += "   |   " + (self.songs.error or self.notice)
        if self.caption != title:
            pg.display.set_caption(title)
            self.caption = title

    def message(self, text):
        self.notice = text
        self.until = pg.time.get_ticks() + 4000
        if self.popup:
            self.heading.set_text(text[:32])

    def close(self):
        if self.panel:
            self.panel.kill()
        self.panel = self.entry = None
        self.popup = ""
        self.buttons.clear()

    def show(self, mode="list"):
        self.close()
        self.popup = mode
        c, items, i = self.core, self.songs.items, self.target
        manager = c.gui
        rect = pg.Rect(c.btn_presets.rect.right - 320, c.menu_sz, 320, 230)
        self.panel = UIPanel(rect, starting_height=3, manager=manager)
        width = self.panel.get_container().get_size()[0] - 12
        half = width // 2

        def label(y, text, x=0, w=width, h=30):
            return UILabel(pg.Rect(6+x, 6+y, w, h), text, manager, self.panel)

        def button(key, x, y, w, text, enabled=True, h=32, tip=None):
            b = UIButton(pg.Rect(6+x, 6+y, w, h), text, manager, self.panel,
                         tool_tip_text=tip)
            self.buttons[key] = b
            if not enabled:
                b.disable()
            return b

        def pair(y, left, right):
            button(left[0], 0, y, half, *left[1:])
            button(right[0], half, y, width-half, *right[1:])

        if mode == "list":
            count = len(items)
            self.offset = max(0, min(self.offset, count-self.page))
            start = self.offset
            stop = min(count, start+self.page)
            title = f"PRESETS     {start+1} - {stop} / {count}" if count > self.page else "PRESETS"
            self.heading = label(0, title, h=24)
            if count > self.page:
                button("prev", 0, 0, 35, "<", start > 0, h=24)
                button("next", width-35, 0, 35, ">", stop < count, h=24)
            if not items:
                label(72, "No presets yet")
                label(99, "Use SAVE AS to add one.")
            for j in range(start, stop):
                y = 24 + (j-start)*31
                label(y, f"Ctrl+{j+1}" if j < 9 else str(j+1), 0, 58)
                name = items[j]["name"]
                marked = j == self.songs.startup
                available = width - 58 - (20 if marked else 0)
                font = c.btn_presets.font
                short = name
                if font.size(name)[0] > available-12:
                    while short and font.size(short + "...")[0] > available-12:
                        short = short[:-1]
                    short += "..."
                b = button(j, 58, y, available, short, h=31,
                           tip=name if short != name else None)
                if self.index == j:
                    b.select()
                if marked:
                    # The bundled font does not always include a star glyph.
                    star = pg.Surface((16, 16), pg.SRCALPHA)
                    pg.draw.polygon(star, "#f4cc69", [(8,0),(10,5),(16,6),(11,10),
                                    (13,16),(8,13),(3,16),(5,10),(0,6),(6,5)])
                    gui.elements.UIImage(pg.Rect(6+width-18, 6+y+7, 16, 16),
                                         star, manager=manager, container=self.panel,
                                         starting_height=2)
            pair(180, ("new", "SAVE AS"), ("manage", "MANAGE", bool(items)))
            if self.songs.error:
                self.message(self.songs.error)
            return

        if mode == "manage":
            self.heading = label(0, f"MANAGE     {i+1} / {len(items)}")
            button("previous_song", 0, 0, 35, "<", i > 0, h=28)
            button("next_song", width-35, 0, 35, ">", i+1 < len(items), h=28)
            label(28, items[i]["name"])
            pair(60, ("save", "SAVE", i == self.index), ("rename", "RENAME"))
            pair(92, ("up", "MOVE UP", i > 0), ("down", "MOVE DOWN", i+1 < len(items)))
            button("startup", 0, 124, width,
                   "CLEAR STARTUP" if i == self.songs.startup else "SET AS STARTUP")
            pair(180, ("back", "BACK"), ("delete", "DELETE"))
            return

        title = {"name": "NEW PRESET", "rename": "RENAME PRESET",
                 "delete": "DELETE THIS PRESET?"}[mode]
        self.heading = label(12, title)
        if mode in ("name", "rename"):
            initial = items[i]["name"] if mode == "rename" else ""
            self.entry = UITextEntryLine(pg.Rect(6, 83, width, 34), manager, self.panel,
                                         initial_text=initial)
            self.entry.set_text_length_limit(32)
            manager.set_focus_set(self.entry)
        else:
            label(76, items[i]["name"])
            if i == self.songs.startup:
                label(110, "This also clears startup.")
        pair(180, ("cancel", "CANCEL"), ("confirm", "DELETE" if mode == "delete" else "SAVE"))

    def reveal(self, index):
        if index is not None:
            self.offset = max(index-self.page+1, min(index, self.offset))

    def recall(self, index):
        if index is not None and index >= len(self.songs.items):
            self.message("No song in this slot")
            return
        apply(self.core, self.default if index is None else self.songs.items[index])
        self.close()
        self.index = index
        self.notice = ""

    def action(self, key):
        i, songs = self.target, self.songs
        if key == "list":
            self.offset = 0
            self.reveal(self.index)
            self.show()
        elif type(key) is int:
            self.recall(key)
        elif key in ("prev", "next"):
            self.scroll(self.page if key == "next" else -self.page)
        elif key == "manage":
            self.target = self.index if self.index is not None else self.offset
            self.show("manage")
        elif key in ("previous_song", "next_song"):
            self.target += -1 if key == "previous_song" else 1
            self.show("manage")
        elif key == "back":
            self.reveal(i)
            self.show()
        elif key == "startup":
            if i != songs.startup and i == self.index and any(
                    songs.items[i][k] != v for k, v in capture(self.core).items()):
                self.message("Save your changes first.")
                return
            songs.set_startup(None if i == songs.startup else i)
            self.show("manage")
            self.message("Startup cleared" if songs.startup is None else "Startup saved")
        elif key in ("new", "rename", "delete"):
            self.show("name" if key == "new" else key)
        elif key == "confirm":
            if self.popup == "name":
                self.index = songs.save(self.entry.get_text(), capture(self.core))
                self.close()
                self.message("Saved")
            elif self.popup == "rename":
                songs.save(self.entry.get_text(), songs.items[i], i)
                self.show("manage")
            elif self.popup == "delete":
                songs.delete(i)
                if self.index == i:
                    self.index = None
                elif self.index is not None and i < self.index:
                    self.index -= 1
                self.show()
        elif key == "cancel":
            self.show("list" if self.popup == "name" else "manage")
        elif key == "save" and i == self.index:
            songs.save(songs.items[i]["name"], capture(self.core), i)
            self.close()
            self.message("Saved")
        elif key in ("up", "down"):
            dest = songs.move(i, -1 if key == "up" else 1)
            if self.index == i:
                self.index = dest
            elif self.index == dest:
                self.index = i
            self.target = dest
            self.show("manage")

    def scroll(self, delta):
        self.offset += delta
        self.show()

    def handle(self, ev):
        try:
            return self.process(ev)
        except (ValueError, OSError) as exc:
            self.message(str(exc))
            return True

    def process(self, ev):
        if ev.type == gui.UI_BUTTON_PRESSED:
            if ev.ui_element == self.core.btn_presets:
                self.action("list")
                return True
            for key, button in self.buttons.items():
                if button == ev.ui_element:
                    self.action(key)
                    return True
        if ev.type == pg.KEYUP and ev.key in self.blocked:
            self.blocked.discard(ev.key)
            return True
        if ev.type == pg.KEYDOWN:
            if not self.entry and ev.mod & pg.KMOD_CTRL and pg.K_0 <= ev.key <= pg.K_9:
                if ev.key not in self.blocked:
                    self.blocked.add(ev.key)
                    self.recall(self.songs.startup if ev.key == pg.K_0 else ev.key - pg.K_1)
                return True
            if self.popup:
                self.blocked.add(ev.key)
                if ev.key == pg.K_ESCAPE:
                    self.close()
                elif ev.key in (pg.K_RETURN, pg.K_KP_ENTER) and self.entry:
                    self.action("confirm")
                else:
                    self.core.gui.process_events(ev)
                return True
        if ev.type == pg.MOUSEBUTTONUP and self.dismissed:
            self.dismissed = False
            return True
        if not self.popup:
            return False
        if ev.type == pg.MOUSEWHEEL and self.popup == "list":
            self.scroll(-ev.y)
            return True
        if ev.type == pg.MOUSEBUTTONDOWN and ev.button == 3 and self.popup == "list":
            for key, button in self.buttons.items():
                if type(key) is int and button.rect.collidepoint(ev.pos):
                    self.target = key
                    self.dismissed = True
                    self.show("manage")
                    return True
        if ev.type == pg.MOUSEBUTTONDOWN and not self.panel.rect.collidepoint(ev.pos):
            self.dismissed = True
            self.close()
            return True
        if ev.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEMOTION, pg.TEXTINPUT):
            self.core.gui.process_events(ev)
            return True
        return False
