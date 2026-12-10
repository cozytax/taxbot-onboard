# 수임등록 화면: 수임 종류를 골라야 시작 · 유입 경로(필수) 칸. 워커는 가짜로 답한다(메일 · 노션으로 아무것도 안 나간다).
#   python3 test/ui.py   → 그림은 /tmp/onboard-*.png
import json, os, threading, http.server, functools
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8791), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
srv.RequestHandlerClass.log_message = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:8791/index.html?k=test'
SOURCES = ['BNI', '소개(거래처)', '기타', '새로 생긴 경로']
ok_n = 0; bad = []
def ok(cond, name, extra=''):
    global ok_n
    if cond: ok_n += 1; print('  ok  ' + name)
    else: bad.append(name); print('  FAIL ' + name + (' — ' + str(extra)[:400] if extra != '' else ''))

sent = []
def worker(route, cfg_sources):
    req = route.request
    path = req.url.split('workers.dev')[1]
    if req.method == 'OPTIONS': return route.fulfill(status=204, headers={'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'content-type'})
    body = json.loads(req.post_data or '{}')
    if path == '/config':
        out = {'ok': True, 'office': {'name': '편한세무회계', 'rep': '편성웅', 'repBirth': '1993-05-10', 'repRrn': '', 'bizNo': '115-23-01799', 'address': '서울', 'phone': '02', 'mobile': '010', 'taxAgentNo': '1', 'depositDate': '20', 'paymm': ''}, 'ocr': {'provider': 'anthropic', 'apiKey': 'x', 'model': 'm', 'prompt': ''}, 'mailTo': 'to@test'}
        if cfg_sources is not None: out['sources'] = cfg_sources
    elif path == '/send': sent.append(body); out = {'ok': True, 'notion': 'ok'}
    else: out = {'ok': True, 'warnings': []}
    route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=json.dumps(out))

def fill(p, agency=False):
    v = {'bizName': '시험상사', 'repName': '홍길동', 'rrn': '9001011234567', 'phone': '01011112222', 'bizAddress': '서울 강남구', 'homeAddress': '서울 강남구'}
    if not agency: v.update({'bizNo': '1234567890', 'bankName': '국민', 'accountHolder': '홍길동', 'accountNumber': '123456789012', 'amount': '110000', 'start': '202701'})
    for k, val in v.items():
        if p.locator('#f [name="%s"]' % k).count() and p.locator('#f [name="%s"]' % k).is_visible(): p.fill('#f [name="%s"]' % k, val)

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--proxy-server=direct://', '--no-sandbox'])
    # ---------- 예전 워커(선택지를 안 줌): 화면에 적힌 목록 그대로 ----------
    c = b.new_context(viewport={'width': 900, 'height': 1000}); p = c.new_page(); errs = []
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.route('**/taxbot-onboard.cozytax.workers.dev/**', lambda r: worker(r, None))
    p.goto(BASE); p.wait_for_selector('#s1.on')
    # 수임 종류: 기본으로 골라져 있지 않다 → 고르기 전에는 업로드가 잠겨 있다
    ok(p.locator('input[name="kindPick"]:checked').count() == 0 and 'locked' in (p.get_attribute('#upCard', 'class') or '') and p.is_visible('#kindAsk') and p.is_disabled('#btnOcr'), '수임 종류가 기본으로 골라져 있지 않고 업로드가 잠겨 있다')
    p.evaluate("document.getElementById('skipOcr').click()"); p.wait_for_timeout(300)
    ok(p.locator('#s1.on').count() == 1 and '수임 종류' in p.inner_text('#err1'), '고르지 않으면 [직접 입력]도 안 넘어간다', p.inner_text('#err1'))
    p.screenshot(path='/tmp/onboard-0-pick-kind.png')
    p.click('input[name="kindPick"][value="book"]', force=True)
    ok('locked' not in (p.get_attribute('#upCard', 'class') or '') and not p.is_visible('#kindAsk') and p.is_checked('input[name="kindPick"][value="book"]'), '기장을 고르면 업로드가 열린다')
    p.click('#skipOcr'); p.wait_for_selector('#s2.on')
    ok(p.inner_text('#kindName') == '기장 수임' and p.is_visible('#bankCard'), '2단계: 기장 수임 · 계좌 칸 있음')
    opts = p.locator('#source option').all_inner_texts()
    ok(len(opts) == 20 and '법무사(진솔)' in opts and opts[0].startswith('어디서') and '판다세무사' in opts and '기존 거래처 추가 사업장' in opts and p.locator('#source').get_attribute('required') is not None, '유입 경로 칸: 고르기 전 빈 값 + 19개 · 필수', opts)
    ok(p.locator('[name="referrer"]').count() == 1 and '소개자' in p.inner_text('#s2'), '소개자 칸은 따로 남아 있다')
    fill(p)
    p.click('#btnGen'); p.wait_for_timeout(400)
    ok(p.locator('#s2.on').count() == 1 and not sent and p.evaluate("document.getElementById('source').validity.valueMissing"), '유입을 안 고르면 다음으로 안 넘어간다')
    p.screenshot(path='/tmp/onboard-1-need-source.png', full_page=True)
    p.select_option('#source', 'BNI'); p.fill('[name="referrer"]', '박소개')
    p.click('#btnGen'); p.wait_for_selector('#s3.on', timeout=60000)
    ok(True, '고르면 서류가 만들어진다')
    p.click('#btnSend'); p.wait_for_selector('#s4.on', timeout=60000)
    cl = sent[-1]['client'] if sent else {}
    ok(cl.get('source') == 'BNI' and cl.get('referrer') == '박소개' and cl.get('kind') == 'book', '/send 로 유입 · 소개자가 간다', {k: cl.get(k) for k in ['source', 'referrer', 'kind']})
    ok(not errs, '화면 오류 없음', errs); c.close()

    # ---------- 새 워커: 받은 목록으로 채운다 · 신고대리 ----------
    c = b.new_context(viewport={'width': 390, 'height': 800}); p = c.new_page(); errs = []
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.route('**/taxbot-onboard.cozytax.workers.dev/**', lambda r: worker(r, SOURCES))
    p.goto(BASE); p.click('input[name="kindPick"][value="agency"]', force=True); p.click('#skipOcr'); p.wait_for_selector('#s2.on')
    ok(p.inner_text('#kindName') == '신고대리 수임' and not p.is_visible('#bankCard'), '신고대리를 고르면 2단계에 계좌 칸이 없다')
    fill(p, agency=True)
    p.select_option('#source', '기타')
    p.click('#btnGen'); p.wait_for_selector('#s3.on', timeout=60000)
    opts = p.locator('#source option').all_inner_texts()
    ok(opts[1:] == SOURCES and p.input_value('#source') == '기타', '워커가 준 목록으로 바뀌고 고른 값은 그대로', opts)
    p.click('#btnSend'); p.wait_for_selector('#s4.on', timeout=60000)
    cl = sent[-1]['client']
    ok(cl.get('source') == '기타' and cl.get('kind') == 'agency', '신고대리 수임도 유입이 간다', {k: cl.get(k) for k in ['source', 'kind']})
    ok(p.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), '폰 폭에서 가로로 안 넘친다')
    ok(not errs, '폰: 화면 오류 없음', errs); c.close(); b.close()

srv.shutdown()
print('\n%d passed, %d failed' % (ok_n, len(bad)))
if bad: raise SystemExit(1)
