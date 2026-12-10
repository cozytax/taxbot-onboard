// worker.js 를 node 에서 바로 불러 /config · /send 를 돌려 본다(메일 · 노션은 가짜 fetch 로 받는다).
//   node test/worker.mjs
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
// worker.js 는 ES 모듈인데 이 폴더에 package.json 이 없다 → .mjs 사본을 만들어 읽는다
const tmp = path.join(os.tmpdir(), 'taxbot-worker-' + process.pid + '.mjs');
fs.copyFileSync(new URL('../worker.js', import.meta.url), tmp);
const worker = (await import(pathToFileURL(tmp).href)).default;
fs.unlinkSync(tmp);

let pass = 0, failed = 0;
const ok = (c, name, extra) => { if (c) { pass++; console.log('  ok  ' + name); } else { failed++; console.log('  FAIL ' + name + (extra !== undefined ? ' — ' + JSON.stringify(extra).slice(0, 400) : '')); } };
const env = { STAFF_KEY: 'k', ANTHROPIC_API_KEY: 'x', RESEND_API_KEY: 'r', MAIL_FROM: 'a@b.c', MAIL_TO: 'to@b.c', NOTION_TOKEN: 'n' };
let calls = [];
globalThis.fetch = async (url, init) => {
  calls.push({ url: String(url), body: JSON.parse(init.body) });
  return new Response(JSON.stringify({ id: 'x', url: 'https://app.notion.com/p/x' }), { status: 200 });
};
const call = async (p, body) => (await worker.fetch(new Request('https://w.test' + p, { method: 'POST', body: JSON.stringify({ key: 'k', ...body }) }), env)).json();
const client = (extra) => ({ bizName: '시험상사', bizNo: '123-45-67890', repName: '홍길동', rrn: '900101-1234567', phone: '010-1111-2222', amount: '110000', start: '202701', bizType: '01', kind: 'book', ...extra });
const send = async (extra) => { calls = []; const r = await call('/send', { client: client(extra), files: [{ filename: 'a.pdf', content: 'AA==' }] }); return { r, mail: calls.find((c) => c.url.includes('resend')), notion: calls.find((c) => c.url.includes('notion')) }; };

const cfg = await call('/config', {});
ok(cfg.ok && Array.isArray(cfg.sources) && cfg.sources.length === 19 && cfg.sources.includes('법무사(바른길)') && cfg.sources.includes('소상공인대학') && cfg.sources.includes('판다세무사') && cfg.sources.includes('소개(거래처)') && cfg.sources.includes('기타'), '/config 가 유입 선택지 19개를 준다', cfg.sources);

let s = await send({ source: 'BNI', referrer: '박소개' });
ok(s.r.ok && s.notion.body.properties['유입'].select.name === 'BNI' && s.notion.body.properties['소개자'].rich_text[0].text.content === '박소개', "노션: 유입 = BNI · 소개자", s.notion && s.notion.body.properties['유입']);
ok(/유입 경로<\/td><td>BNI</.test(s.mail.body.html) && /소개자<\/td><td>박소개</.test(s.mail.body.html), '메일에 유입 경로 · 소개자 줄', s.mail.body.html.slice(0, 200));
s = await send({ source: '유튜브·방송' });
ok(s.notion.body.properties['유입'].select.name === '유튜브·방송' && s.notion.body.properties['소개자'].rich_text.length === 0, '가운뎃점이 든 선택지도 그대로');
s = await send({ source: '없는 경로' });
ok(s.r.ok && !('유입' in s.notion.body.properties), '목록에 없는 값은 노션에 안 적는다(새 선택지를 만들지 않게)', s.notion.body.properties['유입']);
s = await send({});
ok(s.r.ok && !('유입' in s.notion.body.properties), '예전 화면(유입 없음)도 그대로 등록된다');
s = await send({ kind: 'agency', source: '당근', bizNo: '' });
ok(s.notion.body.properties['종류'].multi_select[0].name === '신고대리' && s.notion.body.properties['유입'].select.name === '당근', '신고대리 수임에도 유입이 적힌다');
console.log(`\n${pass} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
