"""Song settings and ordered, portable preset storage."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


def capture(c):
    return dict(octave=c.octave, tonic=c.tonic, scale=c.scale_name,
                mode=c.mode_index, split=c.split_state, octave_split=c.options.octave_split,
                sharps=c.use_sharps, position=c.position.x, rotated=c.rotated, flipped=c.flipped)


def validate(song, scales):
    if not isinstance(song, dict):
        raise ValueError("Expected song settings")
    for field in ("octave", "tonic", "mode", "octave_split", "position"):
        if type(song.get(field)) is not int or abs(song[field]) > 1000:
            raise ValueError(f"Invalid {field}")
    for field in ("sharps", "split", "rotated", "flipped"):
        if type(song.get(field)) is not bool:
            raise ValueError(f"Invalid {field}")
    for i, scale in enumerate(scales):
        if scale["name"] == song.get("scale") and 0 <= song["mode"] < scale["notes"].count("x"):
            return i
    raise ValueError("Unknown scale or mode")


def apply(c, song, *, starting=False):
    index = validate(song, c.scale_db)
    if song["split"] and not c.split_out:
        raise ValueError("Connect the split MIDI output and restart Midimech.")
    # Note-off uses the current mapping. Silence the previous routes first.
    with c.pedal_route_change():
        if not starting:
            if c.pedals:
                c.pedals.reset(c)
            for port in [c.midi_out] + ([c.split_out] if c.is_split() else []):
                for channel in range(16):
                    for cc in (64, 123, 120):
                        c.midi_write(port, [0xb0 | channel, cc, 0])
        c.octave, c.tonic = song["octave"], song["tonic"]
        c.position.x, c.rotated, c.flipped = song["position"], song["rotated"], song["flipped"]
        c.set_scale(index, song["mode"])
        if c.use_sharps != song["sharps"]:
            c.toggle_sharps_flats()
        c.options.octave_split = song["octave_split"]
        c.split_state = song["split"]
        c.btn_split.set_text("SPLIT: " + ("ON" if c.split_state else "OFF"))
        c.clear_marks(use_lights=False)
        c.note_set.clear()
        c.chord_notes[:] = [False] * 128
        c.dirty_chord = False
        c.chord = ""
        c.dirty = c.dirty_lights = True


class Songs:
    def __init__(self, scales, path="presets.json"):
        self.path = Path(path)
        self.scales = scales
        self.items = []
        self.error = ""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8-sig"))
            if not isinstance(data, list):
                raise ValueError("Expected a list")
            names = set()
            for song in data:
                validate(song, scales)
                name = song.get("name")
                if not isinstance(name, str) or not name.strip() or name.casefold() in names:
                    raise ValueError("Invalid or duplicate name")
                names.add(name.casefold())
            if any(type(s.get("startup", False)) is not bool for s in data) or sum(
                    s.get("startup", False) for s in data) > 1:
                raise ValueError("Invalid startup selection")
            self.items = data
        except FileNotFoundError:
            pass
        except (ValueError, OSError) as exc:
            self.error = f"Cannot load presets.json. {exc}"
            print(self.error)

    def commit(self, items):
        if self.error:
            raise ValueError(self.error)
        with NamedTemporaryFile("w", encoding="utf-8", dir=self.path.parent, delete=False) as f:
            temp = Path(f.name)
        try:
            temp.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            temp.replace(self.path)
        finally:
            temp.unlink(missing_ok=True)
        self.items = items

    def save(self, name, settings, index=None):
        name = name.strip()
        if not name or any(i != index and s["name"].casefold() == name.casefold()
                           for i, s in enumerate(self.items)):
            raise ValueError("Enter a unique song name.")
        validate(settings, self.scales)
        items = self.items.copy()
        song = dict(settings, name=name)
        if index is None:
            index = len(items)
            items.append(song)
        else:
            if self.startup == index:
                song["startup"] = True
            items[index] = song
        self.commit(items)
        return index

    @property
    def startup(self):
        return next((i for i, song in enumerate(self.items) if song.get("startup")), None)

    def set_startup(self, index):
        items = [song.copy() for song in self.items]
        for song in items:
            song.pop("startup", None)
        if index is not None:
            items[index]["startup"] = True
        self.commit(items)

    def move(self, index, delta):
        dest = index + delta
        if 0 <= dest < len(self.items):
            items = self.items.copy()
            items.insert(dest, items.pop(index))
            self.commit(items)
            return dest
        return index

    def delete(self, index):
        self.commit(self.items[:index] + self.items[index+1:])
