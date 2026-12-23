"""Independent sustain switches for the instrument and foot MIDI inputs."""
from threading import RLock


def parse_pedal(value):
    try:
        source, channel, cc = value.lower().strip().split(":")
        channel, cc = int(channel), int(cc)
        if source in ("linnstrument", "foot") and 1 <= channel <= 16 and 0 <= cc <= 127:
            return source, channel, cc
    except (AttributeError, ValueError):
        pass
    raise ValueError(f"Invalid pedal {value!r}. Use linnstrument:1:64 or foot:1:64 (source:channel 1-16:CC 0-127).")


class SustainPedals:
    def __init__(self, left, right, foot_in):
        self.left = parse_pedal(left)
        self.right = parse_pedal(right)
        if self.left == self.right:
            raise ValueError("left_pedal and right_pedal must have distinct assignments.")
        if not foot_in and "foot" in (self.left[0], self.right[0]):
            raise ValueError("Set foot_in to the foot controller port name in lowercase.")
        self.held = set()
        self.active = set()
        self.lock = RLock()
        self.closed = False

    def handle(self, core, key, value):
        if key not in (self.left, self.right):
            # A stray legacy CC64 could release a pedal on either output.
            return key[2] == 64
        with self.lock:
            if not self.closed:
                if value >= 64:
                    self.held.add(key)
                else:
                    self.held.discard(key)
                self.sync(core)
        return True

    def sync(self, core):
        # Called under the same lock from the MIDI callbacks and UI toggles.
        # Both pedals share the main output when split is off.
        status = 0xB0 | ((core.options.one_channel or 1) - 1)
        desired = {(key == self.right and bool(core.is_split()), status)
                   for key in self.held}
        for routes, value in ((self.active - desired, 0), (desired - self.active, 127)):
            for right, channel_status in sorted(routes):
                output = core.split_out if right else core.midi_out
                core.midi_write(output, [channel_status, 64, value])
        self.active = desired

    def reset(self, core, closing=False):
        with self.lock:
            self.closed |= closing
            self.held.clear()
            self.sync(core)
