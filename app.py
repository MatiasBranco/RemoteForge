import io, json, random, secrets, sys, threading, time, tkinter as tk
from pathlib import Path
from tkinter import messagebox
import mss
from PIL import Image, ImageTk
from pynput import keyboard, mouse
import asyncio
import net, server

if sys.platform == "win32":
    import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(2)

CFG = Path.home() / ".remoteforge.json"
def load():
    try: c = json.loads(CFG.read_text())
    except Exception: c = {}
    c.setdefault("id", str(random.SystemRandom().randrange(10**8, 10**9)))
    c.setdefault("server", "auto")
    if c.get("unattended") is not True or not c.get("key"):
        c["unattended"], c["key"] = False, ""      # OFF por defeito
    return c
def save(): CFG.write_text(json.dumps(cfg))

cfg = load(); save()

relay_on = False
def resolve_server():
    """Servidor manual, ou automatico: procura na rede; se nao houver, este PC passa a ser o servidor."""
    global relay_on
    s = cfg["server"].strip()
    if s not in ("", "auto", "127.0.0.1:5800"): return s
    found = net.discover()
    if found: return found
    if not relay_on:
        relay_on = True
        threading.Thread(target=lambda: asyncio.run(server.main()), daemon=True).start()
    return "127.0.0.1:5800"
SERVER = resolve_server()
code = secrets.token_hex(4)
MAX = 24 * 3600
KEYS = {"Return":"enter","BackSpace":"backspace","Tab":"tab","Escape":"esc","space":"space",
 "Delete":"delete","Left":"left","Right":"right","Up":"up","Down":"down","Home":"home","End":"end",
 "Prior":"page_up","Next":"page_down","Shift_L":"shift","Shift_R":"shift_r","Control_L":"ctrl",
 "Control_R":"ctrl_r","Alt_L":"alt","ISO_Level3_Shift":"alt_gr","Win_L":"cmd","Caps_Lock":"caps_lock",
 **{f"F{i}": f"f{i}" for i in range(1, 13)}}

def ask_accept():
    done, answer = threading.Event(), [False]
    def show():
        w = tk.Toplevel(root); w.title("Pedido de ligação"); w.attributes("-topmost", True)
        def end(ok):
            if not done.is_set(): answer[0] = ok; done.set(); w.destroy()
        tk.Label(w, text="Alguém quer controlar este PC.", padx=30, pady=15).pack()
        tk.Button(w, text="Aceitar", command=lambda: end(True)).pack(side="left", expand=True, pady=10)
        tk.Button(w, text="Recusar", command=lambda: end(False)).pack(side="left", expand=True)
        w.protocol("WM_DELETE_WINDOW", lambda: end(False))
        w.after(30000, lambda: end(False))
    root.after(0, show); done.wait()
    return answer[0]

active = None
def session(ch):
    """Lado controlado: envia o ecrã e aplica rato/teclado."""
    m, kb, stop, held = mouse.Controller(), keyboard.Controller(), threading.Event(), set()
    def screen():
        try:
            with mss.mss() as sct:
                mon, start = sct.monitors[1], time.time()
                while not stop.is_set() and time.time() - start < MAX:
                    shot = sct.grab(mon)
                    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                    img.thumbnail((1600, 900))
                    buf = io.BytesIO(); img.save(buf, "JPEG", quality=60)
                    ch.send(buf.getvalue()); time.sleep(0.08)
        except OSError: pass
        ch.close()
    threading.Thread(target=screen, daemon=True).start()
    with mss.mss() as sct: mon = sct.monitors[1]
    try:
        while True:
            e = json.loads(ch.recv())
            if "x" in e:
                m.position = (mon["left"] + int(e["x"] * mon["width"]), mon["top"] + int(e["y"] * mon["height"]))
            if e["t"] == "button":
                (m.press if e["down"] else m.release)(getattr(mouse.Button, e["b"]))
            elif e["t"] == "wheel": m.scroll(0, e["d"])
            elif e["t"] == "key":
                name = e["k"]
                k = getattr(keyboard.Key, KEYS[name]) if name in KEYS else (name if len(name) == 1 else e["c"])
                if k:
                    try:
                        (kb.press if e["down"] else kb.release)(k)
                        (held.add if e["down"] else held.discard)(k)
                    except Exception: pass
    except Exception: pass
    finally:
        stop.set()
        for k in held: kb.release(k)
        ch.close()

def host_loop():
    global active, SERVER
    fails = 0
    while True:
        try:
            s = net.dial(SERVER, "H", cfg["id"])
            keys = [net.derive(code, cfg["id"]),
                    bytes.fromhex(cfg["key"]) if cfg["unattended"] else secrets.token_bytes(32),
                    net.derive(cfg["id"], cfg["id"])]      # 2 = so com o ID (o dono aceita)
            ch = net.Channel(s, keys, True)
            try: ch.recv()                          # falha se a password estiver errada
            except Exception:
                fails += 1; ch.close(); time.sleep(min(2 ** fails, 300)); continue
            fails = 0
            permanent = ch.index == 1 and cfg["unattended"]
            if permanent or (ch.index in (0, 2) and ask_accept()):
                ch.send(b"OK"); active = ch
                root.after(0, refresh); session(ch)
                active = None; root.after(0, refresh)
            else: ch.close()
        except Exception:
            time.sleep(3); SERVER = resolve_server()

def connect():
    pid, pw, kind = rid.get().replace(" ", ""), rpw.get(), mode.get()
    if len(pid) != 9 or not pid.isdigit(): return messagebox.showerror("RemoteForge", "Indica o ID (9 dígitos).")
    if kind == 1 and not pw: return messagebox.showerror("RemoteForge", "Indica a password permanente.")
    if kind == 0 and not pw: kind, pw = 2, pid          # so ID, como no AnyDesk
    win = tk.Toplevel(root); win.title(f"RemoteForge - {pid}"); win.geometry("960x560")
    view = tk.Label(win, bg="black", text="A ligar...", fg="white"); view.pack(fill="both", expand=True)
    st = {"frame": None, "ch": None, "size": (1, 1), "closed": False, "error": None}
    server = SERVER
    def run():
        try:
            ch = net.Channel(net.dial(server, "C", pid), (kind, net.derive(pw, pid)), False)
            st["ch"] = ch
            if st["closed"]: return ch.close()
            ch.send(b"HELLO")
            if ch.recv() != b"OK": raise ConnectionError
            while True: st["frame"] = ch.recv()
        except Exception:
            st["error"] = "Ligação terminada ou recusada."
    def draw():
        if not win.winfo_exists(): return
        data, st["frame"] = st["frame"], None
        if data:
            img = Image.open(io.BytesIO(data))
            img.thumbnail((max(view.winfo_width(), 100), max(view.winfo_height(), 100)))
            st["size"] = img.size; view.img = ImageTk.PhotoImage(img); view.config(image=view.img)
        if st["error"]: view.config(image="", text=st["error"])
        win.after(40, draw)
    def put(**e):
        if st["ch"] and not st["error"]:
            try: st["ch"].send(json.dumps(e).encode())
            except OSError: pass
    def pos(ev):
        w, h = st["size"]
        x = (ev.x - (view.winfo_width() - w) / 2) / w
        y = (ev.y - (view.winfo_height() - h) / 2) / h
        return {"x": min(max(x, 0), 1), "y": min(max(y, 0), 1)}
    view.bind("<Motion>", lambda e: put(t="move", **pos(e)))
    for n, b in ((1, "left"), (2, "middle"), (3, "right")):
        view.bind(f"<ButtonPress-{n}>", lambda e, b=b: put(t="button", b=b, down=True, **pos(e)))
        view.bind(f"<ButtonRelease-{n}>", lambda e, b=b: put(t="button", b=b, down=False, **pos(e)))
    view.bind("<MouseWheel>", lambda e: put(t="wheel", d=1 if e.delta > 0 else -1))
    def key(e, down):
        put(t="key", k=e.keysym, c=e.char, down=down); return "break"
    win.bind("<KeyPress>", lambda e: key(e, True)); win.bind("<KeyRelease>", lambda e: key(e, False))
    def close():
        st["closed"] = True
        if st["ch"]: st["ch"].close()
        win.destroy()
    win.protocol("WM_DELETE_WINDOW", close)
    threading.Thread(target=run, daemon=True).start(); draw(); win.focus_set()

BG, CARD, INK, MUTE, BLUE, EMBER = "#0f1a30", "#1b2946", "#eef3ff", "#9fb0d0", "#3b62f0", "#d9580f"
F = "Segoe UI"

def refresh():
    on = cfg["unattended"]; color = EMBER if on else BLUE
    for w in (side, *side.winfo_children()):
        if w is not toggle and w is not perm: w.config(bg=color)
    door.delete("all")
    door.create_rectangle(30, 10, 130, 170, outline=INK, width=4)
    if on:
        door.create_polygon(34, 14, 92, 34, 92, 188, 34, 166, fill=INK, outline="")
        door.create_oval(76, 105, 84, 113, fill=color, outline="")
    else:
        door.create_rectangle(34, 14, 126, 166, fill=INK, outline="")
        door.create_oval(106, 88, 116, 98, fill=color, outline="")
    state.config(text="Porta aberta" if on else "Porta fechada")
    hint.config(text="A password permanente entra sem aceitação" if on else "Só entra quem tu aceitares")
    toggle.config(text="Fechar a porta" if on else "Abrir a porta", state="disabled" if active else "normal")
    if active: cut.pack(fill="x", pady=6)
    else: cut.pack_forget()

def toggle_unattended():
    if active: return
    if cfg["unattended"]: cfg.update(unattended=False, key="")
    elif len(perm.get()) < 12: return messagebox.showerror("RemoteForge", "Escreve uma password com 12 ou mais caracteres.")
    else:
        cfg.update(unattended=True, key=net.derive(perm.get(), cfg["id"]).hex())
        messagebox.showinfo("RemoteForge", "Reinicia a app para a password começar a funcionar.")
    perm.delete(0, "end"); save(); refresh()

def text(parent, t, size=11, color=INK, bold=False, **kw):
    w = tk.Label(parent, text=t, bg=parent["bg"], fg=color, font=(F, size, "bold" if bold else "normal"), **kw)
    w.pack(anchor="w"); return w
def field(parent, **kw):
    e = tk.Entry(parent, font=(F, 14), bg=CARD, fg=INK, insertbackground=INK, relief="flat", **kw)
    e.pack(fill="x", ipady=7, pady=(2, 10)); return e
def button(parent, t, cmd, bg=BLUE):
    return tk.Button(parent, text=t, command=cmd, font=(F, 11, "bold"), bg=bg, fg=INK,
                     activebackground=INK, activeforeground=BG, relief="flat", cursor="hand2", pady=6)

root = tk.Tk(); root.title("RemoteForge"); root.configure(bg=BG); root.resizable(False, False)
side = tk.Frame(root, padx=26, pady=20, width=320); side.pack(side="left", fill="y")
state = text(side, "", 22, bold=True)
hint = text(side, "", 10, wraplength=270, justify="left")
door = tk.Canvas(side, width=160, height=195, highlightthickness=0); door.pack(pady=8)
text(side, "O teu ID", 10)
text(side, f"{cfg['id'][:3]} {cfg['id'][3:6]} {cfg['id'][6:]}", 28, bold=True)
text(side, f"Código de sessão: {code}", 12)
text(side, "Password permanente", 10)
perm = field(side, show="•", width=24)
toggle = button(side, "", toggle_unattended, BG); toggle.pack(fill="x")

main = tk.Frame(root, bg=BG, padx=34, pady=24); main.pack(side="left", fill="both")
text(main, "Ligar a outro PC", 22, bold=True)
text(main, "ID remoto", color=MUTE); rid = field(main, width=28)
text(main, "Código ou password (deixa vazio para ligar só com o ID)", color=MUTE); rpw = field(main, show="•")
mode = tk.IntVar(value=0)
for value, t in ((0, "Só ID ou código de sessão (o outro aceita)"), (1, "Password permanente")):
    tk.Radiobutton(main, text=t, variable=mode, value=value, bg=BG, fg=INK, selectcolor=CARD,
                   activebackground=BG, activeforeground=INK, font=(F, 10)).pack(anchor="w")
button(main, "Ligar", connect).pack(fill="x", pady=12)
cut = button(main, "Desligar quem me controla", lambda: active and active.close(), EMBER)
text(main, "Servidor (auto = encontra sozinho)", color=MUTE); srv = field(main); srv.insert(0, cfg["server"])
button(main, "Guardar servidor", lambda: (cfg.update(server=srv.get().strip()), save(),
       messagebox.showinfo("RemoteForge", "Guardado. Reinicia a app.")), CARD).pack(anchor="e")
refresh()
threading.Thread(target=host_loop, daemon=True).start()
root.mainloop()
