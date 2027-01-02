// Only installed in a disposable desktop. Use the stage's native pixels, without a cursor.
import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';

const xml = `<node><interface name="org.gnome.Shell.SiteShots">
<method name="Frame"><arg type="s" direction="out"/></method>
<method name="Move"><arg type="d" direction="in"/><arg type="d" direction="in"/></method>
<method name="Button"><arg type="b" direction="in"/></method>
<method name="Key"><arg type="u" direction="in"/><arg type="b" direction="in"/></method>
</interface></node>`;

export default class {
    enable() {
        const seat = global.stage.context.get_backend().get_default_seat();
        this.mouse = seat.create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE);
        this.keyboard = seat.create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE);
        this.bus = Gio.DBusExportedObject.wrapJSObject(xml, this);
        this.bus.export(Gio.DBus.session, '/org/gnome/Shell/SiteShots');
    }
    disable() {
        this.bus.unexport();
        this.mouse = this.keyboard = null;
    }
    Move(x, y) { this.mouse.notify_absolute_motion(GLib.get_monotonic_time(), x, y); }
    Button(down) { this.mouse.notify_button(GLib.get_monotonic_time(), 1, down ? 1 : 0); }
    Key(key, down) { this.keyboard.notify_keyval(GLib.get_monotonic_time(), key, down ? 1 : 0); }
    async FrameAsync(_, call) {
        try {
            const path = GLib.get_user_runtime_dir() + '/site-frame.png';
            const stream = Gio.File.new_for_path(path).replace(null, false, Gio.FileCreateFlags.PRIVATE, null);
            const shot = new Shell.Screenshot();
            await new Promise((resolve, reject) => {
                shot.screenshot(false, stream, (obj, result) => {
                    try { obj.screenshot_finish(result); resolve(); } catch (e) { reject(e); }
                });
            });
            stream.close(null);
            call.return_value(new GLib.Variant('(s)', [path]));
        } catch (e) {
            call.return_dbus_error('org.gnome.Shell.SiteShots.Error', String(e));
        }
    }
}
