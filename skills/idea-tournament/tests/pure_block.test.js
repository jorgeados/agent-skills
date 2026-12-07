'use strict'
// Tests for the pure block of workflow/tournament.js: the lines between the
// PURE-BLOCK-START and PURE-BLOCK-END markers, which the skill's helper runs
// with node. The workflow part of the script (agent calls) is not tested here.
// No network and no model calls. From the repository root:
//   node --test skills/idea-tournament/tests/pure_block.test.js

const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { execFileSync } = require('node:child_process')

const SKILL = path.join(__dirname, '..')
const SCRIPT = path.join(SKILL, 'workflow', 'tournament.js')
const START = '// ==== PURE-BLOCK-START ===='
const END = '// ==== PURE-BLOCK-END ===='
const NAMES = [
  'DEFAULTS', 'AGENT_CAP', 'CODEX_ISOLATION', 'resolveConfig', 'validateArgs', 'agentCeiling', 'ceilLog2',
  'maxRounds', 'defaultRounds', 'roundsFor', 'seedOrder', 'pairingOrder', 'pairRound', 'judgeSeat',
  'estimateCost', 'codexDown', 'noveltyPref', 'scoreJudgment', 'parseRelay', 'decideVotes', 'standings',
  'noveltyFrom', 'searchCoverage', 'applyMerges', 'nearPairs', 'briefText', 'judgeCard', 'judgePrompt',
  'codexCommand', 'cli',
]

function loadPureBlock() {
  const src = fs.readFileSync(SCRIPT, 'utf8')
  const a = src.indexOf(START)
  const b = src.indexOf(END)
  assert.ok(a > 0 && b > a, 'both marker lines are present, in order')
  // eslint-disable-next-line no-new-func
  return new Function(`'use strict'\n${src.slice(a, b)}\nreturn { ${NAMES.join(', ')} }`)()
}

const T = loadPureBlock()
const cfgOf = (input) => {
  const r = T.resolveConfig(input || {})
  assert.deepEqual(r.errors, [])
  return r.cfg
}

test('the helper command from SKILL.md runs the block on its own', () => {
  const helper = `{ sed -n '/PURE-BLOCK-START/,/PURE-BLOCK-END/p' "$1"; echo 'const r=cli(process.argv.slice(2),require("fs"));process.stdout.write(r.out);process.exitCode=r.code'; } | node - estimate 16`
  const out = execFileSync('bash', ['-c', helper, 'helper', SCRIPT], { encoding: 'utf8' })
  const cost = JSON.parse(out)
  assert.equal(cost.rounds, 5)
  assert.equal(cost.matches, 40)
})

test('the cost table in SKILL.md matches estimateCost', () => {
  const md = fs.readFileSync(path.join(SKILL, 'SKILL.md'), 'utf8')
  const rows = md.split('\n').filter((l) => /^\| \d+/.test(l))
  assert.ok(rows.length >= 4, 'the table has rows')
  for (const row of rows) {
    const cells = row.split('|').map((c) => c.trim()).filter(Boolean)
    const n = parseInt(cells[0], 10)
    const range = (s) => s.split(' to ').map((x) => parseFloat(x))
    const c = T.estimateCost(n, {})
    assert.equal(c.rounds, Number(cells[1]), `rounds for ${n}`)
    assert.equal(c.matches, Number(cells[2]), `matches for ${n}`)
    assert.deepEqual(range(cells[3]), [c.agents_min, c.agents_max], `agents for ${n}`)
    assert.deepEqual(range(cells[4]), [c.codex_calls_min, c.codex_calls_max], `Codex calls for ${n}`)
    const millions = [c.codex_tokens_min, c.codex_tokens_max].map((t) => Number((t / 1e6).toFixed(1)))
    assert.deepEqual(range(cells[5].replace(' million', '')), millions, `Codex tokens for ${n}`)
  }
})

test('rounds: ceil(log2 n) + 1 by default, never more than a field allows without a rematch', () => {
  assert.equal(T.defaultRounds(8), 4)
  assert.equal(T.defaultRounds(16), 5)
  assert.equal(T.defaultRounds(3), 3)
  assert.equal(T.defaultRounds(2), 1)
  assert.equal(T.maxRounds(10), 9)
  assert.equal(T.maxRounds(9), 9)
  assert.equal(T.roundsFor(10, cfgOf({ rounds: 20 })), 9)
})

test('a run that could pass the 1,000-agent limit is refused with the largest rounds that fit', () => {
  const ideas = Array.from({ length: 48 }, (_, i) => ({ id: `i${i}`, title: `Idea ${i}`, pitch: 'A pitch.' }))
  const args = (config) => ({ run: '/tmp/run', run_tag: 't1', date: '2026-01-02', problem: 'A problem.', ideas, config })
  assert.equal(T.AGENT_CAP, 1000)
  assert.equal(T.agentCeiling(48, 7), 816)
  assert.deepEqual(T.validateArgs(args({})).errors, [])
  const errors = T.validateArgs(args({ rounds: 9 })).errors
  assert.equal(errors.length, 1)
  assert.match(errors[0], /could need 1008 agents/)
  assert.match(errors[0], /set config\.rounds to 8 or fewer/)
})

test('config: unknown keys and unsafe server names are refused; weights are scaled to sum to 1', () => {
  assert.match(T.resolveConfig({ colour: 'red' }).errors.join('\n'), /config\.colour is not a setting/)
  assert.match(T.resolveConfig({ codex_mcp_off: ['ok_name', 'bad.name'] }).errors.join('\n'), /codex_mcp_off must be a list/)
  const w = cfgOf({ weights: { evidence: 2, demand: 2, feasibility: 2, novelty: 2, fit: 2 } }).weights
  for (const k of Object.keys(w)) assert.ok(Math.abs(w[k] - 0.2) < 1e-12, k)
})

test('pairing: round 1 splits the seeds in half; later rounds avoid rematches; byes go bottom up', () => {
  const r1 = T.pairRound(['a', 'b', 'c', 'd'], {}, {}, 1)
  assert.deepEqual(r1.pairs, [['a', 'c'], ['b', 'd']])
  assert.equal(r1.bye, null)
  const met = { a: ['c'], c: ['a'], b: ['d'], d: ['b'] }
  const r2 = T.pairRound(['a', 'b', 'c', 'd'], met, {}, 2)
  assert.deepEqual(r2.pairs, [['a', 'b'], ['c', 'd']])
  assert.equal(r2.rematches, 0)
  assert.equal(T.pairRound(['a', 'b', 'c'], {}, {}, 1).bye, 'c')
  assert.equal(T.pairRound(['a', 'b', 'c'], {}, { c: true }, 1).bye, 'b')
})

function simulate(n) {
  const ids = Array.from({ length: n }, (_, i) => `i${i}`)
  const seedRank = Object.fromEntries(ids.map((id, i) => [id, i]))
  const points = Object.fromEntries(ids.map((id) => [id, 0]))
  const played = Object.fromEntries(ids.map((id) => [id, 0]))
  const met = {}
  const hadBye = {}
  const rounds = T.defaultRounds(n)
  let rematches = 0
  let byes = 0
  for (let r = 1; r <= rounds; r += 1) {
    const order = r === 1 ? T.seedOrder(ids.map((id) => ({ id }))) : T.pairingOrder(ids, points, seedRank)
    const res = T.pairRound(order, met, hadBye, r)
    rematches += res.rematches
    if (res.bye) { assert.ok(!hadBye[res.bye], `${res.bye} got a second bye`); hadBye[res.bye] = true; points[res.bye] += 1; byes += 1 }
    for (const [x, y] of res.pairs) {
      ;(met[x] = met[x] || []).push(y)
      ;(met[y] = met[y] || []).push(x)
      played[x] += 1
      played[y] += 1
      points[seedRank[x] < seedRank[y] ? x : y] += 1 // the higher seed wins
    }
  }
  return { rounds, rematches, byes, played }
}

test('a simulated Swiss tournament has no rematch and no second bye', () => {
  for (const n of [8, 16]) {
    const s = simulate(n)
    assert.equal(s.rematches, 0, `rematches with ${n} ideas`)
    for (const k of Object.keys(s.played)) assert.equal(s.played[k], s.rounds, `${k} plays every round`)
  }
  const odd = simulate(9)
  assert.equal(odd.byes, odd.rounds)
})

test('judge seats: Codex takes every third match and the whole final round', () => {
  const cfg = cfgOf({})
  const seats = [1, 2, 3, 4, 5, 6].map((i) => T.judgeSeat(i, 1, 4, cfg))
  assert.deepEqual(seats, ['claude', 'claude', 'codex', 'claude', 'claude', 'codex'])
  assert.equal(T.judgeSeat(1, 4, 4, cfg), 'codex')
  assert.equal(T.judgeSeat(3, 1, 4, cfgOf({ codex: false })), 'claude')
})

test('scoring: novelty comes from the distances, a hard-constraint breach decides, ties fall to overall', () => {
  const w = cfgOf({}).weights
  const even = { evidence: 'even', demand: 'even', feasibility: 'even', fit: 'even', hard_constraint_breach: 'none', overall: 'B', reason: 'r' }
  assert.equal(T.noveltyPref(3, 1), 2)
  assert.equal(T.noveltyPref(1, 2), -1)
  const byNovelty = T.scoreJudgment(even, 3, 1, w)
  assert.equal(byNovelty.pick, 'A')
  assert.ok(Math.abs(byNovelty.margin - 0.3) < 1e-9)
  assert.equal(byNovelty.overall_agrees, false)
  const breach = T.scoreJudgment({ ...even, evidence: 'A_much', hard_constraint_breach: 'A' }, 3, 0, w)
  assert.deepEqual([breach.pick, breach.margin, breach.by], ['B', -2, 'hard_constraint'])
  const tie = T.scoreJudgment(even, 2, 2, w)
  assert.deepEqual([tie.pick, tie.by], ['B', 'overall'])
})

test('relay output: failures keep their reason; JSON is found inside extra text; bad shapes are refused', () => {
  assert.deepEqual(T.parseRelay({ status: 'FAILED', note: 'codex timed out' }), { ok: false, reason: 'codex timed out' })
  const j = { evidence: 'A', demand: 'even', feasibility: 'B', fit: 'even', hard_constraint_breach: 'none', overall: 'A', reason: 'Clear pain.' }
  const ok = T.parseRelay({ status: 'OK', raw_output: `Here it is:\n${JSON.stringify(j)}\nDone.` })
  assert.equal(ok.ok, true)
  assert.equal(ok.judgment.overall, 'A')
  const bad = T.parseRelay({ status: 'OK', raw_output: JSON.stringify({ ...j, overall: 'C' }) })
  assert.deepEqual(bad, { ok: false, reason: 'the Codex output did not match the judgment schema' })
})

test('votes and standings: a two-way tie between ideas that met goes to the head-to-head winner', () => {
  assert.deepEqual(T.decideVotes('a', 'b', ['a', 'b']).draw, true)
  assert.equal(T.decideVotes('a', 'b', ['a', 'a', 'b']).winner, 'a')
  const m = (x, y, winner) => ({ x, y, winner, draw: false, votes: { [x]: winner === x ? 2 : 0, [y]: winner === y ? 2 : 0 } })
  const matches = [m('a', 'b', 'b'), m('a', 'c', 'a'), m('c', 'e', 'c'), m('c', 'f', 'c'), m('b', 'f', 'f'), m('f', 'd', 'f'), m('c', 'd', 'c')]
  const ids = ['a', 'b', 'c', 'd', 'e', 'f']
  const seedRank = { a: 0, b: 1, c: 2, d: 3, e: 4, f: 5 }
  const table = T.standings(ids, seedRank, matches, [], 1)
  const row = Object.fromEntries(table.map((s) => [s.id, s]))
  assert.equal(row.a.points, 1)
  assert.equal(row.b.points, 1)
  assert.ok(row.a.buchholz > row.b.buchholz, 'a has the stronger opponents')
  assert.ok(row.b.rank < row.a.rank, 'b beat a, so b ranks above a')
  assert.equal(row.b.tie_note, 'tied on points; head-to-head')
})

test('Codex counts as down after 3 failures from the start or 4 in a row; a dead relay is not an attempt', () => {
  const j = (slot, winner, extra) => Object.assign({ slot, seat: 'codex', winner }, extra)
  assert.equal(T.codexDown([{ index: 1, judgments: [j(1, null), j(2, null)] }, { index: 2, judgments: [j(1, null)] }]).down, true)
  const later = [{ index: 1, judgments: [j(1, 'a')] }, { index: 2, judgments: [j(1, null), j(2, null)] }, { index: 3, judgments: [j(1, null), j(2, null)] }]
  assert.match(T.codexDown(later).why, /last 4/)
  const died = [{ index: 1, judgments: [j(1, null, { relay_died: true }), j(2, null, { relay_died: true }), j(3, null)] }]
  assert.equal(T.codexDown(died).down, false)
})

test('novelty: the nearest surviving match sets it; missing searches cap it at 2', () => {
  const complete = T.searchCoverage([
    { source: 'products_web', ok: true }, { source: 'products_web', ok: true }, { source: 'product_hunt', ok: true },
    { source: 'app_stores', ok: true }, { source: 'github', ok: true }, { source: 'papers', ok: true }, { source: 'papers', ok: true },
  ])
  assert.equal(complete.complete, true)
  assert.equal(T.noveltyFrom([], complete).value, 3)
  const partial = T.searchCoverage([{ source: 'products_web', ok: true }])
  const capped = T.noveltyFrom([], partial)
  assert.deepEqual([capped.value, capped.capped], [2, true])
  const near = T.noveltyFrom([{ ref: 'P1', kind: 'product', name: 'Rival', url: 'https://example.com', distance: 1 }], complete)
  assert.deepEqual([near.value, near.nearest], [1, 'P1'])
})

test('merges keep the idea with the strongest basis and pool the links', () => {
  const ideas = [
    { id: 'A', title: 'Photo log', pitch: 'p', basis: { type: 'argument', text: 'An argument.', links: ['https://example.com/1'] } },
    { id: 'B', title: 'Photo diary', pitch: 'p', basis: { type: 'evidence', text: 'Complaints.', links: ['https://example.com/2'] } },
    { id: 'C', title: 'Other', pitch: 'p' },
  ]
  const r = T.applyMerges(ideas, [{ ids: ['A', 'B'], reason: 'same product' }])
  assert.deepEqual(r.errors, [])
  assert.deepEqual(r.merges, [{ kept: 'B', absorbed: ['A'], reason: 'same product' }])
  assert.deepEqual(r.field.map((x) => x.id), ['B', 'C'])
  assert.deepEqual(r.field[0].basis.links, ['https://example.com/2', 'https://example.com/1'])
  assert.match(T.applyMerges(ideas, [{ ids: ['A', 'Z'], reason: 'x' }]).errors[0], /Z is not in ideas\.json/)
})

test('the judge prompt carries no idea IDs, scores, clusters, frames or model names', () => {
  const card = (title) => T.judgeCard({
    id: 'IDEA-7', title, pitch: 'Timestamped move-out photos.', basis_type: 'evidence', basis_text: 'Renters report deductions.',
    cluster: 'evidence tools', frame: 'regulator', scores: { weighted: 7.25 },
    kept: { basis: [{ url: 'https://example.com/thread', status: 'verified' }], products: [], papers: [], demand: [] },
    searches_complete: true, missing_searches: [], novelty_distance: 2, novelty_basis: 'no close match',
    feasibility: { key_risk: 'landlords ignore it', cheapest_test: 'ask ten renters' },
  })
  const prompt = T.judgePrompt(T.briefText('Renters lose deposits.', 'HARD: no hardware', ''), card('Photo log'), card('Photo diary'))
  for (const hidden of ['IDEA-7', 'evidence tools', 'regulator', '7.25']) assert.ok(!prompt.includes(hidden), hidden)
  assert.doesNotMatch(prompt, /codex|claude|gpt|gemini|openai|anthropic|tournament|\bround\b|standing/i)
})

test('the Codex judge command is read-only, isolated, time-limited and starts in an empty folder', () => {
  const f = { schema: '/r/s.json', out: '/r/o.json', prompt: '/r/p.txt', log: '/r/l.log' }
  const cmd = T.codexCommand(f, cfgOf({ codex_mcp_off: ['alpha', 'beta-2'] }))
  assert.ok(cmd.includes(`codex exec -s read-only --skip-git-repo-check --ephemeral ${T.CODEX_ISOLATION}`))
  assert.ok(cmd.includes('-c mcp_servers.alpha.enabled=false -c mcp_servers.beta-2.enabled=false'))
  assert.ok(cmd.includes('W=$(mktemp -d') && cmd.includes('-C "$W"'))
  assert.ok(cmd.includes(`perl -e '`) && cmd.includes(`' ${T.DEFAULTS.codex_timeout_s} codex exec`))
  assert.ok(!/ -m /.test(cmd), 'no model unless one is set')
  assert.match(T.codexCommand(f, cfgOf({ codex_model: 'example-model' })), / -m example-model /)
})

test('helper smoke writes the relays exact command with the configured servers off', () => {
  const run = fs.mkdtempSync(path.join(os.tmpdir(), 'tournament-test-'))
  try {
    const tdir = path.join(run, '.tournament', 't1')
    fs.mkdirSync(tdir, { recursive: true })
    fs.writeFileSync(path.join(tdir, 'inputs.json'), JSON.stringify({ config: { codex_mcp_off: ['alpha'] } }))
    const r = T.cli(['smoke', run, 't1'], fs)
    assert.equal(r.code, 0, r.out)
    const sh = fs.readFileSync(path.join(tdir, 'codex', 'smoke.sh'), 'utf8')
    assert.ok(sh.includes(T.CODEX_ISOLATION))
    assert.ok(sh.includes('-c mcp_servers.alpha.enabled=false'))
    assert.ok(fs.readFileSync(path.join(tdir, 'codex', 'smoke.prompt.txt'), 'utf8').includes('=== IDEA A ==='))
    assert.equal(T.cli(['smoke', run, 'bad tag'], fs).code, 1)
  } finally {
    fs.rmSync(run, { recursive: true, force: true })
  }
})
