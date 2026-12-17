"""Relay: junta dois PCs pelo ID. Não consegue ler a sessão (cifrada ponta a ponta)."""
import asyncio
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

async def main(port=5800):
    async with await asyncio.start_server(handle, "0.0.0.0", port) as s:
        print("Relay na porta", port); await s.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
