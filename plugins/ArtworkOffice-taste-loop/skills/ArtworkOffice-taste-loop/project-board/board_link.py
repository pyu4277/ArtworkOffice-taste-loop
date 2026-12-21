#!/usr/bin/env python3
"""현황판 전송 창구 (엔진 1.22.0)

파일로 연 프로젝트 현황판에서 고르신 것(말씀 칸 · 작업 종류 · 하셨는지)을 「전송」 한 번으로 그 프로젝트를 맡은 세션에 전한다.
지금까지는 「복사해 대화창에 붙여 주세요」 였다(사용자 지시 2026-12-21, R214).

  - 세션이 말씀을 받을 때마다 말씀 훅이 ensure 를 부른다. 창구가 없으면 켜고, 다른 세션 것이면 이 세션으로 돌린다.
  - 창구는 이 PC 안(127.0.0.1)에서만 받는다. 켤 때마다 새 열쇠를 만들어 현황판 옆 「<현황판 이름>.board-link.js」 에 적는다.
    이 파일은 저장소에 올리지 않는다(.gitignore 의 *.board-link.js — 없으면 ensure 가 적는다).
  - 현황판은 그 파일을 읽어 「전송」 단추를 보인다. 누르면 번호와 칸 이름(정해진 낱말)만 보낸다.
  - 창구는 그 번호가 현황판 · 말씀 기록에 있는지 보고, 정해진 낱말로 글을 다시 써서 오르카 메시지로 세션에 보낸다.
    현황판에서 온 글이 그대로 세션에 들어가지 않는다. 창구는 아무것도 저장하지 않는다 — 고치는 것은 지금처럼 세션이 한다.

  python board_link.py ensure <00_현황판.json> --terminal <오르카 터미널>   창구를 켜 두거나 이 세션으로 돌린다
  python board_link.py serve <00_현황판.json> --terminal <오르카 터미널> [--minutes 480]
  python board_link.py stop <00_현황판.json>                                창구를 끈다
  python board_link.py --selftest
"""
import hmac
import http.server
import json
import os
import pathlib
import re
import secrets
import shutil
import subprocess
import tempfile
import sys
import threading
import time
import urllib.error
import urllib.request

BINS = {'put': '결과물에', 'keep': '지키기', 'own': '우리끼리', 'side': '따로'}
JOBS = {'base': '백그라운드', 'work': '프로젝트', 'gain': '기능보완', 'grow': '진화'}
DIDS = {'same': '그대로 함', 'other': '다르게 함', 'skip': '안 함'}
DID_SHORT = {'same': '그대로', 'other': '다르게', 'skip': '안 함'}  # build_board.py 「# 행동 < A05.2 = 그대로」 의 낱말
SAYINGS = ('말씀분류', '00_말씀분류.json')
SUFFIX = '.board-link.js'
IGNORE = '*' + SUFFIX
IGNORE_NOTE = '# 현황판 전송 창구(엔진 1.22.0) — 세션이 켤 때마다 새 열쇠를 적는 파일. 레포에 넣지 않는다'
TERMINAL = re.compile(r'term_[0-9A-Za-z-]{4,80}')
MAX_BODY, MAX_MOVES, SENT_KEEP = 8000, 200, 5
SUBJECT = '현황판에서 전송'


class Stop(Exception):
    """사람에게 그대로 보여 줄 막힘."""


def now():
    return time.strftime('%Y-%m-%d %H:%M:%S')


def paths(board):
    """-> (현황판 JSON, 현황판 HTML, 창구 파일). 창구 파일은 HTML 옆에 둔다 — 파일로 연 현황판이 같은 폴더의 글을 읽을 수 있게."""
    board = pathlib.Path(board).resolve()
    d = json.loads(board.read_bytes().decode('utf-8-sig'))
    if not isinstance(d.get('out'), str) or not d['out'].lower().endswith(('.html', '.htm')):
        raise Stop(f'현황판 HTML 자리(out)가 없습니다 — {board.name}')
    page = (board.parent / d['out']).resolve()
    return board, page, page.with_name(page.stem + SUFFIX)


def repo_of(path):
    return next((p for p in pathlib.Path(path).resolve().parents if (p / '.git').exists()), None)


def read_link(link):
    """창구 파일 -> 적힌 것(dict). 없거나 깨졌으면 None"""
    try:
        m = re.search(r'window\.BOARD_LINK\s*=\s*(\{.*\})\s*;', pathlib.Path(link).read_text(encoding='utf-8'), re.S)
        info = json.loads(m[1]) if m else None
    except (OSError, ValueError):
        return None
    return info if isinstance(info, dict) and isinstance(info.get('port'), int) and isinstance(info.get('key'), str) else None


def write_link(link, info):
    link = pathlib.Path(link)
    tmp = link.with_name(link.name + f'.{os.getpid()}.tmp')
    tmp.write_text('// 현황판 전송 창구 — 이 PC 안에서만 씁니다. 켤 때마다 열쇠가 바뀝니다. 저장소에 올리지 않습니다(.gitignore 의 '
                   + IGNORE + ').\nwindow.BOARD_LINK = ' + json.dumps(info, ensure_ascii=True) + ';\n', encoding='utf-8')
    os.replace(tmp, link)


def ignored(link):
    """창구 파일이 git 에 올라가지 않는가. 레포 밖이면 True. git 으로 확인하지 못하면 Stop"""
    repo = repo_of(link)
    if repo is None:
        return True
    try:
        r = subprocess.run(['git', '-C', str(repo), 'check-ignore', '-q', '--', pathlib.Path(link).resolve().relative_to(repo).as_posix()],
                           capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Stop(f'열쇠 파일이 레포에 올라가지 않는지 git 으로 확인하지 못했습니다 — {exc}')
    if r.returncode == 128 and b'not a git repository' in r.stderr:
        return True  # .git 표시만 있고 저장소가 아닌 곳 — git 으로 올라갈 수 없다
    if r.returncode not in (0, 1):
        raise Stop('열쇠 파일이 레포에 올라가지 않는지 git 으로 확인하지 못했습니다 — ' + r.stderr.decode('utf-8', 'replace').strip()[-200:])
    return r.returncode == 0


def make_ignored(link):
    """창구 파일이 레포에 올라가지 않게 한다(처음 한 번 .gitignore 에 적는다) -> 이번에 적었으면 True"""
    if ignored(link):
        return False
    ignore = repo_of(link) / '.gitignore'
    old = ignore.read_bytes().decode('utf-8-sig') if ignore.is_file() else ''
    ignore.write_text(old + ('' if not old or old.endswith('\n') else '\n') + IGNORE_NOTE + '\n' + IGNORE + '\n', encoding='utf-8')
    if not ignored(link):
        raise Stop(f'.gitignore 에 {IGNORE} 를 적었는데도 열쇠 파일이 무시되지 않습니다 — 그 위의 규칙을 봅니다')
    return True


def lines_of(board, moves):
    """현황판이 보낸 것 -> [(번호, 갈래, 값, 이름)]. 현황판 · 말씀 기록에 있는 번호와 정해진 칸만 받는다(아니면 ValueError)"""
    if not isinstance(moves, list) or not 0 < len(moves) <= MAX_MOVES:
        raise ValueError(f'고르신 것이 없거나 너무 많습니다(1 ~ {MAX_MOVES})')
    d = json.loads(pathlib.Path(board).read_bytes().decode('utf-8-sig'))
    acts = {f'{s["id"]}.{i}' for s in d.get('steps') or [] if s.get('kind') == 'act' for i in range(1, len(s.get('acts') or []) + 1)}
    book = pathlib.Path(board).parent.joinpath(*SAYINGS)
    pieces = {p.get('n') for p in json.loads(book.read_bytes().decode('utf-8-sig')).get('pieces') or []} if book.is_file() else set()
    out, seen = [], set()
    for m in moves:
        if not (isinstance(m, list) and len(m) == 2 and all(isinstance(x, str) for x in m)):
            raise ValueError('번호와 칸을 읽지 못했습니다')
        who, v = m
        if re.fullmatch(r'[1-9][0-9]{0,5}', who) and (v in BINS or v in JOBS):
            if int(who) not in pieces:
                raise ValueError(f'말씀 기록에 없는 번호입니다: {who}')
            side, name = ('bin', BINS[v]) if v in BINS else ('job', JOBS[v])
        elif re.fullmatch(r'A[0-9]{1,5}\.[0-9]{1,3}', who) and v in DIDS:
            if who not in acts:
                raise ValueError(f'현황판에 없는 사용자행동입니다: {who}')
            side, name = 'did', DIDS[v]
        else:
            raise ValueError('번호와 칸을 읽지 못했습니다')
        if (who, side) in seen:
            raise ValueError(f'같은 것을 두 번 보냈습니다: {who}')
        seen.add((who, side))
        out.append((who, side, v, name))
    return out


def message(where, rows):
    """세션에 보낼 글 — 정해진 낱말로만 쓴다. -> (고르신 것 한 줄, 글 전체)"""
    listing = ', '.join(f'{who} {name}' for who, _, _, name in rows)
    said = ', '.join(f'{who} {name}' for who, side, _, name in rows if side != 'did')
    did = ' · '.join(f'「# 행동 < {who} = {DID_SHORT[v]}」' for who, side, v, _ in rows if side == 'did')
    how = ' / '.join(x for x in (f'말씀 칸 · 작업 종류는 sayings.py fix "{said}"' if said else '',
                                 f'하셨는지는 build_board.py --add 에 {did}' if did else '') if x)
    return listing, '\n'.join([
        '사용자가 프로젝트 현황판에서 고르고 [전송]을 누르셨습니다 — 대화창에 붙여 주신 것과 같습니다.',
        f'고르신 것: {listing}',
        f'현황판: {where}',
        f'고치는 법: {how}. 이미 만든 결과물에 닿으면 함께 고치고 현황판을 다시 만듭니다.'])


def orca_send(terminal, subject, body):
    """오르카 메시지로 그 세션에 보낸다 -> 메시지 id. 세션이 자기에게 보낸 쪽지와 같다(보내는 이 = 받는 이)"""
    exe = os.environ.get('ORCA_CLI_COMMAND') or shutil.which('orca')
    if not exe:
        raise Stop('오르카 명령을 찾지 못했습니다')
    try:
        r = subprocess.run([exe, 'orchestration', 'send', '--to', terminal, '--from', terminal, '--type', 'status', '--subject', subject,
                            '--body-file', '-', '--json'], input=body.encode('utf-8'), capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Stop(f'세션에 보내지 못했습니다 — {exc}')
    try:
        got = json.loads(r.stdout.decode('utf-8', 'replace'))
    except ValueError:
        got = {}
    if r.returncode or not got.get('ok'):
        why = got.get('error') or r.stderr.decode('utf-8', 'replace').strip()[-200:] or f'종료 {r.returncode}'
        why = str(why.get('message') if isinstance(why, dict) else why)
        why = '받을 세션(오르카 터미널)이 닫혀 있습니다. 그 프로젝트 세션에서 말씀을 한 번 하시면 창구가 그 세션으로 옮겨집니다' if 'no live pane' in why else why.split('. ')[0][:160]
        raise Stop(f'세션에 보내지 못했습니다 — {why}')
    return str((got.get('result') or {}).get('messageId') or '')


def make_server(board, terminal, nonce='', deliver=orca_send, minutes=480.0):
    """창구 -> (서버, 다시 적기). 서버를 돌리기 전에 다시 적기()로 창구 파일을 적는다"""
    board, page, link = paths(board)
    if not TERMINAL.fullmatch(terminal or ''):
        raise Stop(f'오르카 터미널 꼴이 아닙니다: {terminal!r}')
    repo = repo_of(board)
    where = board.relative_to(repo).as_posix() if repo else str(board)  # 레포 밖이면 이 PC 의 자리 그대로(메시지는 이 PC 안에서만 오간다)
    key, state, lock = secrets.token_urlsafe(24), {'terminal': terminal, 'sent': []}, threading.Lock()
    nonce = nonce or secrets.token_hex(8)

    class Server(http.server.ThreadingHTTPServer):
        allow_reuse_address = False
        daemon_threads = True

        def handle_error(self, request, client_address):
            pass  # 브라우저가 연결을 먼저 끊은 것

    server = Server(('127.0.0.1', 0), None)
    port = server.server_port

    def save():
        write_link(link, {'port': port, 'key': key, 'pid': os.getpid(), 'nonce': nonce, 'terminal': state['terminal'],
                          'board': str(board), 'at': now(), 'sent': state['sent']})

    def mine():
        info = read_link(link)
        return bool(info) and info.get('nonce') == nonce

    def quit_():
        threading.Thread(target=server.shutdown, daemon=True).start()

    class Handler(http.server.BaseHTTPRequestHandler):
        timeout = 20

        def log_message(self, *args):
            pass

        def page(self):  # 파일로 연 현황판이 보낸 것(Origin: null)
            return self.headers.get_all('Origin') == ['null']

        def local(self):  # 이 PC 의 프로그램(ensure · stop)이 보낸 것 — 브라우저는 늘 Origin 을 붙인다
            return self.headers.get_all('Origin') is None

        def reply(self, code, body):
            data = json.dumps(body, ensure_ascii=False).encode('utf-8')
            self.send_response(code)
            heads = [('Content-Type', 'application/json; charset=utf-8'), ('Content-Length', str(len(data))), ('Cache-Control', 'no-store'),
                     ('X-Content-Type-Options', 'nosniff')]
            if self.page():
                heads += [('Access-Control-Allow-Origin', 'null'), ('Vary', 'Origin')]
            for k, v in heads:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def gate(self, who):
            """열쇠 · 자리 · 보낸 곳을 본다 -> 받으면 True"""
            if self.headers.get_all('Host') != [f'127.0.0.1:{port}'] or not who(self):
                self.reply(403, {'error': '받지 않은 요청입니다'})
                return False
            if not hmac.compare_digest((self.headers.get('X-Board-Key') or '').encode('utf-8', 'replace'), key.encode()):
                self.reply(403, {'error': '받지 않은 요청입니다'})
                return False
            if not mine():
                self.reply(410, {'error': '창구가 바뀌었습니다 — 현황판을 새로 엽니다'})
                quit_()
                return False
            return True

        def body(self):
            size = self.headers.get('Content-Length') or ''
            if not re.fullmatch('[0-9]{1,5}', size) or int(size) > MAX_BODY:
                raise ValueError('너무 큰 요청입니다')
            return json.loads(self.rfile.read(int(size)).decode('utf-8'))

        def do_OPTIONS(self):
            if self.headers.get_all('Host') != [f'127.0.0.1:{port}'] or not self.page() or self.path not in ('/hello', '/send'):
                return self.reply(403, {'error': '받지 않은 요청입니다'})
            self.send_response(204)
            heads = [('Access-Control-Allow-Origin', 'null'), ('Vary', 'Origin'), ('Access-Control-Allow-Methods', 'GET, POST'),
                     ('Access-Control-Allow-Headers', 'X-Board-Key, Content-Type'), ('Access-Control-Max-Age', '600'), ('Content-Length', '0')]
            if self.headers.get('Access-Control-Request-Private-Network'):
                heads.append(('Access-Control-Allow-Private-Network', 'true'))
            for k, v in heads:
                self.send_header(k, v)
            self.end_headers()

        def do_GET(self):
            if self.path != '/hello':
                return self.reply(404, {'error': '없는 자리입니다'})
            if self.gate(lambda h: h.page() or h.local()):
                self.reply(200, {'ok': True, 'board': str(board), 'terminal': state['terminal']})

        def do_POST(self):
            if self.path not in ('/send', '/here', '/quit'):
                return self.reply(404, {'error': '없는 자리입니다'})
            if not self.gate(lambda h: h.page() or h.local() if self.path == '/send' else h.local()):
                return
            try:
                got = self.body()
                if self.path == '/quit':
                    self.reply(200, {'ok': True})
                    return quit_()
                if self.path == '/here':
                    if not TERMINAL.fullmatch(str(got.get('terminal') or '')):
                        raise ValueError('오르카 터미널 꼴이 아닙니다')
                    with lock:
                        state['terminal'] = got['terminal']
                        save()
                    return self.reply(200, {'ok': True, 'terminal': state['terminal']})
                rows = lines_of(board, got.get('moves'))
            except (ValueError, TypeError, AttributeError, OSError) as exc:
                return self.reply(400, {'error': str(exc) or '읽지 못한 요청입니다'})
            listing, text = message(where, rows)
            try:
                with lock:
                    sent = deliver(state['terminal'], SUBJECT, text)
                    state['sent'] = (state['sent'] + [{'at': now(), 'message': sent, 'text': listing}])[-SENT_KEEP:]
                    save()
            except Stop as exc:
                return self.reply(409, {'error': str(exc)})
            self.reply(200, {'ok': True, 'text': listing, 'message': sent})

    server.RequestHandlerClass = Handler

    def watch():  # 다른 창구가 그 자리를 이어받았거나 시간이 다 되면 끈다
        end = time.time() + minutes * 60
        while time.time() < end:
            if server.stopped.wait(min(30, max(0.05, minutes * 60 / 4))):
                return
            if not mine():
                break
        quit_()

    server.stopped = threading.Event()
    server.save, server.mine, server.link, server.watch = save, mine, link, watch
    return server


def serve(board, terminal, nonce='', minutes=480.0, deliver=orca_send):
    server = make_server(board, terminal, nonce, deliver, minutes)
    server.save()
    threading.Thread(target=server.watch, daemon=True).start()
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.stopped.set()
        if server.mine():
            server.link.unlink(missing_ok=True)
        server.server_close()


def call(info, method, path, body=None, timeout=2.0):
    """창구에 묻는다(이 PC 의 프로그램으로서) -> (상태, 답)"""
    req = urllib.request.Request(f'http://127.0.0.1:{info["port"]}{path}', method=method,
                                 data=None if body is None else json.dumps(body).encode('utf-8'),
                                 headers={'X-Board-Key': info['key'], 'Content-Type': 'application/json'})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 시스템 프록시를 거치지 않는다
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        return e.code, {}
    except (OSError, ValueError):
        return 0, {}


def start(board, terminal, link, minutes=480.0):
    """창구를 따로 띄운다(세션이 끝나도 정해진 시간까지 남는다) -> 프로세스"""
    nonce = secrets.token_hex(8)
    args = [sys.executable, '-I', '-X', 'utf8', str(pathlib.Path(__file__).resolve()), 'serve', str(board), '--terminal', terminal,
            '--nonce', nonce, '--minutes', str(minutes)]
    kw = {'stdin': subprocess.DEVNULL, 'stdout': subprocess.DEVNULL, 'stderr': subprocess.DEVNULL, 'close_fds': True, 'cwd': tempfile.gettempdir()}  # 프로젝트 폴더를 붙잡지 않게(창구가 도는 동안에도 폴더를 옮기거나 지울 수 있게)
    if os.name == 'nt':
        kw['creationflags'] = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED_PROCESS · CREATE_NEW_PROCESS_GROUP · CREATE_NO_WINDOW
    else:
        kw['start_new_session'] = True
    p = subprocess.Popen(args, **kw)
    end = time.time() + 8
    while time.time() < end:
        info = read_link(link)
        if info and info.get('nonce') == nonce:
            return p
        if p.poll() is not None:
            raise Stop(f'창구가 바로 꺼졌습니다(종료 {p.returncode})')
        time.sleep(0.05)
    raise Stop('창구가 8초 안에 켜지지 않았습니다')


def ensure(board, terminal, minutes=480.0):
    """창구를 이 세션 것으로 켜 둔다 -> 'on'(그대로) · 'moved'(이 세션으로 돌림) · 'started'(새로 켬)"""
    if not TERMINAL.fullmatch(terminal or ''):
        raise Stop(f'오르카 터미널 꼴이 아닙니다: {terminal!r}')
    board, page, link = paths(board)
    if not page.is_file():
        raise Stop(f'현황판 HTML 이 아직 없습니다 — {page.name}')
    make_ignored(link)
    info = read_link(link)
    if info:
        code, got = call(info, 'GET', '/hello')
        if code == 200 and got.get('board') == str(board):
            if got.get('terminal') == terminal:
                return 'on'
            if call(info, 'POST', '/here', {'terminal': terminal})[0] == 200:
                return 'moved'
    start(board, terminal, link, minutes)
    return 'started'


def stop(board):
    _, _, link = paths(board)
    info = read_link(link)
    if not info:
        return False
    ok = call(info, 'POST', '/quit', {})[0] == 200
    if not ok and read_link(link) == info:
        link.unlink(missing_ok=True)  # 이미 꺼진 창구가 남긴 파일
    return ok


# ---------- 스스로 시험 ----------

def selftest():
    import tempfile
    fails = []

    def ok(cond, name):
        print(('  ok   ' if cond else '  FAIL ') + name)
        cond or fails.append(name)

    def ask(port, method, path, body=None, head=None):
        import http.client
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode('utf-8'))
        c.request(method, path, data, {'Host': f'127.0.0.1:{port}', **(head or {})})
        r = c.getresponse()
        raw = r.read()
        c.close()
        return r.status, (json.loads(raw) if raw else {}), dict(r.getheaders())

    with tempfile.TemporaryDirectory() as tmp:
        repo = pathlib.Path(tmp) / 'repo'
        lec = repo / 'p' / 'materials'
        (lec / SAYINGS[0]).mkdir(parents=True)
        subprocess.run(['git', 'init', '-q', str(repo)], check=True, capture_output=True)
        board = lec / '00_현황판.json'
        board.write_text(json.dumps({'out': '../P_00_현황판.html', 'requests': [], 'steps': [
            {'id': 'A02', 'kind': 'act', 'acts': [{'todo': '열기'}, {'todo': '닫기'}]}]}, ensure_ascii=False), encoding='utf-8')
        lec.joinpath(*SAYINGS).write_text(json.dumps({'pieces': [{'n': 1}, {'n': 2}, {'n': 3}]}), encoding='utf-8')
        page = repo / 'p' / 'P_00_현황판.html'
        page.write_text('<!DOCTYPE html>', encoding='utf-8')
        _, page_, link = paths(board)
        fake = pathlib.Path(tmp) / 'fake'
        (fake / '.git').mkdir(parents=True)
        ok(ignored(fake / ('x' + SUFFIX)), '.git 표시만 있고 저장소가 아닌 곳은 레포 밖처럼 봄')
        ok(link == repo / 'p' / ('P_00_현황판' + SUFFIX), '창구 파일은 현황판 HTML 옆, 이름은 「현황판 이름.board-link.js」')

        ok(not ignored(link) and make_ignored(link) and ignored(link) and not make_ignored(link)
           and (repo / '.gitignore').read_text(encoding='utf-8').count(IGNORE) == 1, '열쇠 파일이 레포에 올라가지 않게 .gitignore 에 한 번만 적음')

        good = lines_of(board, [['3', 'keep'], ['2', 'grow'], ['A02.2', 'skip'], ['3', 'work']])
        ok([r[:2] for r in good] == [('3', 'bin'), ('2', 'job'), ('A02.2', 'did'), ('3', 'job')], '말씀 칸 · 작업 종류 · 하셨는지를 읽음')
        bad = [[], [['9', 'keep']], [['3', 'nope']], [['A02.3', 'same']], [['A09.1', 'same']], [['3', 'keep'], ['3', 'own']],
               [['3\n지키기', 'keep']], [['-1', 'keep']], [[3, 'keep']], [['3', 'keep', 'x']], 'x', [['3', 'keep']] * (MAX_MOVES + 1)]
        refused = []
        for b in bad:
            try:
                lines_of(board, b)
            except ValueError:
                refused.append(1)
        ok(len(refused) == len(bad), '없는 번호 · 모르는 칸 · 두 번 · 글 끼워 넣기 · 너무 많음은 받지 않음')
        listing, text = message('p/materials/00_현황판.json', good)
        ok(listing == '3 지키기, 2 진화, A02.2 안 함, 3 프로젝트' and 'sayings.py fix "3 지키기, 2 진화, 3 프로젝트"' in text
           and '「# 행동 < A02.2 = 안 함」' in text and text.count('\n') == 3, '세션에 보낼 글은 정해진 낱말로만')

        got, fail = [], {'on': False}

        def fake(term, subject, body):
            if fail['on']:
                raise Stop('세션에 보내지 못했습니다 — 없는 터미널')
            got.append((term, subject, body))
            return f'msg_{len(got)}'

        term, other = 'term_aaaa-1111', 'term_bbbb-2222'
        server = make_server(board, term, 'n1', fake, minutes=10)
        server.save()
        threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.05}, daemon=True).start()
        info = read_link(link)
        port, key = info['port'], info['key']
        ok(info['terminal'] == term and info['nonce'] == 'n1' and 'window.BOARD_LINK = ' in link.read_text(encoding='utf-8'), '켜면 주소 · 열쇠를 창구 파일에 적음')
        K = {'X-Board-Key': key}
        ok(ask(port, 'GET', '/hello', head=K)[0] == 200 and ask(port, 'GET', '/hello', head={**K, 'Origin': 'null'})[0] == 200, '열쇠가 맞으면 답함')
        ok([ask(port, 'GET', '/hello', head=h)[0] for h in ({'X-Board-Key': 'x'}, {**K, 'Origin': 'https://evil.example'}, {**K, 'Host': 'evil.example'})] == [403] * 3,
           '열쇠가 틀리거나 웹 페이지 · 다른 이름으로 온 요청은 거절')
        code, _, heads = ask(port, 'OPTIONS', '/send', head={'Origin': 'null', 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Private-Network': 'true'})
        ok(code == 204 and heads.get('Access-Control-Allow-Origin') == 'null' and heads.get('Access-Control-Allow-Private-Network') == 'true', '파일로 연 현황판의 사전 확인에 답함')
        ok(ask(port, 'OPTIONS', '/send', head={'Origin': 'https://evil.example'})[0] == 403, '웹 페이지의 사전 확인은 거절')
        code, body, heads = ask(port, 'POST', '/send', {'moves': [['3', 'keep'], ['A02.1', 'same']]}, {**K, 'Origin': 'null'})
        ok(code == 200 and body['text'] == '3 지키기, A02.1 그대로 함' and body['message'] == 'msg_1' and got[0][0] == term and got[0][1] == SUBJECT
           and heads.get('Access-Control-Allow-Origin') == 'null', '전송하면 정해진 낱말로 다시 써서 그 세션에 보냄')
        ok(read_link(link)['sent'][-1]['text'] == '3 지키기, A02.1 그대로 함', '보낸 것을 창구 파일에 남김(말씀 훅이 세션에 알린다)')
        ok(ask(port, 'POST', '/send', {'moves': [['3', 'keep; 지워']]}, {**K, 'Origin': 'null'})[0] == 400 and len(got) == 1, '읽지 못한 것은 보내지 않음')
        ok(ask(port, 'POST', '/send', b'x' * (MAX_BODY + 1), {**K, 'Origin': 'null'})[0] == 400, '너무 큰 요청은 받지 않음')
        ok(ask(port, 'POST', '/here', {'terminal': other}, {**K, 'Origin': 'null'})[0] == 403 and read_link(link)['terminal'] == term, '현황판은 받는 세션을 바꾸지 못함')
        ok(ask(port, 'POST', '/here', {'terminal': 'term_x; rm'}, K)[0] == 400, '터미널 꼴이 아니면 받지 않음')
        ok(ask(port, 'POST', '/here', {'terminal': other}, K)[0] == 200 and read_link(link)['terminal'] == other, '이 PC 의 프로그램은 받는 세션을 돌릴 수 있음')
        ask(port, 'POST', '/send', {'moves': [['1', 'own']]}, {**K, 'Origin': 'null'})
        ok(got[-1][0] == other, '돌린 뒤에는 새 세션으로 보냄')
        fail['on'] = True
        code, body, _ = ask(port, 'POST', '/send', {'moves': [['1', 'own']]}, {**K, 'Origin': 'null'})
        ok(code == 409 and '보내지 못했습니다' in body['error'], '세션에 닿지 못하면 그렇다고 알림(현황판은 복사로 돌아간다)')
        fail['on'] = False

        ok(ensure(board, other) == 'on', 'ensure: 이 세션 것이 켜져 있으면 그대로')
        ok(ensure(board, term) == 'moved' and read_link(link)['terminal'] == term, 'ensure: 다른 세션 것이면 이 세션으로 돌림')

        info = read_link(link)
        write_link(link, {**info, 'nonce': 'n2'})  # 다른 창구가 이어받음
        ok(ask(port, 'GET', '/hello', head=K)[0] == 410, '창구 파일이 다른 창구 것이 되면 물러남')
        time.sleep(0.3)
        ok(read_link(link)['nonce'] == 'n2', '물러날 때 남의 창구 파일은 지우지 않음')
        server.server_close()

        link.unlink()
        before = time.time()
        ok(ensure(board, term) == 'started', 'ensure: 창구가 없으면 따로 띄움')
        info = read_link(link)
        ok(info and info['terminal'] == term and info['pid'] != os.getpid() and time.time() - before < 9, '띄운 창구가 주소를 적음')
        ok(ensure(board, term) == 'on', '띄운 창구가 답함')
        ok(stop(board), '끄면 꺼짐')
        end = time.time() + 5
        while link.exists() and time.time() < end:
            time.sleep(0.05)
        ok(not link.exists(), '꺼지면 창구 파일을 지움')
        write_link(link, {**info, 'port': 9})  # 꺼진 창구가 남긴 파일
        ok(not stop(board) and not link.exists(), '꺼진 창구가 남긴 파일은 지움')

        try:
            ensure(board, 'term_x; rm')
            ok(False, '터미널 꼴이 아니면 켜지 않음')
        except Stop:
            ok(True, '터미널 꼴이 아니면 켜지 않음')
        page.unlink()
        try:
            ensure(board, term)
            ok(False, '현황판 HTML 이 없으면 켜지 않음')
        except Stop:
            ok(True, '현황판 HTML 이 없으면 켜지 않음')

    print(f'{"FAIL" if fails else "OK"} board_link selftest ({len(fails)} 실패)')
    return 1 if fails else 0


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 2
    if argv[0] == '--selftest':
        return selftest()
    opt, pos, i = {}, [], 1
    while i < len(argv):
        if argv[i] in ('--terminal', '--minutes', '--nonce') and i + 1 < len(argv):
            opt[argv[i][2:]] = argv[i + 1]
            i += 2
        elif argv[i].startswith('--'):
            print(f'모르는 옵션이거나 값이 빠졌습니다: {argv[i]}')
            return 2
        else:
            pos.append(argv[i])
            i += 1
    if argv[0] not in ('ensure', 'serve', 'stop') or len(pos) != 1:
        print(__doc__)
        return 2
    try:
        minutes = float(opt.get('minutes') or 480)
        if argv[0] == 'ensure':
            print(ensure(pos[0], opt.get('terminal', ''), minutes))
        elif argv[0] == 'serve':
            serve(pos[0], opt.get('terminal', ''), opt.get('nonce', ''), minutes)
        else:
            print('껐습니다' if stop(pos[0]) else '켜진 창구가 없습니다')
    except (Stop, OSError, ValueError, KeyError) as exc:
        print(f'오류: {exc}')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
