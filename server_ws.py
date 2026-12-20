"""RemoteForge - relay por WebSocket (para o Render). Junta dois PCs pelo ID.
Nao le nada: a sessao e cifrada de ponta a ponta entre os PCs. Mensagens de texto 'k' = so manter acordado."""
import asyncio, os, time
from aiohttp import web, WSMsgType

waiting = {}                      # ID -> Slot do PC que espera ser controlado
hits = {}                         # IP -> instantes dos ultimos pedidos

class Slot:
    def __init__(self, ws): self.ws, self.peer = ws, None

def too_many(ip):
    now = time.time(); lst = [t for t in hits.get(ip, []) if now - t < 60]; lst.append(now); hits[ip] = lst
    if len(hits) > 5000: hits.clear()
    return len(lst) > 120

async def health(request):
    return web.Response(text="ok")

async def ws_handler(request):
    ws = web.WebSocketResponse(heartbeat=25, max_msg_size=16 * 1024 * 1024)
    await ws.prepare(request)
    ip = (request.headers.get("X-Forwarded-For") or request.remote or "?").split(",")[0].strip()
    if too_many(ip): await ws.close(); return ws
    try:
        msg = await asyncio.wait_for(ws.receive(), 20)
        role, pid = msg.data.split()
        assert msg.type == WSMsgType.TEXT and role in ("H", "C") and pid.isalnum() and len(pid) <= 32
    except Exception:
        await ws.close(); return ws

    if role == "H":
        if len(waiting) > 1000 and pid not in waiting: await ws.close(); return ws
        old = waiting.pop(pid, None)
        if old: await old.ws.close()
        slot = Slot(ws); waiting[pid] = slot
        try:
            async for m in ws:
                if m.type == WSMsgType.BINARY and slot.peer is not None:
                    await slot.peer.send_bytes(m.data)       # texto 'k' (manter acordado) e ignorado
        finally:
            if waiting.get(pid) is slot: del waiting[pid]
            if slot.peer is not None: await slot.peer.close()
        return ws

    slot = waiting.pop(pid, None)                           # cliente: junta-se ao PC que espera
    if slot is None or slot.peer is not None: await ws.close(); return ws
    slot.peer = ws
    try:
        async for m in ws:
            if m.type == WSMsgType.BINARY: await slot.ws.send_bytes(m.data)
    finally:
        await slot.ws.close()
    return ws

def make_app():
    app = web.Application()
    app.add_routes([web.get("/", health), web.get("/health", health), web.get("/ws", ws_handler)])
    return app

if __name__ == "__main__":
    web.run_app(make_app(), host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
