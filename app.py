import io, json, random, secrets, sys, threading, time, tkinter as tk
from pathlib import Path
from tkinter import messagebox
import mss
from PIL import Image, ImageTk
from pynput import keyboard, mouse
import net

if sys.platform == "win32":
    import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(2)

CFG = Path.home() / ".remoteforge.json"
def load():
    try: c = json.loads(CFG.read_text())
    except Exception: c = {}
    c.setdefault("id", str(random.SystemRandom().randrange(10**8, 10**9)))
    c.setdefault("server", "127.0.0.1:5800")
    if c.get("unattended") is not True or not c.get("key"):
        c["unattended"], c["key"] = False, ""      # OFF por defeito
    return c
def save(): CFG.write_text(json.dumps(cfg))

cfg = load(); save()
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
    global active
    fails = 0
    while True:
        try:
            s = net.dial(cfg["server"], "H", cfg["id"])
            keys = [net.derive(code, cfg["id"])]
            if cfg["unattended"]: keys.append(bytes.fromhex(cfg["key"]))
            ch = net.Channel(s, keys, True)
            try: ch.recv()                          # falha se a password estiver errada
            except Exception:
                fails += 1; ch.close(); time.sleep(min(2 ** fails, 300)); continue
            fails = 0
            permanent = ch.index == 1 and cfg["unattended"]
            if permanent or (ch.index == 0 and ask_accept()):
                ch.send(b"OK"); active = ch
                root.after(0, refresh); session(ch)
                active = None; root.after(0, refresh)
            else: ch.close()
        except Exception:
            time.sleep(3)

def connect():
    pid, pw, kind = rid.get().replace(" ", ""), rpw.get(), mode.get()
    if len(pid) != 9 or not pw: return messagebox.showerror("RemoteForge", "Indica o ID (9 dígitos) e a password.")
    win = tk.Toplevel(root); win.title(f"RemoteForge - {pid}"); win.geometry("960x560")
    view = tk.Label(win, bg="black", text="A ligar...", fg="white"); view.pack(fill="both", expand=True)
    st = {"frame": None, "ch": None, "size": (1, 1), "closed": False, "error": None}
    server = cfg["server"]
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

def refresh():
    door.config(text="Porta ABERTA: a password permanente entra sem aceitação" if cfg["unattended"]
                else "Porta FECHADA: cada ligação precisa da tua aceitação",
                bg="#c2470a" if cfg["unattended"] else "#2447d5")
    toggle.config(text="Desativar" if cfg["unattended"] else "Ativar",
                  state="disabled" if active else "normal")
    cut.config(state="normal" if active else "disabled")

def toggle_unattended():
    if active: return
    if cfg["unattended"]: cfg.update(unattended=False, key="")
    elif len(perm.get()) < 12: return messagebox.showerror("RemoteForge", "Mínimo 12 caracteres.")
    else: cfg.update(unattended=True, key=net.derive(perm.get(), cfg["id"]).hex())
    perm.delete(0, "end"); save(); refresh()
    messagebox.showinfo("RemoteForge", "Guardado. Aplica-se depois de reiniciares a app.")

root = tk.Tk(); root.title("RemoteForge"); root.resizable(False, False)
door = tk.Label(root, fg="white", pady=8, padx=12); door.pack(fill="x")
box = tk.Frame(root, padx=20, pady=10); box.pack()
def label(t): tk.Label(box, text=t).pack(anchor="w", pady=(8, 0))
def entry(**kw):
    e = tk.Entry(box, width=40, **kw); e.pack(); return e
label(f"O teu ID: {cfg['id']}    Código de sessão: {code}")
label("Servidor (IP:porta, reinicia após mudar)"); srv = entry(); srv.insert(0, cfg["server"])
tk.Button(box, text="Guardar servidor", command=lambda: (cfg.update(server=srv.get().strip()), save())).pack()
label("ID remoto"); rid = entry()
label("Password ou código"); rpw = entry(show="*")
mode = tk.IntVar(value=0)
tk.Radiobutton(box, text="Código de sessão (pede aceitação)", variable=mode, value=0).pack(anchor="w")
tk.Radiobutton(box, text="Password permanente (não assistido)", variable=mode, value=1).pack(anchor="w")
tk.Button(box, text="Ligar", command=connect).pack(fill="x")
label("Acesso não assistido: password permanente"); perm = entry(show="*")
toggle = tk.Button(box, command=toggle_unattended); toggle.pack()
cut = tk.Button(box, text="Desligar quem me controla", command=lambda: active and active.close()); cut.pack(pady=8)
refresh()
threading.Thread(target=host_loop, daemon=True).start()
root.mainloop()
