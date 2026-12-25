"""Signal helpers for build_sounds.py and check_renders.py. Mono float64 arrays at SR unless said otherwise."""
import subprocess

import numpy as np
from scipy import ndimage, signal

SR = 44100


def ffmpeg(args, data=None):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin" if data is None else "-loglevel", *([] if data is None else ["error"]), *args], input=data, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-1500:])
    return r


def decode(path, rate=SR, channels=1):
    """Any audio file to floats. More than one channel comes back as (frames, channels)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-f", "f32le", "-ac", str(channels), "-ar", str(rate), "-"], capture_output=True)
    if r.returncode:
        raise RuntimeError(f"{path}: {r.stderr.decode('utf-8', 'replace')[-800:]}")
    x = np.frombuffer(r.stdout, dtype="<f4").astype(np.float64)
    return x if channels == 1 else x.reshape(-1, channels)


def encode_mp3(x, path, kbps, rate_in=SR, rate_out=None):
    """Mono MP3 without tags, so the same input always gives the same file."""
    args = ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(rate_in), "-ac", "1", "-i", "-", "-map_metadata", "-1", "-id3v2_version", "0", "-fflags", "+bitexact", "-flags:a", "+bitexact"]
    if rate_out and rate_out != rate_in:
        args += ["-ar", str(rate_out)]
    args += ["-c:a", "libmp3lame", "-compression_level", "0", "-b:a", f"{kbps}k", str(path)]
    r = subprocess.run(args, input=np.asarray(x, dtype="<f4").tobytes(), capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace"))


# ---------- filters ----------

def highpass(x, hz, order=2, sr=SR):
    return signal.sosfiltfilt(signal.butter(order, hz, "highpass", fs=sr, output="sos"), x)


def lowpass(x, hz, order=2, sr=SR):
    return signal.sosfiltfilt(signal.butter(order, hz, "lowpass", fs=sr, output="sos"), x) if hz < sr / 2 * 0.98 else x


def peaking(x, hz, db, q=1.0, sr=SR):
    """Bell filter (RBJ cookbook), run both ways, so `db` is reached with half the gain per pass."""
    a = 10 ** (db / 80)
    w = 2 * np.pi * hz / sr
    al = np.sin(w) / (2 * q)
    b, c = [1 + al * a, -2 * np.cos(w), 1 - al * a], [1 + al / a, -2 * np.cos(w), 1 - al / a]
    return signal.filtfilt(np.array(b) / c[0], np.array(c) / c[0], x)


def k_weight(x, sr=SR):
    """The two filters of ITU-R BS.1770 for any sample rate."""
    f0, g, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k = np.tan(np.pi * f0 / sr)
    vh = 10 ** (g / 20)
    vb = vh ** 0.4996667741545416
    a0 = 1 + k / q + k * k
    y = signal.lfilter([(vh + vb * k / q + k * k) / a0, 2 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0], [1, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0], x, axis=0)
    f0, q = 38.13547087602444, 0.5003270373238773
    k = np.tan(np.pi * f0 / sr)
    a0 = 1 + k / q + k * k
    return signal.lfilter([1, -2, 1], [1, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0], y, axis=0)


# ---------- loudness ----------

def loudness_track(x, window=0.4, hop=0.1, sr=SR):
    """Loudness (LUFS, ungated) in sliding windows. Mono input counts as one channel, like ffmpeg does."""
    y = k_weight(x, sr)
    p = y * y if y.ndim == 1 else (y * y).sum(axis=1)
    n, h = int(window * sr), int(hop * sr)
    c = np.concatenate([[0], np.cumsum(p)])
    if len(p) < n:
        return np.array([-0.691 + 10 * np.log10(max(c[-1] / n, 1e-12))])
    at = np.arange(0, len(p) - n + 1, h)
    return -0.691 + 10 * np.log10(np.maximum((c[at + n] - c[at]) / n, 1e-12))


def integrated(x, sr=SR):
    """Gated integrated loudness, BS.1770."""
    m = loudness_track(x, sr=sr)
    m = m[m > -70]
    if not len(m):
        return -70.0
    mean = lambda v: 10 * np.log10(np.mean(10 ** (v / 10)))
    m = m[m > mean(m) - 10]
    return float(mean(m))


def loudest(x, sr=SR):
    """Loudest 0.4 s: how loud a short sound is. Shorter sounds are measured as if followed by silence."""
    n = int(0.4 * sr)
    return float(loudness_track(np.concatenate([x, np.zeros(n)]), hop=0.02, sr=sr).max())


def gain(x, db):
    return x * 10 ** (db / 20)


def peak_db(x):
    return float(20 * np.log10(max(np.abs(x).max(), 1e-9)))


# ---------- shaping ----------

def fade(x, a=0.003, b=0.03, sr=SR):
    x = x.copy()
    n, m = min(int(a * sr), len(x) // 2), min(int(b * sr), len(x) // 2)
    if n:
        x[:n] *= 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))
    if m:
        x[-m:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, m))
    return x


def envelope(x, ms=10, sr=SR):
    return np.sqrt(np.maximum(ndimage.uniform_filter1d(x * x, max(1, int(ms / 1000 * sr)), mode="nearest"), 0))


def steady(x, window=1.5, amount=0.8, limit=9, sr=SR):
    """Ride the level slowly so a recording has no loud or quiet stretches. `amount` 1 = perfectly even."""
    e = 20 * np.log10(envelope(x, window * 1000, sr) + 1e-7)
    target = np.median(e)
    move = np.clip((target - e) * amount, -limit, limit)
    n = int(window * sr * 0.6)
    move = signal.fftconvolve(np.pad(move, n, "edge"), np.hanning(2 * n + 1) / np.hanning(2 * n + 1).sum(), "same")[n:-n]
    return x * 10 ** (move / 20)


def tame(x, over=9, window=0.02, sr=SR):
    """Pull single short events that stick out by more than `over` dB back down."""
    e = 20 * np.log10(envelope(x, window * 1000, sr) + 1e-7)
    base = signal.medfilt(e[:: int(0.02 * sr)], 101)
    base = np.interp(np.arange(len(x)), np.arange(len(base)) * int(0.02 * sr), base)
    cut = np.minimum(0, -(e - base - over))
    n = int(0.03 * sr)
    cut = -signal.fftconvolve(np.pad(-cut, n, "edge"), np.hanning(2 * n + 1) / np.hanning(2 * n + 1).sum(), "same")[n:-n]
    return x * 10 ** (cut / 20)


def limit(x, crest=12, window=0.8, reach=0.002, sr=SR):
    """Hold single samples to `crest` dB over the level around them: a leaf on the capsule, a grain of grit. Looks ahead
    by `reach`, so the turn-down has no corner of its own."""
    room = np.sqrt(ndimage.percentile_filter(envelope(x, 25, sr)[:: int(0.025 * sr)] ** 2, 50, size=max(3, int(window / 0.025))))
    return under(x, np.interp(np.arange(len(x)), np.arange(len(room)) * int(0.025 * sr), room) * 10 ** (crest / 20), reach, sr)


def under(x, ceiling, reach=0.002, sr=SR):
    """No sample louder than `ceiling` (linear, one number or one per sample)."""
    n = int(reach * sr)
    g = ndimage.minimum_filter1d(np.minimum(1, ceiling / (np.abs(x) + 1e-9)), 2 * n + 1, mode="nearest")
    w = np.hanning(2 * n + 3)[1:-1]
    return x * ndimage.convolve1d(g, w / w.sum(), mode="nearest")


def denoise(x, floor_db=-18, over=1.6, quiet=0.2, sr=SR):
    """Gentle spectral gate: the noise is estimated from the quietest frames, and what is near it is turned down."""
    f, t, z = signal.stft(x, sr, nperseg=1024, noverlap=768)
    mag = np.abs(z)
    order = np.argsort(mag.sum(axis=0))
    noise = np.median(mag[:, order[: max(4, int(len(order) * quiet))]], axis=1, keepdims=True)
    g = np.clip((mag - over * noise) / (mag + 1e-9), 10 ** (floor_db / 20), 1)
    g = signal.convolve2d(g, np.ones((3, 5)) / 15, "same", "symm")
    return signal.istft(z * g, sr, nperseg=1024, noverlap=768)[1][: len(x)]


def onset(x, window=1.2, sr=SR):
    """The first sample over a tenth of the peak of the first `window` seconds. bank.ts measures the same way."""
    head = np.abs(x[: int(window * sr)])
    return float(np.argmax(head >= head.max() * 0.1) / sr) if head.max() > 1e-4 else 0.0
