"""Relay: junta dois PCs pelo ID. Não consegue ler a sessão (cifrada ponta a ponta)."""
import asyncio, socket, threading
waiting = {}

async def pipe(r, w):
    try:
        while data := await r.read(65536):
            w.write(data); await w.drain()
    except OSError:
        pass
    w.close()

async def handle(r, w):
    try:
        role, pid = (await asyncio.wait_for(r.readline(), 10)).decode().split()
    except Exception:
        return w.close()
    if role == "H":
        old = waiting.pop(pid, None)
        if old: old[1].close()
        waiting[pid] = (r, w)
    elif pid in waiting:
        hr, hw = waiting.pop(pid)
        await asyncio.gather(pipe(r, hw), pipe(hr, w))
    else:
        w.close()

def answer_discovery(port=5800):
    """Responde a 'quem e o servidor?' na rede local (UDP 5801)."""
    def run():
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); u.bind(("", 5801))
        except OSError:
            return
        while True:
            try:
                data, addr = u.recvfrom(64)
                if data == b"RFORGE?": u.sendto(b"RFORGE!%d" % port, addr)
            except OSError:
                pass
    threading.Thread(target=run, daemon=True).start()

async def main(port=5800):
    answer_discovery(port)
    async with await asyncio.start_server(handle, "0.0.0.0", port) as s:
        print("Relay na porta", port); await s.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
