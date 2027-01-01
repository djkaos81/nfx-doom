# SPDX-License-Identifier: GPL-2.0-or-later
"""The clean originals: one stroke of every drum of a real kit, mixed from its microphones to mono.
Big Rusty Drums by Karoryfer Samples (https://github.com/sfzinstruments/karoryfer.big-rusty-drums), CC0 1.0: free for any use, no notice needed; we name it all the same."""
import sys, pathlib, subprocess, numpy as np, scipy.signal as ss
SRC = pathlib.Path("sfzinstruments/karoryfer.big-rusty-drums/Samples"); FS = 48000
def flac(p):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(SRC / p), "-ac", "1", "-ar", str(FS), "-f", "f32le", "-"], capture_output=True, check=True).stdout; return np.frombuffer(r, "<f4").astype(float)
# drum: microphones with their share, high-pass, longest length in seconds with the time of the fade at the end
DRUM = {36: ("Kick", [("kick_24/kick/kick/k_vl11_rr1", 1.), ("kick_24/kick/oh/k_vl11_rr1", .6)], 45, .45, .2),
    38: ("Snare", [("snare_14/center/top/sn_center_vl8_rr1", 1.), ("snare_14/center/btm/sn_center_vl8_rr1", -.5), ("snare_14/center/oh/sn_center_vl8_rr1", .8)], 90, .40, .2),
    40: ("Snare, rim shot", [("snare_14/rimshot/top/sn_rims_vl5_rr1", 1.), ("snare_14/rimshot/btm/sn_rims_vl5_rr1", -.5), ("snare_14/rimshot/oh/sn_rims_vl5_rr1", .8)], 90, .40, .2),
    37: ("Side stick", [("snare_14/sidestick/top/sn_ss_vl3_rr1", 1.), ("snare_14/sidestick/oh/sn_ss_vl3_rr1", .8)], 150, .2, .1),
    42: ("Closed hi-hat", [("hihat_14/tc/cl/ht_tc_vl6_rr1", 1.), ("hihat_14/tc/oh/ht_tc_vl6_rr1", .6)], 300, .25, .12),
    44: ("Pedal hi-hat", [("hihat_14/chik/cl/ht_chik_vl4_rr1", 1.), ("hihat_14/chik/oh/ht_chik_vl4_rr1", .6)], 300, .25, .12),
    46: ("Open hi-hat", [("hihat_14/open/cl/ht_open_vl5_rr1", 1.), ("hihat_14/open/oh/ht_open_vl5_rr1", .6)], 300, .9, .5),
    45: ("Low tom", [("tom_18/center/cl/t18_vl6_rr1", 1.), ("tom_18/center/oh/t18_vl6_rr1", .6)], 40, .7, .4),
    47: ("Middle tom", [("tom_15/center/cl/t15_vl5_rr1", 1.), ("tom_15/center/oh/t15_vl5_rr1", .6)], 50, .6, .35),
    50: ("High tom", [("tom_14/center/cl/t14_vl4_rr1", 1.), ("tom_14/center/oh/t14_vl4_rr1", .6)], 60, .55, .3),
    49: ("Crash", [("crash_17/cr/cl/cr_vl4_rr1", 1.), ("crash_17/cr/oh/cr_vl4_rr1", .8)], 200, 1.8, 1.1),
    51: ("Ride", [("ride_22/rd/cl/rd_vl7_rr1", 1.), ("ride_22/rd/oh/rd_vl7_rr1", .6)], 200, 1.2, .8),
    53: ("Ride bell", [("ride_22/bl/cl/rd_bl_vl3_rr1", 1.), ("ride_22/bl/oh/rd_bl_vl3_rr1", .6)], 200, 1.2, .8)}
# tone control as in any studio mix of a kit: (Hz, dB), straight lines on a logarithmic scale; the ringing of the shells and of the room out, the stick in
EQ = {36: [(45, -9), (70, -2), (95, 2), (150, 0), (350, -7), (700, -4), (2500, 9), (6000, 11), (16000, 6)], 38: [(150, 3), (500, -3), (900, 0), (3000, 4), (9000, 5)], 40: [(150, 4), (500, -4), (900, 0), (3000, 4), (9000, 6)], 37: [(200, -3), (4000, 2)],
    42: [(300, -24), (700, -14), (2000, -4), (6000, 2)], 44: [(300, -24), (700, -12), (2000, -3), (6000, 2)], 46: [(300, -24), (900, -12), (2500, -3), (7000, 4), (16000, 6)], 45: [(200, 0), (400, -4), (900, 0), (2500, 7), (6000, 12)], 47: [(300, 0), (500, -4), (900, 0), (2500, 8), (6000, 14)], 50: [(300, 0), (500, -3), (900, 0), (2500, 8), (6000, 14)],
    49: [(300, -30), (640, -16), (1300, -6), (4000, 3), (12000, 5)], 51: [(300, -30), (900, -12), (2000, -3), (4000, 1)], 53: [(300, -30), (900, -8), (2500, 0)]}
def tone(x, pts):
    """smooth, minimum phase: nothing sounds before the stroke"""
    N = 1 << 17; f = np.fft.rfftfreq(N, 1 / FS); d = np.interp(np.log(f + 1), np.log([a for a, _ in pts]), [b for _, b in pts]); c = np.fft.irfft(d / 20 * np.log(10)); w = np.zeros(N); w[0] = 1; w[1:N // 2] = 2; w[N // 2] = 1; return np.fft.irfft(np.fft.rfft(x, N) * np.exp(np.fft.rfft(c * w)))[:len(x)]
def tame(x, top, fc=1700):
    """the deep part of a stroke rounded off softly at a height (two voices reach no further); a drummer's engineer would call it tape"""
    low = ss.sosfiltfilt(ss.butter(4, fc, fs=FS, output="sos"), x); return x - low + top * np.tanh(low / top)
def load(k):
    name, mics, hp, T, fade = DRUM[k]; X = [flac(p + ".flac") for p, _ in mics]; n = min(map(len, X)); a = X[0][:n]; y = np.zeros(n)
    for x, (_, g) in zip(X, mics):                                             # every microphone hears the stroke at another time: put them on the same moment
        q = x[:n]; L = 1200; c = ss.correlate(q[:FS // 3], a[:FS // 3], "full", "fft"); m = FS // 3 - 1; lag = int(np.argmax(np.abs(c[m - 48:m + L]))) - 48; q = np.roll(q, -lag); s = np.sign(c[m + lag]); y += abs(g) * s * q / np.abs(q).max()
    y = ss.sosfilt(ss.butter(2, hp, "hp", fs=FS, output="sos"), tone(y, EQ[k])); on = int(np.argmax(np.abs(y) > .04 * np.abs(y).max())); y = y[max(0, on - 24):][:int(T * FS)]
    if k == 49:                                                                                          # the crash of this room dies faster than one in a mix: its loudness follows a line drawn by hand
        e = np.sqrt(ss.lfilter(*ss.butter(1, 25, fs=FS), y ** 2).clip(1e-12)); t = np.arange(len(y)) / FS; want = np.interp(t, [0, .02, .3, .8, 1.8], [0, 0, -8, -17, -34]); y = y * np.minimum(e.max() * 10 ** (want / 20) / e, 12) * .3 / np.abs(y).max()
    f = min(len(y), int(fade * FS)); w = np.ones(len(y)); w[-f:] = .5 + .5 * np.cos(np.linspace(0, np.pi, f)); return y * w / np.abs(y).max()
if __name__ == "__main__":
    E = [30, 80, 160, 320, 640, 1250, 2500, 5000, 10000, 20000]
    for k in DRUM:
        x = load(k); e = np.sqrt(ss.lfilter(np.ones(480) / 480, 1, x ** 2)); pk = int(e.argmax()); t = [next((round((i) / 48) for i in range(pk, len(e)) if e[i] < e.max() * q), None) for q in (.3, .1, .03)]; F = np.abs(np.fft.rfft(x)) ** 2; f = np.fft.rfftfreq(len(x), 1 / FS); b = np.array([F[(f >= a) & (f < c)].sum() for a, c in zip(E, E[1:])]); print(k, DRUM[k][0].ljust(16), "ms to -10/-20/-30 dB", t, "bands", (10 * np.log10(b / b.max() + 1e-9)).round().astype(int), "peak", round(float(np.argmax(np.abs(x)) / 48), 1), "crest", round(float(np.abs(x).max() / e.max()), 1))
