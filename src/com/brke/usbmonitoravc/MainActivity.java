package com.brke.usbmonitoravc;

import android.app.Activity;
import android.media.MediaCodec;
import android.media.MediaFormat;
import android.os.Bundle;
import android.util.Log;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.view.WindowManager;
import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.ByteBuffer;

public class MainActivity extends Activity implements SurfaceHolder.Callback {
    private static final String TAG = "YogaAVC";
    private static final String MIME = "video/avc";
    private volatile Socket link;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        SurfaceView view = new SurfaceView(this);
        view.setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY |
            View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION |
            View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE |
            View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
        view.getHolder().addCallback(this);
        setContentView(view);
    }

    @Override public void surfaceChanged(SurfaceHolder h, int format, int width, int height) {}

    @Override public void surfaceDestroyed(SurfaceHolder h) {
        Socket s = link;
        if (s != null) {
            try { s.close(); } catch (IOException ignored) {}
        }
    }

    @Override public void surfaceCreated(final SurfaceHolder holder) {
        final Socket socket = new Socket();
        link = socket;
        new Thread(new Runnable() {
            public void run() { receive(holder, socket); }
        }, "USBMonitor").start();
    }

    private MediaCodec createDecoder() throws IOException {
        try {
            return MediaCodec.createByCodecName("OMX.Intel.hw_vd.h264");
        } catch (IOException | IllegalArgumentException e) {
            return MediaCodec.createDecoderByType(MIME);
        }
    }

    private void receive(SurfaceHolder holder, Socket socket) {
        MediaCodec decoder = null;
        try (Socket s = socket) {
            s.connect(new InetSocketAddress("127.0.0.1", 27186), 5000);
            DataInputStream input = new DataInputStream(new BufferedInputStream(s.getInputStream()));
            MediaFormat format = MediaFormat.createVideoFormat(MIME, 1280, 800);
            // AVC codec-specific data comes first, SPS followed by PPS.
            for (int i = 0; i < 2; i++) {
                int size = input.readInt();
                if (size <= 0 || size > 65536) throw new IOException("Invalid AVC header");
                byte[] header = new byte[size];
                input.readFully(header);
                format.setByteBuffer("csd-" + i, ByteBuffer.wrap(header));
            }
            decoder = createDecoder();
            decoder.configure(format, holder.getSurface(), null, 0);
            decoder.start();
            Log.i(TAG, "Decoder started: " + decoder.getName());
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            byte[] frame = new byte[2097152];
            long start = System.nanoTime();
            int frames = 0;
            while (!s.isClosed()) {
                int output = decoder.dequeueOutputBuffer(info, 3000);
                if (output >= 0) {
                    decoder.releaseOutputBuffer(output, true);
                    frames++;
                    long now = System.nanoTime();
                    if (now - start >= 3000000000L) {
                        Log.i(TAG, "Decoder FPS " + frames * 1e9 / (now - start));
                        start = now;
                        frames = 0;
                    }
                }
                if (input.available() == 0) continue;
                int slot = decoder.dequeueInputBuffer(0);
                if (slot < 0) continue;
                int size = input.readInt();
                if (size == 0) break;
                ByteBuffer buffer = decoder.getInputBuffer(slot);
                buffer.clear();
                if (size < 0 || size > frame.length || size > buffer.remaining())
                    throw new IOException("Invalid frame size " + size);
                input.readFully(frame, 0, size);
                buffer.put(frame, 0, size);
                decoder.queueInputBuffer(slot, 0, size, System.nanoTime() / 1000, 0);
            }
        } catch (Exception e) {
            Log.e(TAG, "Playback failed", e);
        } finally {
            if (decoder != null) decoder.release();
        }
    }
}
