"""Native GNOME frames and virtual input, only on the container session bus."""
import time

import dbus
from PIL import Image


class Display:
    def __init__(self):
        bus = dbus.SessionBus()
        obj = bus.get_object('org.gnome.Shell', '/org/gnome/Shell/SiteShots')
        self.shell = dbus.Interface(obj, 'org.gnome.Shell.SiteShots')

    def frame(self):
        with Image.open(str(self.shell.Frame())) as frame:
            if frame.size != (3840, 2160):
                raise RuntimeError(f'Expected a 4K desktop, got {frame.size}')
            return frame.convert('RGB')

    def pointer(self, x, y, down=None):
        self.shell.Move(x / 2, y / 2)
        if down is not None:
            self.shell.Button(down)

    def click(self, x, y):
        self.pointer(x, y, True)
        time.sleep(.08)
        self.pointer(x, y, False)

    def key(self, *keys):
        codes = {'alt': 0xffe9, 'f4': 0xffc1, 'esc': 0xff1b, 'super': 0xffeb, 'shift': 0xffe1, 'end': 0xff57,
                 'home': 0xff50, 'menu': 0xff67, 'right': 0xff53}
        for key in keys:
            self.shell.Key(codes[key], True)
        time.sleep(.08)
        for key in reversed(keys):
            self.shell.Key(codes[key], False)
