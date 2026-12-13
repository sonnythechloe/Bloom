#!/usr/bin/env python3
"""Bloom bridge
Arduino USB Serial  ->  WebSocket(:8765)  +  웹페이지 서빙(:8000)  + QR 코드

설치:  pip install pyserial websockets qrcode pillow
실행:  python bridge.py                 (아두이노 포트 자동 탐색)
       python bridge.py --port COM3     (직접 지정)
스마트폰은 PC와 같은 Wi-Fi(또는 PC 핫스팟)에 연결 후 QR 스캔.
"""
import argparse, asyncio, functools, http.server, json, os, socket, threading, time
import serial, serial.tools.list_ports, websockets
from pathlib import Path
from urllib.request import Request, urlopen
from datetime import datetime, timezone
from queue import Queue, Empty, Full


ap = argparse.ArgumentParser()
ap.add_argument("--port", help="시리얼 포트 (생략하면 자동 탐색)")
ap.add_argument("--baud", type=int, default=9600)
ap.add_argument("--ws", type=int, default=8765)
ap.add_argument("--http", type=int, default=8000)
ap.add_argument("--page", help="GitHub Pages HTTPS URL for QR")
ap.add_argument("--list", action="store_true", help="연결된 시리얼 포트 목록 출력")
args = ap.parse_args()
if args.list:
    for p in serial.tools.list_ports.comports():
        print(p.device, "-", p.description)
    raise SystemExit

PROJECT = Path(__file__).resolve().parent.parent
ROOT = str(PROJECT / 'docs')
PRIVATE = Path.home() / '.bloom_cloud.json'
CLOUD = json.loads(PRIVATE.read_text()) if PRIVATE.exists() else None
updates = Queue(maxsize=1)
commands = Queue(maxsize=1)
serial_online = threading.Event()

def put_latest(q, value):
    try: q.put_nowait(value)
    except Full:
        try: q.get_nowait()
        except Empty: pass
        try: q.put_nowait(value)
        except Full: pass

def cloud_api(path, method='GET', body=None, prefer=None):
    headers = {'apikey': CLOUD['secret'], 'Content-Type':'application/json'}
    if prefer: headers['Prefer'] = prefer
    req = Request(CLOUD['url']+'/rest/v1/'+path, headers=headers, method=method,
                  data=None if body is None else json.dumps(body, allow_nan=False).encode())
    with urlopen(req, timeout=4) as r:
        data=r.read()
        return json.loads(data) if data else None

def publish_thread():
    while True:
        data=updates.get()
        try:
            if time.time()*1000-data['timestamp'] > 5000: continue
            cloud_api('lumen_state?on_conflict=id','POST',{'id':1,'payload':data},
                      'resolution=merge-duplicates,return=minimal')
            print('[cloud] Supabase sensor update OK')
        except Exception as e:
            print('[cloud] publish failed:',e);time.sleep(.6)

def command_thread():
    seen=None
    started=time.time()
    while True:
        try:
            rows=cloud_api('lumen_command?id=eq.1&select=request_id,desired_on,requested_at')
            if rows:
                row=rows[0]; rid=row['request_id']
                stamp=datetime.fromisoformat(row['requested_at'].replace('Z','+00:00')).timestamp()
                if rid!=seen:
                    seen=rid
                    if stamp>=started and 0<=time.time()-stamp<10 and serial_online.is_set():
                        put_latest(commands,(row['desired_on'],stamp))
        except Exception as e: print('[cloud] command poll failed:',e)
        time.sleep(.4)

clients, latest = set(), None

def find_port():
    for p in serial.tools.list_ports.comports():
        tag = f"{p.description} {p.manufacturer} {p.device}".lower()
        if any(k in tag for k in ("arduino", "ch340", "wch", "usbmodem", "usbserial")):
            return p.device
    return None

def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()

def serial_thread(loop, q):
    while True:
        port = args.port or find_port()
        if not port:
            print("[serial] 아두이노를 찾는 중... (USB 연결 확인)")
            time.sleep(2); continue
        try:
            with serial.Serial(port, args.baud, timeout=.1, write_timeout=1) as ser:
                print(f"[serial] 연결됨: {port}")
                time.sleep(2)  # UNO 자동 리셋 대기
                serial_online.set()
                buf=b''
                while True:
                    try:
                        desired,stamp=commands.get_nowait()
                        if time.time()-stamp<10:
                            ser.write(b'O\n' if desired else b'F\n')
                            print('[tx] LAMP', 'ON' if desired else 'OFF')
                    except Empty: pass
                    buf+=ser.readline()
                    if len(buf)>4096: buf=b'';continue
                    if not buf.endswith(b'\n'): continue
                    line=buf.decode('utf-8','ignore').strip();buf=b'' 
                    if not line.startswith("{"):
                        continue
                    try:
                        d = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    d["timestamp"] = int(time.time() * 1000)
                    print("[rx]", line)
                    loop.call_soon_threadsafe(q.put_nowait, d)
                    if CLOUD: put_latest(updates,d)
        except (serial.SerialException, OSError) as e:
            # 끊기면 데이터가 멈추고, 웹은 NO SENSOR SIGNAL로 표시한다 (가짜 값을 보내지 않음)
            serial_online.clear()
            print(f"[serial] 끊김: {e} — 2초 후 재시도")
            time.sleep(2)

async def handler(ws):
    clients.add(ws)
    try:
        if latest:
            await ws.send(json.dumps(latest))
        await ws.wait_closed()
    finally:
        clients.discard(ws)

async def pump(q):
    global latest
    while True:
        d = await q.get()
        latest = d
        websockets.broadcast(clients, json.dumps(d))

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

def show_qr(url):
    try:
        import qrcode
        qr = qrcode.QRCode(border=1); qr.add_data(url); qr.make()
        qr.print_ascii(invert=True)
        try:
            qrcode.make(url).save(str(PROJECT / "qr.png")); print("[qr] qr.png 저장됨 (전시 안내판 출력용)")
        except Exception:
            pass
    except ImportError:
        print("[qr] pip install qrcode pillow 하면 QR이 표시됩니다.")

async def main():
    loop, q = asyncio.get_running_loop(), asyncio.Queue()
    threading.Thread(target=serial_thread, args=(loop, q), daemon=True).start()
    if CLOUD:
        threading.Thread(target=publish_thread,daemon=True).start()
        threading.Thread(target=command_thread,daemon=True).start()
    else: print('[cloud] Local mode. Run setup_cloud.py to configure Supabase.')
    srv = http.server.ThreadingHTTPServer(("0.0.0.0", args.http), functools.partial(Quiet, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ip = lan_ip(); url = f"http://{ip}:{args.http}/"
    print(f"\n[page] {url}\n[page] 전시용(데모 컨트롤 숨김): {url}?kiosk\n[ws]   ws://{ip}:{args.ws}\n")
    show_qr(args.page or (CLOUD or {}).get("page") or url)
    async with websockets.serve(handler, "0.0.0.0", args.ws):
        await pump(q)

try:
    asyncio.run(main())
except KeyboardInterrupt:
    pass
