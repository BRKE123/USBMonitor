#!/usr/bin/python3
"""Send one GNOME virtual display over the local ADB reverse tunnel."""
import re
import socket
import struct
import subprocess

WIDTH, HEIGHT = 1280, 800
FPS = 30
BITRATE = 6000  # kbit/s
PORT = 27186
SERVICE = "org.gnome.Mutter.ScreenCast"


def headers(data):
    """Extract SPS and PPS from an Annex B access unit with 3/4 byte start codes."""
    units = re.split(rb"\x00\x00\x00?\x01", data)
    try:
        return [b"\0\0\0\1" + next(u for u in units if u and u[0] & 31 == t)
                for t in (7, 8)]
    except StopIteration:
        return None


def send_packet(client, data):
    client.sendall(struct.pack("!I", len(data)) + data)


def pipeline_spec(node_id):
    # Only raw frames may be dropped. Encoded frames depend on previous frames.
    return (
        f"pipewiresrc path={int(node_id)} ! "
        f"video/x-raw,width={WIDTH},height={HEIGHT} ! "
        "queue max-size-buffers=1 leaky=downstream ! videorate drop-only=true ! "
        f"video/x-raw,framerate={FPS}/1 ! videoconvert ! video/x-raw,format=I420 ! "
        f"x264enc tune=zerolatency speed-preset=ultrafast bitrate={BITRATE} "
        f"key-int-max={FPS} bframes=0 byte-stream=true ! "
        "video/x-h264,profile=baseline,stream-format=byte-stream,alignment=au ! "
        "appsink name=output emit-signals=true sync=false max-buffers=2 drop=false"
    )


def stream_desktop(client):
    import dbus
    import gi
    from dbus.mainloop.glib import DBusGMainLoop
    gi.require_version("Gst", "1.0")
    from gi.repository import Gst, GLib

    Gst.init(None)
    DBusGMainLoop(set_as_default=True)
    loop = GLib.MainLoop()
    pipeline = None
    initialized = False

    def on_sample(sink):
        nonlocal initialized
        sample = sink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.ERROR
        buf = sample.get_buffer()
        data = buf.extract_dup(0, buf.get_size())
        try:
            if not initialized:
                config = headers(data)
                if not config:
                    return Gst.FlowReturn.OK
                for packet in config:
                    send_packet(client, packet)
                initialized = True
                print("Sending H.264 video. Press Ctrl+C to stop.")
            send_packet(client, data)
        except OSError as exc:
            print("Tablet disconnected:", exc)
            GLib.idle_add(loop.quit)
            return Gst.FlowReturn.ERROR
        return Gst.FlowReturn.OK

    def on_message(bus, message):
        if message.type == Gst.MessageType.ERROR:
            print("GStreamer error:", *message.parse_error())
            loop.quit()
        elif message.type == Gst.MessageType.EOS:
            loop.quit()

    def ready(node_id):
        nonlocal pipeline
        try:
            pipeline = Gst.parse_launch(pipeline_spec(node_id))
            pipeline.get_by_name("output").connect("new-sample", on_sample)
            bus = pipeline.get_bus()
            bus.add_signal_watch()
            bus.connect("message", on_message)
            pipeline.set_state(Gst.State.PLAYING)
        except Exception as exc:
            print("Unable to start the pipeline:", exc)
            loop.quit()

    bus = dbus.SessionBus()
    manager = dbus.Interface(bus.get_object(SERVICE, "/org/gnome/Mutter/ScreenCast"), SERVICE)
    path = manager.CreateSession(dbus.Dictionary({}, signature="sv"))
    session = dbus.Interface(bus.get_object(SERVICE, path), SERVICE + ".Session")
    try:
        path = session.RecordVirtual(dbus.Dictionary({"cursor-mode": dbus.UInt32(1)}, signature="sv"))
        stream = dbus.Interface(bus.get_object(SERVICE, path), SERVICE + ".Stream")
        stream.connect_to_signal("PipeWireStreamAdded", ready)
        session.Start()
        loop.run()
    finally:
        if pipeline is not None:
            pipeline.set_state(Gst.State.NULL)
        try:
            session.Stop()
        except dbus.DBusException:
            pass


def main():
    with socket.socket() as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", PORT))
        server.listen(1)
        server.settimeout(30)
        print("Opening USB Monitor V2 on Android…")
        subprocess.run(["adb", "shell", "am", "start", "-S", "-n",
                        "com.brke.usbmonitoravc/.MainActivity"], check=True)
        client, _ = server.accept()
    with client:
        client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        client.settimeout(5)
        try:
            stream_desktop(client)
        except KeyboardInterrupt:
            pass
        finally:
            try:
                send_packet(client, b"")
            except OSError:
                pass


if __name__ == "__main__":
    main()
