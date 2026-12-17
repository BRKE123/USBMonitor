# USB Monitor V2

Turn an Android tablet into a second screen for a GNOME Wayland desktop. Drag a window onto the tablet and control it with your laptop's keyboard and mouse. The Android viewer runs full screen over a USB data cable. It needs no root, browser, Wi-Fi or RDP server.

**Status:** Experimental and view-only. The original setup streamed from Kali Linux with GNOME 51 to a Lenovo Yoga Tablet 2-1050L running Android 5.0.1. This source revision reconstructs that setup and adds a decoder fallback. It has not been tested end to end on a physical tablet. There is no laptop brand requirement.

## How it works

    GNOME virtual monitor → PipeWire → GStreamer x264enc → ADB reverse
                                                           ↓
    Android display      ← SurfaceView ← MediaCodec ← H.264 over TCP

Mutter creates an extended display and embeds the pointer. The laptop encodes H.264 in software. Android first tries the original Intel decoder and requests the device's default AVC decoder if the Intel codec cannot be created. Device firmware, available codecs and performance vary. The viewer does not send touch input or audio.

## Requirements

- A GNOME Wayland user session with Mutter ScreenCast RecordVirtual, PipeWire and GStreamer. Other desktops, Windows and macOS need different host code.
- Android 5.0 (API 21) or later with AVC playback at 1280 × 800, USB debugging enabled and the laptop authorized. Use a trusted device and USB data cable.
- For builds, a JDK with Java 8 source support (JDK 21 recommended), zip and Android SDK Platform 35 with Build Tools 35.0.0.

The local video stream is unencrypted and has no client authentication. The server listens on laptop loopback only and the Android app connects to loopback through ADB. Other local software could access the stream. Use trusted devices, avoid sensitive content, and turn off USB debugging when finished.

## Build and run

Clone into a fresh directory. Keep any previous working copy and signing keys separate.

```bash
git clone https://github.com/BRKE123/USBMonitor.git ~/USBMonitorV2
cd ~/USBMonitorV2
```

Install host packages on Kali or Debian, adjusting names if your release differs.

```bash
sudo apt install adb zip python3-gi python3-dbus gir1.2-gstreamer-1.0 \
  gir1.2-gst-plugins-base-1.0 gstreamer1.0-tools gstreamer1.0-pipewire \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-ugly
```

With the [Android command-line tools](https://developer.android.com/studio#command-tools) and JDK installed, run these commands as your desktop user.

```bash
export ANDROID_HOME="$HOME/Android/Sdk"
export PATH="$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools:$PATH"
sdkmanager "platforms;android-35" "build-tools;35.0.0" "platform-tools"
./build.sh
adb devices
adb install -r USBMonitorV2.apk
./start.sh
```

Connect one authorized device. With multiple devices, set `ANDROID_SERIAL` to the intended tablet. When the virtual monitor appears, open **Settings → Displays**, arrange the screens and drag a window across. Press **Ctrl+C** in the launcher to stop. Run `./start.sh` again after reconnecting.

The build creates a local test signing key in `build/`. Keep this directory private. Android requires the same signing key for in-place updates. A fresh checkout uses a different key, so an existing local APK may reject the update. Preserve your old project and key before switching.

## Adjust video quality

Edit `FPS` and `BITRATE` in `monitor.py` while stopped. The defaults are 30 frames per second and 6000 kbit/s. Try 9000 kbit/s for fine text. Higher settings can increase latency. Keep the resolution at 1280 × 800 and the port at 27186 unless you also update the viewer and launcher.

## Optional GNOME 51 panel menu

Use either the terminal or the panel at a time. The sample service expects the checkout at `~/USBMonitorV2`. Adjust its paths first if necessary. Back up any existing service or extension with the same name before copying.

```bash
mkdir -p ~/.config/systemd/user ~/.local/share/gnome-shell/extensions/usbmonitor@brke
cp panel/usbmonitor.service ~/.config/systemd/user/
cp panel/{extension.js,metadata.json} ~/.local/share/gnome-shell/extensions/usbmonitor@brke/
systemctl --user daemon-reload
```

Log out and back in, then run `gnome-extensions enable usbmonitor@brke`. Use the monitor icon to start, stop or restart streaming. The indicator reports service state. It does not verify playback.

## Diagnostics

- No picture? Check `adb devices`, unlock the tablet and authorize the laptop. Stop other USB Monitor sessions before restarting.
- An old tunnel can leave port 27186 busy. After stopping the original server, remove its mapping with `adb reverse --remove tcp:27186`.
- Check the host with `gst-inspect-1.0 x264enc` and `gst-inspect-1.0 pipewiresrc`. For the panel service run `journalctl --user -u usbmonitor.service -n 40`.
- Check Android with `adb logcat -s YogaAVC:I '*:S'`. Decoder FPS counts frames handed to the display surface. It can drop on a static desktop.
- Run `python3 -m unittest discover -s tests -v` for the stream framing and pipeline checks. These tests do not require an Android device.

When reporting compatibility, include the GNOME version, Android version, device model and decoder name. Remove serial numbers and personal data from logs.
