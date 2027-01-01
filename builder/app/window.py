# SPDX-License-Identifier: GPL-2.0-or-later
"""The window: choose the file, choose the place, press Build."""
import os, queue, threading, tkinter as tk
from tkinter import filedialog, ttk
def show(core):
    r = tk.Tk(); r.title(core.NAME); r.minsize(600, 500); q = queue.Queue(); now = [None]; home = os.path.expanduser('~'); wad, out, state = tk.StringVar(), tk.StringVar(value=os.path.join(home, core.SAVE)), tk.StringVar(value='Choose your DOOM1.WAD (shareware, version 1.9).')
    f = ttk.Frame(r, padding=16); f.pack(fill='both', expand=True); f.columnconfigure(1, weight=1); f.rowconfigure(6, weight=1)
    ttk.Label(f, text='Makes an NES cartridge file from your own copy of the game. Everything stays on this computer.', wraplength=560).grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 12))
    box = tk.Frame(f, background='#fff3cd', highlightbackground='#b58900', highlightthickness=1); box.grid(row=5, column=0, columnspan=3, sticky='ew', pady=(12, 0)); tk.Label(box, text='Warning, before you play: ' + core.WARNING, background='#fff3cd', foreground='#000000', wraplength=540, justify='left', padx=10, pady=8).pack(anchor='w')
    def pick():
        n = filedialog.askopenfilename(parent=r, title='Your DOOM1.WAD', filetypes=[('WAD or zip', '*.wad *.WAD *.zip *.ZIP'), ('All files', '*')])
        if n: wad.set(n); out.set(os.path.join(os.path.dirname(n), core.SAVE)); check()
    def place():
        n = filedialog.asksaveasfilename(parent=r, title='Save the cartridge as', initialfile=os.path.basename(out.get()), initialdir=os.path.dirname(out.get()), defaultextension='.nes', filetypes=[('NES cartridge', '*.nes *.NES')])
        if n: out.set(n)
    def check():
        try: core.read_wad(wad.get()); state.set('This is the right file. Press Build.'); return True
        except core.Trouble as e: state.set(str(e)); return False
    widgets = []
    for i, (t, v, c) in enumerate((('Your file', wad, pick), ('Save as', out, place))): ttk.Label(f, text=t).grid(row=1 + i, column=0, sticky='w', pady=4); e = ttk.Entry(f, textvariable=v); e.grid(row=1 + i, column=1, sticky='ew', padx=8); b = ttk.Button(f, text='Choose…', command=c); b.grid(row=1 + i, column=2); widgets += [e, b]
    bar = ttk.Progressbar(f, maximum=1); bar.grid(row=3, column=0, columnspan=2, sticky='ew', pady=12, padx=(0, 8)); go = ttk.Button(f, text='Build'); go.grid(row=3, column=2); ttk.Label(f, textvariable=state, wraplength=560).grid(row=4, column=0, columnspan=3, sticky='w'); log = tk.Text(f, height=10, state='disabled', wrap='word', relief='flat'); log.grid(row=6, column=0, columnspan=3, sticky='nsew', pady=(12, 0))
    def write(t): log.configure(state='normal'); log.insert('end', t + '\n'); log.see('end'); log.configure(state='disabled')
    def build():
        if now[0]: now[0].stop(); state.set('Stopping…'); return
        if not check(): return
        log.configure(state='normal'); log.delete('1.0', 'end'); log.configure(state='disabled'); b = now[0] = core.Build(wad.get(), os.path.abspath(out.get()), lambda t: q.put(('say', t)), lambda v: q.put(('step', v))); go.configure(text='Stop'); [w.configure(state='disabled') for w in widgets]; state.set('Building. This takes two to ten minutes.')
        def work():
            try: q.put(('end', 'Done. The cartridge file is saved.' if b.run() else 'Saved, but it differs from the tested one: see below.'))
            except core.Stopped: q.put(('end', 'Stopped. Nothing was saved.'))
            except core.Trouble as e: q.put(('say', str(e))); q.put(('end', 'It did not work: see below.'))
            except Exception as e: q.put(('say', repr(e))); q.put(('end', 'It did not work: see below.'))
        threading.Thread(target=work, daemon=True).start()
    def look():
        while not q.empty():
            k, v = q.get()
            if k == 'say': write(v)
            elif k == 'step': bar['value'] = v
            else: state.set(v); now[0] = None; go.configure(text='Build'); [w.configure(state='normal') for w in widgets]; bar['value'] = bar['value'] if v[0] == 'D' else 0
        r.after(100, look)
    def close():
        if now[0]: now[0].stop()
        r.after(300 if now[0] else 0, r.destroy)
    go.configure(command=build); r.protocol('WM_DELETE_WINDOW', close); r.app = dict(wad=wad, out=out, state=state, go=go); look(); core.on_window and core.on_window(r); r.mainloop()
