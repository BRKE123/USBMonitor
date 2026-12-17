import St from 'gi://St';
import Gio from 'gi://Gio';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

export default class USBMonitor extends Extension {
    enable() {
        this.button = new PanelMenu.Button(0, 'USB Monitor V2');
        this.icon = new St.Icon({
            icon_name: 'video-display-symbolic',
            style_class: 'system-status-icon',
        });
        this.button.add_child(this.icon);
        this.status = new PopupMenu.PopupMenuItem('USB Monitor V2', {reactive: false});
        this.button.menu.addMenuItem(this.status);
        this.button.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        for (const [label, action] of [['Start', 'start'], ['Stop', 'stop'], ['Restart', 'restart']])
            this.button.menu.addAction(label + ' Monitor', () => this.run(action));
        this.button.menu.connect('open-state-changed', () => this.run('is-active'));
        Main.panel.addToStatusArea('usbmonitor-brke', this.button, 0, 'right');
        this.run('is-active');
    }

    async run(action) {
        try {
            const p = Gio.Subprocess.new(
                ['systemctl', '--user', action, 'usbmonitor.service'],
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE);
            const [, out, error] = await p.communicate_utf8_async(null, null);
            if (!this.button)
                return;
            if (action !== 'is-active') {
                if (!p.get_successful())
                    Main.notify('USB Monitor', error.trim() || 'Service command failed');
                this.run('is-active');
                return;
            }
            this.status.label.text = 'USB Monitor · ' + (out.trim() || 'unavailable');
            this.icon.set_style(out.trim() === 'active' ? 'color: #39d98a;' : '');
        } catch (e) {
            console.error(e);
        }
    }

    disable() {
        this.button?.destroy();
        this.button = null;
    }
}
