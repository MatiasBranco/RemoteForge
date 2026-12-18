"""Ligação cifrada: SPAKE2 (a password nunca viaja) + ChaCha20-Poly1305."""
import hashlib, socket, struct, threading
from spake2 import SPAKE2_A, SPAKE2_B
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

def derive(password, pid):
    return hashlib.scrypt(password.encode(), salt=pid.encode(), n=2**14, r=8, p=1)

def discover(timeout=1.5):
    """Procura o servidor na rede local. Devolve 'IP:porta' ou None."""
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1); u.settimeout(timeout)
    try:
        u.sendto(b"RFORGE?", ("255.255.255.255", 5801))
        data, addr = u.recvfrom(64)
        if data.startswith(b"RFORGE!"): return f"{addr[0]}:{int(data[7:])}"
    except (OSError, ValueError):
        pass
    finally:
        u.close()

def dial(server, role, pid):
    host, _, port = server.partition(":")
    s = socket.create_connection((host, int(port or 5800)), timeout=10)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    s.settimeout(None)
    s.sendall(f"{role} {pid}\n".encode())
    return s

def _read(s, n):
    buf = bytearray()
    while len(buf) < n:
        part = s.recv(n - len(buf))
        if not part: raise ConnectionError("ligação fechada")
        buf += part
    return bytes(buf)

def send_raw(s, data):
    s.sendall(struct.pack(">I", len(data)) + data)

def recv_raw(s, limit=10_000_000):
    n = struct.unpack(">I", _read(s, 4))[0]
    if n > limit: raise ConnectionError("mensagem demasiado grande")
    return _read(s, n)

class Channel:
    def __init__(self, s, secrets, is_host, first=None):
        """secrets: lista de chaves possíveis (host) ou uma (cliente)."""
        self.s, self.lock, self.out, self.inn = s, threading.Lock(), 0, 0
        cls = SPAKE2_B if is_host else SPAKE2_A
        if is_host:
            first = recv_raw(s, 200)          # índice (1 byte) + mensagem SPAKE2
            index, peer = first[0], first[1:]
            p = cls(secrets[index]); send_raw(s, p.start())
            self.index = index
        else:
            index, secret = secrets
            p = cls(secret); send_raw(s, bytes([index]) + p.start())
            peer = recv_raw(s, 200)
        key = p.finish(peer)
        k = lambda tag: ChaCha20Poly1305(hashlib.sha256(key + tag).digest())
        self.tx, self.rx = (k(b"h"), k(b"c")) if is_host else (k(b"c"), k(b"h"))

    def send(self, data):
        with self.lock:
            send_raw(self.s, self.tx.encrypt(self.out.to_bytes(12, "big"), data, None))
            self.out += 1

    def recv(self):
        data = self.rx.decrypt(self.inn.to_bytes(12, "big"), recv_raw(self.s), None)
        self.inn += 1
        return data

    def close(self):
        try: self.s.shutdown(socket.SHUT_RDWR)
        except OSError: pass
        self.s.close()
