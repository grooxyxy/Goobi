"""Local stdio to Raut Android MCP. Python 3.9+, no third-party dependencies."""
import getpass
import http.client
import json
import os
from pathlib import Path
import re
import sys
import tempfile

PAIR = Path.home() / '.raut3d' / 'session'


def send(body, token):
    if not re.fullmatch(r'[A-Za-z0-9_-]{20}', token):
        raise ValueError('Token sesi Raut tidak valid')
    conn = http.client.HTTPConnection('127.0.0.1', 8765, timeout=18)
    try:
        conn.request('POST', '/mcp', body, {
            'Content-Type': 'application/json',
            'Accept': 'application/json, text/event-stream',
            'Authorization': 'Bearer ' + token,
        })
        response = conn.getresponse()
        if response.status == 202:
            return None
        if response.status != 200:
            raise ValueError(f'Raut HTTP {response.status}. Periksa sesi dan USB.')
        return json.loads(response.read(1048576))
    finally:
        conn.close()


def pair():
    secret = getpass.getpass('Token sesi dari panel MCP Raut: ').strip()
    reply = send(b'{"jsonrpc":"2.0","id":1,"method":"ping"}', secret)
    if not reply or reply.get('result') != {}:
        raise ValueError('Raut belum siap')
    PAIR.parent.mkdir(mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=PAIR.parent, delete=False, mode='w') as f:
        f.write(secret)
    os.replace(f.name, PAIR)
    print('Raut tersambung. Tutup panel MCP di HP untuk mengizinkan perubahan.')


def serve():
    for line in sys.stdin.buffer:
        req = None
        try:
            req = json.loads(line)
            if not isinstance(req, dict) or len(line.strip()) > 65536:
                raise ValueError('Pesan harus berupa objek JSON, maksimal 64 KiB')
            token = os.getenv('RAUT_TOKEN') or PAIR.read_text(encoding='ascii').strip()
            reply = send(line.strip(), token)
            if 'id' not in req or reply is None:
                continue
        except (OSError, ValueError, http.client.HTTPException):
            if isinstance(req, dict) and 'id' not in req:
                continue
            reply = {'jsonrpc': '2.0', 'id': req.get('id') if isinstance(req, dict) else None,
                     'error': {'code': -32001, 'message': 'Cek USB, MCP, ukuran pesan dan bridge.py --pair. Cek scene sebelum mencoba lagi.'}}
        print(json.dumps(reply, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    try:
        if sys.argv[1:] == ['--pair']:
            pair()
        elif sys.argv[1:] == ['--forget']:
            PAIR.unlink(missing_ok=True)
        elif not sys.argv[1:]:
            serve()
        else:
            sys.exit('bridge.py [--pair | --forget]')
    except (OSError, ValueError, http.client.HTTPException, EOFError) as exc:
        sys.exit(f'Koneksi gagal: {exc}')
