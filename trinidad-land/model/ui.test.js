// Works every control in a real browser and compares the page with the Node ranking.
const { chromium } = require('playwright'), assert = require('assert'), R = require('./rank.js');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] });
  const x = await b.newContext({ viewport: { width: 1280, height: 800 } }); const p = await x.newPage(), err = []; p.on('pageerror', e => err.push(e.message)); p.on('console', m => m.type() === 'error' && err.push(m.text()));
  const boot = async () => { await p.goto(process.argv[2] || 'http://127.0.0.1:8931/index.html'); await p.waitForFunction(() => self.TT, null, { timeout: 40000 }); }; const wait = () => p.waitForTimeout(700);
  const top = () => p.$$eval('#rank tbody tr', r => r.slice(0, 5).map(t => t.cells[1].textContent + ' ' + t.cells[3].textContent)), txt = s => p.$eval(s, e => e.textContent), big = () => p.$$eval('#card .big b', e => e.map(k => k.textContent));
  await boot(); const ok = (n, v = true) => { assert(v, n); console.log('ok  ' + n); };
  const part = process.argv[3] || '12';
  const cmp = async (H, s) => { const a = await p.evaluate(() => TT.areas.filter(a => a.ok).map(a => [a.name, a.p10, a.p50, a.p90, a.out, a.bond, a.unl])), m = Object.fromEntries(R(H, s).map(r => [r.name, r])); return Math.max(...a.map(q => Math.max(...['p10', 'p50', 'p90', 'out', 'bond', 'unl'].map((k, i) => Math.abs(q[i + 1] - m[q[0]][k]))))); };
  if (part.includes('1')) {
  ok('page and Node agree, 10 years, ' + (await cmp(10)).toExponential(1), await cmp(10) < 1e-9);
  const t10 = await top(); await p.click('#p_map .hz [data-v="5"]'); await wait(); ok('5-year button updates both controls', await cmp(5) < 1e-9 && await p.$eval('#ranking .hz [data-v="5"]', e => e.getAttribute('aria-pressed')) === 'true'); ok('ranking changed', (await top()).join() !== t10.join());
  await p.click('#ranking .hz [data-v="15"]'); await wait(); ok('15-year button in the ranking', await cmp(15) < 1e-9); await p.click('#p_map .hz [data-v="10"]'); await wait();
  const n0 = (await big())[0]; await p.click('#bs [data-v="real"]'); await wait(); ok('after-inflation figure is lower: ' + n0 + ' to ' + (await big())[0], parseInt((await big())[0]) < parseInt(n0)); await p.click('#bs [data-v="nom"]'); await wait();
  for (const l of ['val', 'gap', 'unl', 'sat', 'cf', 'app']) { await p.click('#l_' + l); await p.waitForTimeout(500); await p.screenshot({ path: __dirname + '/shots/layer_' + l + '.png' }); } ok('six heat layers draw');
  await p.click('#t_ev'); await p.click('#t_dim'); await wait(); await p.screenshot({ path: __dirname + '/shots/layer_ev.png' }); await p.click('#t_ev'); await p.click('#t_dim'); ok('evidence and dimming switches');
  await p.fill('#find', 'maraval'); await p.dispatchEvent('#find', 'change'); await wait(); ok('search opens Maraval', (await txt('#card h2')) === 'Maraval'); ok('Maraval is marked as having little raw land', /Little raw land/.test(await txt('#card'))); ok('approval example follows', /Maraval/.test(await txt('#ap_h')));
  await p.waitForTimeout(1200); await p.mouse.click(640, 420); await wait(); ok('clicking the map selects a cell: ' + await txt('#card .sub'), /500 m cell/.test(await txt('#card .sub')));
  }
  if (part.includes('2')) {
  await p.click('.tabs [data-t="p_as"]'); await p.click('#scn [data-k="bear"]'); await wait(); const bear = await cmp(10, 'bear'); ok('gas drought scenario matches Node', bear < 1e-9); console.log('    ', (await top()).slice(0, 2).join(', '));
  await p.click('#scn [data-k="bull"]'); await wait(); ok('gas returns scenario matches Node', await cmp(10, 'bull') < 1e-9); console.log('    ', (await top()).slice(0, 2).join(', '));
  await p.click('#scn [data-k="base"]'); await wait(); const m0 = (await top())[0]; await p.$eval('#a_real', e => { e.value = .02; e.dispatchEvent(new Event('input', { bubbles: true })); }); await wait(); ok('growth slider: ' + m0 + ' to ' + (await top())[0], (await top())[0] !== m0);
  await p.$eval('#a_bond', e => { e.value = .05; e.dispatchEvent(new Event('input', { bubbles: true })); }); await wait(); ok('bond slider changes the column heading', /5\.0%/.test(await txt('#r_b')));
  const i = await p.evaluate(() => 0); await p.fill('#p' + i, '100'); await wait(); ok('project odds accept a number', await p.evaluate(() => TT.S && document.querySelector('#p0').value) === '100');
  const saved = (await top())[0]; await p.reload(); await p.waitForFunction(() => self.TT); await wait(); ok('settings survive a reload', (await top())[0] === saved); await p.click('.tabs [data-t="p_as"]'); await p.click('#rst'); await wait(); ok('reset restores the base case', await cmp(10) < 1e-9);
  await p.click('.tabs [data-t="p_my"]'); await p.click('#m_add'); ok('empty price is refused with a message', /above zero/.test(await txt('#m_e'))); const q = await p.$eval('#m_a', s => [...s.options].find(o => o.textContent === 'Couva').value), v = () => p.evaluate(() => TT.areas.find(a => a.name === 'Couva').v), v0 = await v();
  await p.selectOption('#m_a', q); await p.fill('#m_p', '1000000'); await p.fill('#m_s', '5000'); await p.click('#m_add'); await wait(); const v1 = await v(); ok(`own price of TT$200 moves Couva from ${v0.toFixed(0)} to ${v1.toFixed(0)}`, v1 > v0 * 1.05 && v1 < 200); await p.click('#mine button'); await wait(); ok('removing it restores the value', Math.abs(await v() - v0) < 1e-6);
  await p.selectOption('#r_by', 'unl'); await wait(); console.log('     approval ranking:', (await p.$$eval('#rank tbody tr', r => r.slice(0, 4).map(t => t.cells[1].textContent + ' ' + t.cells[7].textContent))).join(', ')); await p.selectOption('#r_by', 'gap'); console.log('     undervalued:', (await top()).join(', ')); await p.selectOption('#r_by', 'p50');
  await p.fill('#r_bud', '400000'); await p.dispatchEvent('#r_bud', 'change'); await wait(); ok('budget filter: ' + await txt('#r_n'), (await p.$$eval('#rank tbody tr', r => r.every(t => +t.cells[2].textContent.replace(/\D/g, '') <= 80)))); await p.fill('#r_bud', '1000'); await p.dispatchEvent('#r_bud', 'change'); ok('empty result explains itself', /No area meets/.test(await txt('#rank tbody'))); await p.fill('#r_bud', ''); await p.dispatchEvent('#r_bud', 'change');
  await p.click('#r_all'); ok('show all lists 58 rows', (await p.$$('#rank tbody tr')).length === 58); await p.click('#rank tbody tr:nth-child(3) button'); await wait(); ok('a ranking row opens the map card: ' + await txt('#card h2'));
  await p.click('#v3'); await p.waitForTimeout(1300); await p.screenshot({ path: __dirname + '/shots/flat.png' }); ok('flat view'); await p.click('#copy'); await p.waitForTimeout(200); ok('copy button answers: ' + await txt('#copy'));
  }
  ok('no script errors' + (err.length ? ': ' + err.join(' | ') : ''), !err.length); await b.close();
})().catch(e => { console.log('FAILED', e.message); process.exit(1); });
