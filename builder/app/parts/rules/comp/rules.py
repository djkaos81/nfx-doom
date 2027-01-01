# SPDX-License-Identifier: GPL-2.0-or-later
"""rules.py: tables of the rules that do not belong to one map: states of the monsters and weapons, sounds, sines.  Written for this project; the numbers (tics, strength, speed) are those a player of the original knows. GPL-2.0-or-later
python3 comp/rules.py build/   writes rules.inc (names) and rules.s (tables)"""
import math, sys
ACT = ['none', 'look', 'chase', 'face', 'gun', 'guns', 'claw', 'bite', 'scream', 'fall', 'pain', 'burst', 'xscream', 'boss', 'bossdead']
# kind: hp, chance of pain, step (units a thought), half width, height, melee, missile, sound of sight, pain, death
SND = 'none pistol shotgun punch saw chaingun noammo sight_man sight_shot sight_imp sight_demon sight_boss pain pain_player die_man die_shot die_imp die_demon die_boss die_player gib claw bite fire_throw fire_hit barrel door_open door_close lift_start lift_stop switch pickup weapon_up power oof noway stone_move act_man act_imp act_demon tele exit secret launch'.split()
# number of each sound in the sound driver's list (A4): 255 none
FX = 'DSPISTOL DSSHOTGN DSPOPAIN DSPLPAIN DSITEMUP DSDOROPN DSDORCLS DSPODTH1 DSBGDTH1 DSPOSIT1 DSBGSIT1 DSFIRSHT DSFIRXPL DSCLAW DSBAREXP DSWPNUP DSPSTART DSPSTOP DSSWTCHN DSOOF DSNOWAY DSPLDETH DSPUNCH DSGETPOW DSPODTH2 DSPODTH3 DSPOSIT2 DSPOSIT3 DSBGSIT2 DSBGDTH2 DSSLOP DSPOSACT DSBGACT DSSWTCHX'.split()
FXOF = dict(pistol='DSPISTOL', shotgun='DSSHOTGN', punch='DSPUNCH', saw='DSPUNCH', chaingun='DSPISTOL', sight_man='DSPOSIT1', sight_shot='DSPOSIT2', sight_imp='DSBGSIT1', sight_demon='DSBGSIT2', sight_boss='DSBGSIT2', pain='DSPOPAIN', pain_player='DSPLPAIN', die_man='DSPODTH1', die_shot='DSPODTH2', die_imp='DSBGDTH1', die_demon='DSBGDTH2', die_boss='DSBGDTH2', die_player='DSPLDETH', gib='DSSLOP', claw='DSCLAW', bite='DSCLAW', fire_throw='DSFIRSHT', fire_hit='DSFIRXPL', barrel='DSBAREXP', door_open='DSDOROPN', door_close='DSDORCLS', lift_start='DSPSTART', lift_stop='DSPSTOP', switch='DSSWTCHN', pickup='DSITEMUP', weapon_up='DSWPNUP', power='DSGETPOW', oof='DSOOF', noway='DSNOWAY', stone_move='DSPSTART', act_man='DSPOSACT', act_imp='DSBGACT', act_demon='DSPOSACT', exit='DSSWTCHX', secret='DSGETPOW', tele='DSTELEPT' if 'DSTELEPT' in FX else 'DSGETPOW', launch='DSRLAUNC' if 'DSRLAUNC' in FX else 'DSSHOTGN')
S, N = [], {}
def seq(name, L, then):
    """L: (frame, tics, action)"""
    N[name] = len(S)
    for i, (f, t, a) in enumerate(L): S.append([f, t, ACT.index(a), None, name, i])
    for i in range(len(L)): S[N[name] + i][3] = N[name] + i + 1
    S[-1][3] = then if then is not None else 0
F = lambda c: ord(c) - 65
S.append([0, 255, 0, 0, 'null', 0])
def monster(n, run, atk, pain, die, xdie=None):
    seq(n + '_run', [(F(c), run, 'chase') for c in 'AABBCCDD'], None); S[-1][3] = N[n + '_run']
    seq(n + '_atk', atk, N[n + '_run']); seq(n + '_pain', pain, N[n + '_run']); seq(n + '_die', die, 0); S[-1][3] = 0
    if xdie: seq(n + '_xdie', xdie, 0)
    else: N[n + '_xdie'] = N[n + '_die']
P = lambda s, t, acts={}, last=255: [(F(c), t[i] if isinstance(t, list) else t, acts.get(i, 'none')) if i < len(s) - 1 else (F(c), last, acts.get(i, 'none')) for i, c in enumerate(s)]
X = P('MNOPQRSTU', 5, {1: 'xscream', 2: 'fall'})
monster('zom', 4, [(F('E'), 10, 'face'), (F('F'), 8, 'gun'), (F('E'), 8, 'none')], [(F('G'), 3, 'none'), (F('G'), 3, 'pain')], P('HIJKL', 5, {1: 'scream', 2: 'fall'}), X)
monster('ser', 3, [(F('E'), 10, 'face'), (F('F'), 10, 'guns'), (F('E'), 10, 'none')], [(F('G'), 3, 'none'), (F('G'), 3, 'pain')], P('HIJKL', 5, {1: 'scream', 2: 'fall'}), X)
monster('imp', 3, [(F('E'), 8, 'face'), (F('F'), 8, 'face'), (F('G'), 6, 'claw')], [(F('H'), 2, 'none'), (F('H'), 2, 'pain')], P('IJKLM', [8, 8, 6, 6], {1: 'scream', 3: 'fall'}), P('NOPQRSTU', 5, {1: 'xscream', 3: 'fall'}))
monster('dem', 2, [(F('E'), 8, 'face'), (F('F'), 8, 'face'), (F('G'), 8, 'bite')], [(F('H'), 2, 'none'), (F('H'), 2, 'pain')], P('IJKLMN', [8, 8, 4, 4, 4], {1: 'scream', 3: 'fall'}))
monster('bar', 3, [(F('E'), 8, 'face'), (F('F'), 8, 'face'), (F('G'), 8, 'boss')], [(F('H'), 2, 'none'), (F('H'), 2, 'pain')], P('IJKLMNO', 8, {1: 'scream', 3: 'fall', 6: 'bossdead'}))
seq('bexp', [(0, 5, 'none'), (1, 5, 'scream'), (2, 5, 'burst'), (3, 10, 'none'), (4, 10, 'none'), (5, 255, 'none')], 0)
#        type: kind number, name, hp, pain, step, radius, tall(2u), melee, missile, see, pain, die, sound of walking, drops
KIND = {3004: (1, 'zom', 20, 200, 8, 20, 28, 0, 1, 'sight_man', 'die_man', 'act_man', 2007), 9: (2, 'ser', 30, 170, 8, 20, 28, 0, 1, 'sight_shot', 'die_shot', 'act_man', 2001), 3001: (3, 'imp', 60, 200, 8, 20, 28, 1, 1, 'sight_imp', 'die_imp', 'act_imp', 0),
        3002: (4, 'dem', 150, 180, 10, 30, 28, 1, 0, 'sight_demon', 'die_demon', 'act_demon', 0), 58: (5, 'dem', 150, 180, 10, 30, 28, 1, 0, 'sight_demon', 'die_demon', 'act_demon', 0), 3003: (6, 'bar', 250, 50, 8, 24, 32, 1, 1, 'sight_boss', 'die_boss', 'none', 0), 2035: (7, 'brl', 20, 0, 0, 10, 21, 0, 0, 'none', 'barrel', 'none', 0)}
# things that lie about: number = kind; what they give is decided in pick (game.s)
ITEM = {t: 32 + i for i, t in enumerate([2007, 2008, 2048, 2049, 2010, 2046, 2011, 2012, 2014, 2015, 2018, 2019, 2001, 2002, 2003, 2005, 5, 6, 13, 40, 39, 38, 8, 2013, 2023, 2025, 2024, 2022, 2026, 2045])}
DECO = {t: 64 + i for i, t in enumerate([10, 12, 15, 24, 35, 48, 2028, 34, 41, 42, 43, 44, 45, 46, 47, 54, 55, 56, 57, 30, 31, 32, 33, 36, 37, 25, 26, 27, 28, 29, 49, 50, 51, 52, 53, 59, 60, 61, 62, 63, 18, 19, 20, 21, 22, 23, 70])}
SOLIDDECO = {35: 16, 48: 16, 2028: 16, 30: 16, 31: 16, 32: 16, 33: 16, 36: 16, 37: 16, 41: 16, 42: 16, 43: 16, 44: 16, 45: 16, 46: 16, 47: 16, 54: 32, 55: 16, 56: 16, 57: 16, 25: 16, 26: 16, 27: 16, 28: 16, 29: 16, 49: 16, 50: 16, 51: 16, 52: 16, 53: 16, 70: 16}
# weapons: states (frame, tics, action 0 none 1 shoot 2 again?), flash tics
W = {'fist': [(1, 4, 0), (2, 4, 1), (3, 5, 0), (2, 4, 0), (1, 5, 2)], 'pistol': [(0, 2, 0), (1, 8, 1), (2, 4, 0), (1, 5, 2)], 'shotgun': [(0, 1, 0), (0, 9, 1), (1, 5, 0), (2, 5, 0), (3, 4, 0), (2, 5, 0), (1, 5, 0), (0, 3, 0), (0, 7, 2)], 'chaingun': [(0, 4, 1), (1, 4, 1), (1, 1, 2)], 'launcher': [(1, 8, 0), (1, 12, 1), (0, 1, 2)], 'saw': [(0, 4, 1), (1, 4, 1), (1, 1, 2)]}
WORDER = ['fist', 'pistol', 'shotgun', 'chaingun', 'launcher', 'pistol', 'pistol', 'saw']
def write(out):
    a = ['; made by comp/rules.py']; [a.append(f'S_{k} = {v}') for k, v in N.items()]; [a.append(f'SFX_{k} = {i}') for i, k in enumerate(SND)]; [a.append(f'IT_{t} = {k}') for t, k in ITEM.items()]; open(out + '/rules.inc', 'w').write('\n'.join(a) + '\n'); t = ['; made by comp/rules.py', '.segment "GAME"']
    def tab(n, v, w=0): t.append(f'.export {n}'); v = list(v); t.append(f'{n}:'); [t.append(' .byte ' + ','.join(str(int(q) & 255) for q in v[i:i+16])) for i in range(0, len(v), 16)]
    assert len(S) < 256; tab('st_frame', [s[0] for s in S]); tab('st_tic', [s[1] for s in S]); tab('st_act', [s[2] for s in S]); tab('st_next', [s[3] for s in S])
    K = {0: ('zom', 0, 0, 0, 0, 0, 0, 0, 'none', 'none', 'none', 0)}; [K.__setitem__(v[0], v[1:]) for v in KIND.values()]; r = range(8); n = lambda i, s: N.get(K[i][0] + s, N['bexp'] if K[i][0] == 'brl' else 0)
    for nm, s in (('k_run', '_run'), ('k_atk', '_atk'), ('k_pain', '_pain'), ('k_die', '_die'), ('k_xdie', '_xdie')): tab(nm, [n(i, s) for i in r])
    for nm, j in (('k_hp', 1), ('k_chance', 2), ('k_rad', 4), ('k_tall', 5), ('k_melee', 6), ('k_shoots', 7)): tab(nm, [K[i][j] for i in r])
    open(out + '/hp.inc', 'w').write('; made by comp/rules.py\nhpq: .byte ' + ','.join(str(K[i][1]) for i in r) + '\nqws_frame: .byte ' + ','.join(str(q_[0]) for w in WORDER for q_ in W[w] + [(0, 255, 0)]) + '\n')
    tab('k_step', [K[i][3] * 8 for i in r]); tab('k_diag', [round(K[i][3] * 8 * .7071) for i in r]); tab('k_see', [SND.index(K[i][8]) for i in r]); tab('k_dsnd', [SND.index(K[i][9]) for i in r]); tab('k_asnd', [SND.index(K[i][10]) for i in r]); tab('k_drop', [ITEM.get(K[i][11], 0) for i in r])
    q = [math.sin((i + .5) * math.pi / 512) for i in range(256)]; tab('sinq', [round(255 * v) for v in q])
    for nm, a_ in (('fwd', 1087),): tab(nm + 'l', [round(a_ * v) & 255 for v in q]); tab(nm + 'h', [round(a_ * v) >> 8 for v in q])
    tab('atn', [round(math.atan((i + .5) / 256) * 128 / math.pi) for i in range(256)])
    tab('sfxno', [FX.index(FXOF[k]) if k in FXOF else 255 for k in SND])
    x, R = 0xACE1, []          # our own row of chance: every value once, order from a shift register
    while len(R) < 256:
        for _ in range(9): x = x >> 1 ^ (0xB400 if x & 1 else 0)
        if x & 255 not in R: R.append(x & 255)
    tab('rndtab', R); f, WS = [], []
    for w in WORDER: WS.append(len(f)); f += [(a_, b, c, w) for a_, b, c in W[w]] + [(0, 255, 0, w)]
    tab('w_first', WS); tab('ws_frame', [q_[0] for q_ in f]); tab('ws_tic', [q_[1] for q_ in f]); tab('ws_act', [q_[2] for q_ in f]); open(out + '/rules.s', 'w').write('\n'.join(t) + '\n')
if __name__ == '__main__': write(sys.argv[1])
