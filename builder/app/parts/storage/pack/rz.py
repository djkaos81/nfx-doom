"""rz: the project's bit-packed LZ.  pack(bytes, furthest distance) and unpack(bytes, size).  SPDX-License-Identifier: GPL-2.0-or-later"""
import ctypes, os, subprocess, tempfile
_h = os.path.dirname(os.path.abspath(__file__)); _s = os.path.join(_h, 'rz.c')
def _lib():
    o = os.path.join(os.environ.get('M20_TMP', tempfile.gettempdir()), 'rz_%d_%d.so' % (os.getuid(), int(os.path.getmtime(_s))))
    if not os.path.exists(o): t = '%s.%d' % (o, os.getpid()); subprocess.run(['gcc', '-O2', '-shared', '-fPIC', '-o', t, _s], check=True); os.replace(t, o)
    return ctypes.CDLL(o)
_L = _lib()
def pack(b, far=32640):
    """b: 1 to 65,535 bytes"""
    b = bytes(b); assert 0 < len(b) < 65536; d = ctypes.create_string_buffer(len(b) * 9 // 8 + 64); n = _L.rz_pack(b, len(b), d, far); r = d.raw[:n]; assert unpack(r, len(b)) == b; return r
def unpack(p, size):
    d = ctypes.create_string_buffer(size + 1024); n = _L.rz_unpack(bytes(p) + bytes(8), d, None); assert n == size, (n, size); return d.raw[:n]
