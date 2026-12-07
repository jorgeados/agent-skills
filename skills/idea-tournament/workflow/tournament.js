export const meta = {
  name: 'idea-tournament',
  description: 'Prior-art check (searches plus a citation check per idea) and a Swiss pairwise tournament over a field of ideas; returns the four output files as text',
  whenToUse: 'Run only by the idea-tournament skill, with scriptPath and the args object its helper writes to args.json (references/workflow-args.md). Without valid args it returns an error and spawns no agents.',
  phases: [
    { title: 'Prior art', detail: 'one searcher per idea, then a fresh citation checker per idea', model: 'opus' },
    { title: 'Tournament', detail: 'Swiss rounds; each match judged twice with positions swapped, and a judge from the other model family breaks a split', model: 'opus' },
  ],
}

const A = typeof args === 'string' ? JSON.parse(args) : args

// ==== PURE-BLOCK-START ====
// Plain logic, text builders and the skill's local helper commands. Nothing in
// this block calls agent(), log() or phase(), or reads args or A. The skill's
// helper and the tests cut out the lines between the two marker lines and run
// them with node, so the block must stay self-contained. The helper commands
// (cli) get the file system passed in as io; the workflow never calls them.

const DEFAULTS = {
  rounds: 0, // 0 = defaultRounds(n)
  top_k: 7,
  codex: true,
  codex_every: 3, // Codex judges every match whose number is a multiple of this; 0 = none by count
  codex_final_round: true, // Codex judges every match of the last round
  codex_effort: 'medium',
  codex_timeout_s: 480,
  codex_model: '', // '' = the model set in ~/.codex/config.toml
  codex_mcp_off: [], // Codex MCP server names to switch off for every Codex judge
  confidential: false, // searchers keep the idea's own wording out of every query
  bye_points: 1,
  max_ideas: 48,
  weights: { evidence: 0.25, demand: 0.25, feasibility: 0.2, novelty: 0.15, fit: 0.15 },
}

const CRITERIA = [
  {
    key: 'evidence', label: 'Problem evidence', judged: true,
    text: 'how strong the evidence is that the problem this idea solves is real and painful. First-hand complaints with links beat an argument, and an argument beats nothing. An idea aimed at pains the brief documents beats one that is not.',
  },
  {
    key: 'demand', label: 'Demand signal', judged: true,
    text: 'signs that people would pay for it or switch to it: people already paying for nearby products, review counts, upvotes, waitlists, and how large or desperate the target group is.',
  },
  {
    key: 'feasibility', label: 'Feasibility', judged: true,
    text: 'whether a small team can build a working first version with technology and data that exist today. Weigh each idea\'s key risk and how cheaply that risk can be tested.',
  },
  {
    key: 'novelty', label: 'Novelty distance', judged: false,
    text: 'computed from the two novelty distances, never rated by a judge: a gap of 2 or more counts as clearly stronger, a gap of 1 as somewhat stronger.',
  },
  {
    key: 'fit', label: 'Fit with the user\'s constraints', judged: true,
    text: 'fit with the user constraints in the brief. With no constraints stated, rate fit even unless one idea needs far more money, people or time than the other.',
  },
]
const CRITERIA_KEYS = CRITERIA.map((c) => c.key)
const JUDGED = CRITERIA.filter((c) => c.judged)
const JUDGED_KEYS = JUDGED.map((c) => c.key)
const SHORT = { evidence: 'ev', demand: 'de', feasibility: 'fe', fit: 'fi', novelty: 'nov' }
const PREF = { A_much: 2, A: 1, even: 0, B: -1, B_much: -2 }
const PREF_NAMES = Object.keys(PREF)
const BREACH = ['none', 'A', 'B', 'both']
const CHECK_STATUSES = ['verified', 'mismatch', 'not_found', 'unreachable']
const SOURCE_MIN = { products_web: 2, product_hunt: 1, app_stores: 1, github: 1, papers: 2 }
const TOOL_KEYS = ['exa_search', 'exa_advanced', 'alphaxiv_search', 'hf_paper_search', 'openalex_search', 'openalex_resolve']
const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max']
const OUTPUT_FILES = ['prior-art.json', 'prior-art.md', 'tournament.md', 'shortlist.md']
const SETTLE_STATUSES = ['verified', 'unreachable', 'not_found', 'mismatch']
// One isolated Codex judgment at medium effort used 14,101 tokens on a 3.6 KB
// judgment prompt (gpt-6.1-sol, 2026-10-25; 25,438 before isolation). Live
// cards list more matches and links, so a live call may cost somewhat more.
const CODEX_TOKENS_PER_CALL = 14000
// The Workflow tool stops a run at 1,000 agents. agentCeiling is the worst
// case: 2 agents per idea and 3 per match (every match splits), plus one
// retry per idea and per match.
const AGENT_CAP = 1000
function agentCeiling(n, rounds) { return 3 * n + 4 * rounds * Math.floor(n / 2) }

const NOVELTY_RUBRIC = [
  '0 = already exists: it does the same job for the same user by the same core mechanism, so a user could use it today instead of the idea.',
  '1 = minor variant: same job, same user and same mechanism; it differs only in a feature, platform, price, polish or execution. A paper or prototype that shows the same mechanism for the same job, with nothing people can use today, is a 1.',
  '2 = meaningfully different on exactly one axis: who it serves, the job it does, the core mechanism, or the business or distribution model.',
  '3 = no close match: it differs on two or more of those axes, or is only loosely related.',
]
const NOVELTY_RULE = 'Each match\'s distance is the lower of two ratings: the searcher\'s, and the citation checker\'s own rating from the match\'s page. An idea\'s novelty distance is the smallest distance among its matches that survived the citation check. With no surviving match after the required searches it is 3. When a required search did not run, it is capped at 2.'

const PREF_ENUM = { type: 'string', enum: PREF_NAMES }
const JUDGE_SCHEMA = {
  type: 'object',
  properties: {
    evidence: PREF_ENUM,
    demand: PREF_ENUM,
    feasibility: PREF_ENUM,
    fit: PREF_ENUM,
    hard_constraint_breach: { type: 'string', enum: BREACH },
    overall: { type: 'string', enum: ['A', 'B'] },
    reason: { type: 'string' },
  },
  required: ['evidence', 'demand', 'feasibility', 'fit', 'hard_constraint_breach', 'overall', 'reason'],
  additionalProperties: false,
}

const RELAY_SCHEMA = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['OK', 'FAILED'] },
    raw_output: { type: 'string', description: 'The exact contents of the Codex output file; "" when FAILED.' },
    exit_code: { type: 'integer', description: 'The number the command printed after exit=; -1 when it printed none.' },
    note: { type: 'string', description: 'Empty when OK; otherwise the last lines of the Codex log, with secrets removed.' },
  },
  required: ['status', 'raw_output', 'exit_code', 'note'],
}

const DISTANCE = { type: 'integer', minimum: 0, maximum: 3 }
const PRIOR_ART_SCHEMA = {
  type: 'object',
  properties: {
    products: {
      type: 'array', maxItems: 3,
      items: {
        type: 'object',
        properties: { name: { type: 'string' }, url: { type: 'string' }, distance: DISTANCE, difference: { type: 'string' } },
        required: ['name', 'url', 'distance', 'difference'],
      },
    },
    papers: {
      type: 'array', maxItems: 3,
      items: {
        type: 'object',
        properties: {
          title: { type: 'string' }, first_author: { type: 'string' },
          year: { type: 'integer', description: '0 when unknown' }, url: { type: 'string' },
          distance: DISTANCE, difference: { type: 'string' },
        },
        required: ['title', 'first_author', 'year', 'url', 'distance', 'difference'],
      },
    },
    feasibility: {
      type: 'object',
      properties: { key_risk: { type: 'string' }, cheapest_test: { type: 'string' } },
      required: ['key_risk', 'cheapest_test'],
    },
    demand_signals: {
      type: 'array', maxItems: 3,
      items: { type: 'object', properties: { signal: { type: 'string' }, url: { type: 'string' } }, required: ['signal', 'url'] },
    },
    searches: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          source: { type: 'string', enum: Object.keys(SOURCE_MIN).concat(['other']) },
          tool: { type: 'string' }, query: { type: 'string' },
          results: { type: 'integer', minimum: 0 }, ok: { type: 'boolean' },
        },
        required: ['source', 'tool', 'query', 'results', 'ok'],
      },
    },
    notes: { type: 'string' },
  },
  required: ['products', 'papers', 'feasibility', 'demand_signals', 'searches', 'notes'],
}

const CHECK_SCHEMA = {
  type: 'object',
  properties: {
    items: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          ref: { type: 'string' },
          status: { type: 'string', enum: CHECK_STATUSES },
          note: { type: 'string' },
          actual_title: { type: 'string', description: 'What the link really shows, for a mismatch' },
          distance: { type: 'integer', minimum: 0, maximum: 3, description: 'P and A refs you could see: your own distance rating; leave out otherwise' },
        },
        required: ['ref', 'status', 'note'],
      },
    },
  },
  required: ['items'],
}

// ---- small text helpers ----
function oneLine(s) { return String(s == null ? '' : s).replace(/\s+/g, ' ').trim() }
function cell(s) { return oneLine(s).replace(/\|/g, '\\|') }
function safeUrl(u) { return String(u || '').trim().replace(/ /g, '%20').replace(/\(/g, '%28').replace(/\)/g, '%29').replace(/\|/g, '%7C') }
function mdLink(text, url) { return url ? `[${cell(text).replace(/[[\]]/g, '') || 'link'}](${safeUrl(url)})` : cell(text) }
function signed(n) { const v = Math.round(n * 100) / 100; return (v > 0 ? '+' : '') + v.toFixed(2) }
function signedInt(n) { return (n > 0 ? '+' : '') + n }
function plural(n, one, many) { return `${n} ${n === 1 ? one : many}` }
function seatName(seat) { return seat === 'codex' ? 'Codex' : seat === 'claude-sub' ? 'Claude (in place of Codex)' : 'Claude' }
function judgeName(seat) { return seat === 'codex' ? 'Codex judge' : seat === 'claude-sub' ? 'Claude judge (in place of Codex)' : 'Claude judge' }
function fileText(lines) { return lines.join('\n').replace(/\n{3,}/g, '\n\n').replace(/\s+$/, '') + '\n' }
function countLines(text) { return (String(text).match(/\n/g) || []).length }
function stripSlash(p) { return String(p == null ? '' : p).replace(/\/+$/, '') }

// ---- config and args ----
function resolveConfig(input) {
  const src = input && typeof input === 'object' && !Array.isArray(input) ? input : {}
  const errors = []
  for (const k of Object.keys(src)) {
    if (!Object.prototype.hasOwnProperty.call(DEFAULTS, k)) errors.push(`config.${k} is not a setting (${Object.keys(DEFAULTS).join(', ')})`)
  }
  const c = Object.assign({}, DEFAULTS, src)
  c.weights = Object.assign({}, DEFAULTS.weights, src.weights && typeof src.weights === 'object' && !Array.isArray(src.weights) ? src.weights : {})
  c.codex_mcp_off = Array.isArray(c.codex_mcp_off) ? c.codex_mcp_off.slice() : c.codex_mcp_off
  const intIn = (k, lo, hi) => {
    if (!Number.isInteger(c[k]) || c[k] < lo || c[k] > hi) errors.push(`config.${k} must be a whole number from ${lo} to ${hi}`)
  }
  intIn('rounds', 0, 20)
  intIn('top_k', 1, 64)
  intIn('codex_every', 0, 1000)
  intIn('codex_timeout_s', 60, 580)
  intIn('max_ideas', 2, 64)
  for (const k of ['codex', 'codex_final_round', 'confidential']) if (typeof c[k] !== 'boolean') errors.push(`config.${k} must be true or false`)
  if (!EFFORTS.includes(c.codex_effort)) errors.push(`config.codex_effort must be one of ${EFFORTS.join(', ')}`)
  if (typeof c.codex_model !== 'string' || (c.codex_model && !/^[A-Za-z0-9._-]{1,64}$/.test(c.codex_model))) errors.push('config.codex_model must be a plain model name, or "" for the Codex default')
  if (!Array.isArray(c.codex_mcp_off) || c.codex_mcp_off.length > 32 || !c.codex_mcp_off.every((n) => typeof n === 'string' && /^[A-Za-z0-9_-]{1,64}$/.test(n))) {
    errors.push('config.codex_mcp_off must be a list of up to 32 server names made of letters, digits, - and _')
  }
  if (c.bye_points !== 0.5 && c.bye_points !== 1) errors.push('config.bye_points must be 0.5 or 1')
  for (const k of Object.keys(c.weights)) if (!CRITERIA_KEYS.includes(k)) errors.push(`config.weights.${k} is not a criterion (${CRITERIA_KEYS.join(', ')})`)
  let sum = 0
  for (const k of CRITERIA_KEYS) {
    const w = c.weights[k]
    if (typeof w !== 'number' || !(w >= 0) || !isFinite(w)) errors.push(`config.weights.${k} must be a number of 0 or more`)
    else sum += w
  }
  if (!errors.length && sum <= 0) errors.push('config.weights must not all be zero')
  if (!errors.length) for (const k of CRITERIA_KEYS) c.weights[k] = c.weights[k] / sum
  return { cfg: c, errors }
}

function validateArgs(a) {
  if (!a || typeof a !== 'object' || Array.isArray(a)) {
    return { errors: ['args must be an object; see references/workflow-args.md'], cfg: resolveConfig({}).cfg, ideas: [] }
  }
  const { cfg, errors } = resolveConfig(a.config)
  if (a.config != null && (typeof a.config !== 'object' || Array.isArray(a.config))) errors.push('config must be an object')
  if (typeof a.run !== 'string' || !a.run.startsWith('/')) errors.push('run must be an absolute path')
  else if (/['\n\r]/.test(a.run)) errors.push('run must not contain a single quote or a line break')
  if (typeof a.run_tag !== 'string' || !/^[A-Za-z0-9_-]{1,40}$/.test(a.run_tag)) errors.push('run_tag must be 1 to 40 letters, digits, - or _')
  if (typeof a.date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(a.date)) errors.push('date must be YYYY-MM-DD')
  if (typeof a.problem !== 'string' || !a.problem.trim()) errors.push('problem must be a non-empty string')
  for (const k of ['title', 'constraints', 'evidence_summary']) if (a[k] != null && typeof a[k] !== 'string') errors.push(`${k} must be a string`)
  for (const k of ['merges', 'not_entered']) if (a[k] != null && !Array.isArray(a[k])) errors.push(`${k} must be an array`)
  if (a.evidence_check != null && (typeof a.evidence_check !== 'object' || Array.isArray(a.evidence_check))) errors.push('evidence_check must be an object')
  if (a.tools != null) {
    if (typeof a.tools !== 'object' || Array.isArray(a.tools)) errors.push('tools must be an object')
    else {
      for (const [k, v] of Object.entries(a.tools)) {
        if (!TOOL_KEYS.includes(k)) errors.push(`tools.${k} is not a known key (${TOOL_KEYS.join(', ')})`)
        else if (v != null && v !== '' && (typeof v !== 'string' || !/^[A-Za-z0-9_.:-]{1,160}$/.test(v))) errors.push(`tools.${k} must be a tool name`)
      }
    }
  }
  const ideas = Array.isArray(a.ideas) ? a.ideas : null
  if (!ideas) errors.push('ideas must be an array')
  else {
    if (ideas.length < 2) errors.push('ideas needs at least 2 items')
    if (ideas.length > cfg.max_ideas) errors.push(`ideas has ${ideas.length} items; the limit is ${cfg.max_ideas}`)
    const seen = {}
    ideas.forEach((x, i) => {
      if (!x || typeof x !== 'object') { errors.push(`ideas[${i}] is not an object`); return }
      if (typeof x.id !== 'string' || !/^[A-Za-z0-9_-]{1,16}$/.test(x.id)) errors.push(`ideas[${i}].id must be 1 to 16 letters, digits, - or _`)
      else if (seen[x.id]) errors.push(`duplicate idea id ${x.id}`)
      else seen[x.id] = true
      if (typeof x.title !== 'string' || !x.title.trim()) errors.push(`ideas[${i}].title is empty`)
      if (typeof x.pitch !== 'string' || !x.pitch.trim()) errors.push(`ideas[${i}].pitch is empty`)
      if (x.basis != null && (typeof x.basis !== 'object' || Array.isArray(x.basis))) errors.push(`ideas[${i}].basis must be an object`)
    })
  }
  if (!errors.length) {
    const rounds = roundsFor(ideas.length, cfg)
    const worst = agentCeiling(ideas.length, rounds)
    if (worst > AGENT_CAP) {
      let fit = 0
      for (let r = rounds - 1; r >= 1 && !fit; r -= 1) if (agentCeiling(ideas.length, r) <= AGENT_CAP) fit = r
      errors.push(`${ideas.length} ideas over ${rounds} rounds could need ${worst} agents, more than the Workflow tool's limit of ${AGENT_CAP} per run; ${fit ? `set config.rounds to ${fit} or fewer` : 'enter fewer ideas'}`)
    }
  }
  return { errors, cfg, ideas: ideas || [] }
}

// ---- rounds, seeds and cost ----
function ceilLog2(n) { let k = 0; while (2 ** k < n) k += 1; return k }
function maxRounds(n) { return n < 2 ? 0 : (n % 2 === 0 ? n - 1 : n) }
function defaultRounds(n) { return n < 2 ? 0 : Math.min(ceilLog2(n) + 1, maxRounds(n)) }
function roundsFor(n, cfg) { return cfg.rounds > 0 ? Math.min(cfg.rounds, maxRounds(n)) : defaultRounds(n) }

function seedOrder(ideas) {
  return ideas
    .map((x, i) => {
      const w = x.scores && typeof x.scores.weighted === 'number' && isFinite(x.scores.weighted) ? x.scores.weighted : -1
      return { id: x.id, w, i }
    })
    .sort((a, b) => (b.w - a.w) || (a.i - b.i))
    .map((x) => x.id)
}

// Keep k ideas while keeping every cluster in play: each cluster's best idea
// by seed, then each cluster's second best, and so on.
function capField(ideas, k) {
  const byId = {}
  ideas.forEach((x) => { byId[x.id] = x })
  const clusters = []
  const queue = {}
  for (const id of seedOrder(ideas)) {
    const c = oneLine(byId[id].cluster) || '(no cluster)'
    if (!queue[c]) { queue[c] = []; clusters.push(c) }
    queue[c].push(id)
  }
  const out = []
  while (out.length < k && clusters.some((c) => queue[c].length)) {
    for (const c of clusters) {
      if (out.length >= k) break
      if (queue[c].length) out.push(queue[c].shift())
    }
  }
  return out
}

function judgeSeat(index, round, totalRounds, cfg) {
  if (!cfg.codex) return 'claude'
  if (cfg.codex_final_round && round === totalRounds) return 'codex'
  if (cfg.codex_every > 0 && index % cfg.codex_every === 0) return 'codex'
  return 'claude'
}
function otherSeat(seat, cfg) { return seat === 'codex' ? 'claude' : (cfg.codex ? 'codex' : 'claude') }

// Codex counts as down when its first 3 or more attempts all failed, or when
// its last 4 attempts failed in a row. Checked only between rounds, from
// recorded results in match and slot order, so a resumed run decides the same.
// A slot whose relay agent died is not a Codex attempt: Codex never ran.
function codexDown(matches) {
  const attempts = []
  const ordered = matches.slice().sort((p, q) => p.index - q.index)
  for (const m of ordered) {
    for (const j of (m.judgments || []).slice().sort((p, q) => p.slot - q.slot)) {
      if (j.relay_died) continue
      if (j.seat === 'codex' || j.seat === 'claude-sub') attempts.push(j.seat === 'codex' && !!j.winner)
    }
  }
  const worked = attempts.filter(Boolean).length
  if (attempts.length >= 3 && worked === 0) return { down: true, why: `Codex failed on all ${attempts.length} judgments it was given` }
  const recent = attempts.slice(-4)
  if (recent.length === 4 && !recent.some(Boolean)) return { down: true, why: 'Codex failed on its last 4 judgments in a row' }
  return { down: false, why: '' }
}

function estimateCost(n, cfgInput) {
  const cfg = resolveConfig(cfgInput).cfg
  const rounds = roundsFor(n, cfg)
  const perRound = Math.floor(n / 2)
  const matches = rounds * perRound
  let codexMatches = 0
  let index = 0
  for (let r = 1; r <= rounds; r += 1) {
    for (let p = 0; p < perRound; p += 1) {
      index += 1
      if (judgeSeat(index, r, rounds, cfg) === 'codex') codexMatches += 1
    }
  }
  const claudeMatches = matches - codexMatches
  const callsMin = 2 * codexMatches
  const callsMax = 2 * codexMatches + (cfg.codex ? claudeMatches : 0)
  return {
    ideas: n,
    rounds,
    matches,
    codex_matches: codexMatches,
    agents_min: 2 * n + 2 * matches,
    agents_max: 2 * n + 3 * matches,
    codex_calls_min: callsMin,
    codex_calls_max: callsMax,
    codex_tokens_min: callsMin * CODEX_TOKENS_PER_CALL,
    codex_tokens_max: callsMax * CODEX_TOKENS_PER_CALL,
  }
}

// ---- Swiss pairing ----
function hasMet(met, a, b) { return !!(met[a] && met[a].includes(b)) }

function pairingOrder(ids, points, seedRank) {
  return ids.slice().sort((a, b) => (points[b] - points[a]) || (seedRank[a] - seedRank[b]))
}

// Depth-first search for a perfect matching of pool, best-placed first.
// Strict mode never pairs ideas that have met; loose mode allows it but tries
// new opponents first. Returns null when the step limit runs out.
function matchPool(pool, met, allowRematch, limit) {
  const n = pool.length
  const used = new Array(n).fill(false)
  const pairs = []
  let steps = 0
  const rec = () => {
    steps += 1
    if (steps > limit) return false
    let i = 0
    while (i < n && used[i]) i += 1
    if (i === n) return true
    used[i] = true
    const options = []
    for (let j = i + 1; j < n; j += 1) {
      if (used[j]) continue
      if (!allowRematch && hasMet(met, pool[i], pool[j])) continue
      options.push(j)
    }
    if (allowRematch) options.sort((x, y) => (Number(hasMet(met, pool[i], pool[x])) - Number(hasMet(met, pool[i], pool[y]))) || (x - y))
    for (const j of options) {
      used[j] = true
      pairs.push([pool[i], pool[j]])
      if (rec()) return true
      pairs.pop()
      used[j] = false
      if (steps > limit) break
    }
    used[i] = false
    return false
  }
  return rec() ? pairs.slice() : null
}

function pairPool(pool, met, round, limit, strictOnly) {
  if (round === 1) {
    const half = pool.length / 2
    const pairs = []
    for (let i = 0; i < half; i += 1) pairs.push([pool[i], pool[half + i]])
    return { pairs, rematches: pairs.filter(([a, b]) => hasMet(met, a, b)).length }
  }
  const strict = matchPool(pool, met, false, limit)
  if (strict) return { pairs: strict, rematches: 0 }
  if (strictOnly) return null
  const loose = matchPool(pool, met, true, limit * 10)
  if (!loose) throw new Error('pairing failed: no matching found within the step limit')
  return { pairs: loose, rematches: loose.filter(([a, b]) => hasMet(met, a, b)).length }
}

// order: ids sorted for pairing (round 1: seed order; later: pairingOrder()).
// Odd field: the lowest-placed idea without a bye sits out; if that leaves no
// rematch-free pairing, the next one up is tried, and so on.
function pairRound(order, met, hadBye, round, limit) {
  const max = limit || 200000
  if (order.length % 2 === 0) return Object.assign({ bye: null }, pairPool(order, met, round, max, false))
  const fromBottom = order.slice().reverse()
  const fresh = fromBottom.filter((id) => !hadBye[id])
  const candidates = fresh.length ? fresh : fromBottom
  for (const bye of candidates) {
    const r = pairPool(order.filter((id) => id !== bye), met, round, max, true)
    if (r) return Object.assign({ bye }, r)
  }
  return Object.assign({ bye: candidates[0] }, pairPool(order.filter((id) => id !== candidates[0]), met, round, max, false))
}

// ---- judging and scoring ----
function clampDistance(d) { return typeof d === 'number' && isFinite(d) ? Math.max(0, Math.min(3, Math.round(d))) : 0 }

function noveltyPref(ndA, ndB) {
  const d = ndA - ndB
  if (d >= 2) return 2
  if (d <= -2) return -2
  return d
}

function validJudgment(j) {
  if (!j || typeof j !== 'object') return false
  for (const k of JUDGED_KEYS) if (!Object.prototype.hasOwnProperty.call(PREF, j[k])) return false
  if (!BREACH.includes(j.hard_constraint_breach)) return false
  if (j.overall !== 'A' && j.overall !== 'B') return false
  return typeof j.reason === 'string' && j.reason.trim().length > 0
}

// The winner of one judgment comes from the weighted criteria. A is the idea
// shown first. The margin is from A's side: positive means A wins.
function scoreJudgment(j, ndA, ndB, weights) {
  const edge = { novelty: noveltyPref(ndA, ndB) }
  for (const k of JUDGED_KEYS) edge[k] = PREF[j[k]]
  if (j.hard_constraint_breach === 'A') return { pick: 'B', margin: -2, by: 'hard_constraint', edge, overall_agrees: j.overall === 'B' }
  if (j.hard_constraint_breach === 'B') return { pick: 'A', margin: 2, by: 'hard_constraint', edge, overall_agrees: j.overall === 'A' }
  let m = 0
  for (const k of CRITERIA_KEYS) m += weights[k] * edge[k]
  m = Math.round(m * 1e6) / 1e6
  if (m > 0) return { pick: 'A', margin: m, by: 'weights', edge, overall_agrees: j.overall === 'A' }
  if (m < 0) return { pick: 'B', margin: m, by: 'weights', edge, overall_agrees: j.overall === 'B' }
  return { pick: j.overall, margin: 0, by: 'overall', edge, overall_agrees: true }
}

function parseRelay(relay) {
  if (!relay || typeof relay !== 'object') return { ok: false, reason: 'the relay agent returned nothing' }
  if (relay.status !== 'OK') {
    const why = oneLine(relay.note) || `codex exited with ${relay.exit_code}`
    return { ok: false, reason: why.slice(0, 200) }
  }
  const raw = String(relay.raw_output || '').trim()
  let j = null
  try { j = JSON.parse(raw) } catch (e) {
    const a = raw.indexOf('{')
    const b = raw.lastIndexOf('}')
    try { j = a >= 0 && b > a ? JSON.parse(raw.slice(a, b + 1)) : null } catch (e2) { j = null }
  }
  if (!j) return { ok: false, reason: 'the Codex output was not JSON' }
  if (!validJudgment(j)) return { ok: false, reason: 'the Codex output did not match the judgment schema' }
  return { ok: true, judgment: j }
}

function decideVotes(x, y, winners) {
  const vx = winners.filter((w) => w === x).length
  const vy = winners.filter((w) => w === y).length
  const votes = {}
  votes[x] = vx
  votes[y] = vy
  if (vx > vy) return { winner: x, loser: y, draw: false, votes }
  if (vy > vx) return { winner: y, loser: x, draw: false, votes }
  return { winner: null, loser: null, draw: true, votes }
}

function headToHead(matches, p, q) {
  let h = 0
  for (const m of matches) {
    const pair = (m.x === p && m.y === q) || (m.x === q && m.y === p)
    if (!pair || m.draw) continue
    h += m.winner === p ? 1 : -1
  }
  return h
}

// Final ranking: Swiss points; a two-way tie between ideas that met goes to
// the head-to-head winner; otherwise Buchholz, then vote margin, then seed.
function standings(ids, seedRank, matches, byes, byePoints) {
  const s = {}
  for (const id of ids) s[id] = { id, points: 0, wins: 0, losses: 0, draws: 0, byes: 0, opponents: [], margin: 0, buchholz: 0, tie_note: '' }
  for (const b of byes) if (s[b.id]) { s[b.id].points += byePoints; s[b.id].byes += 1 }
  for (const m of matches) {
    const a = s[m.x]
    const b = s[m.y]
    if (!a || !b) continue
    a.opponents.push(m.y)
    b.opponents.push(m.x)
    const vx = (m.votes && m.votes[m.x]) || 0
    const vy = (m.votes && m.votes[m.y]) || 0
    a.margin += vx - vy
    b.margin += vy - vx
    if (m.draw) { a.points += 0.5; b.points += 0.5; a.draws += 1; b.draws += 1 }
    else if (m.winner === m.x) { a.points += 1; a.wins += 1; b.losses += 1 }
    else { b.points += 1; b.wins += 1; a.losses += 1 }
  }
  for (const id of ids) s[id].buchholz = s[id].opponents.reduce((t, o) => t + s[o].points, 0)
  const sorted = ids.slice().sort((p, q) => (s[q].points - s[p].points) || (s[q].buchholz - s[p].buchholz) || (s[q].margin - s[p].margin) || (seedRank[p] - seedRank[q]))
  let i = 0
  while (i < sorted.length) {
    let j = i
    while (j + 1 < sorted.length && s[sorted[j + 1]].points === s[sorted[i]].points) j += 1
    if (j === i + 1) {
      const p = sorted[i]
      const q = sorted[i + 1]
      const h = headToHead(matches, p, q)
      if (h !== 0) {
        if (h < 0) { sorted[i] = q; sorted[i + 1] = p }
        s[p].tie_note = 'tied on points; head-to-head'
        s[q].tie_note = 'tied on points; head-to-head'
      } else {
        s[p].tie_note = 'tied on points; Buchholz, margin, seed'
        s[q].tie_note = 'tied on points; Buchholz, margin, seed'
      }
    } else if (j > i) {
      for (let k = i; k <= j; k += 1) s[sorted[k]].tie_note = `${j - i + 1}-way tie; Buchholz, margin, seed`
    }
    i = j + 1
  }
  return sorted.map((id, k) => Object.assign({ rank: k + 1, seed: seedRank[id] }, s[id]))
}

// ---- prior art: refs, statuses, novelty ----
function labelOf(x) {
  if (x.kind === 'product') return x.name || x.url
  if (x.kind === 'paper') return `${x.title} (${x.first_author || 'unknown author'}, ${x.year || 'n.d.'})`
  if (x.kind === 'demand') return x.signal || x.url
  return x.url
}

function assignRefs(idea, found) {
  const products = (found.products || []).slice(0, 3).map((p, i) => ({
    ref: `P${i + 1}`, kind: 'product', name: oneLine(p.name), url: oneLine(p.url),
    distance: clampDistance(p.distance), difference: oneLine(p.difference),
  }))
  const papers = (found.papers || []).slice(0, 3).map((p, i) => ({
    ref: `A${i + 1}`, kind: 'paper', title: oneLine(p.title), first_author: oneLine(p.first_author),
    year: Number.isInteger(p.year) ? p.year : 0, url: oneLine(p.url),
    distance: clampDistance(p.distance), difference: oneLine(p.difference),
  }))
  const links = (idea.basis && Array.isArray(idea.basis.links) ? idea.basis.links : [])
    .filter((u) => typeof u === 'string' && u.trim()).map((u) => u.trim())
  const basis = links.slice(0, 3).map((url, i) => ({ ref: `B${i + 1}`, kind: 'basis', url }))
  const extraBasis = links.slice(3)
  const demand = (found.demand_signals || []).slice(0, 3).map((d, i) => ({ ref: `D${i + 1}`, kind: 'demand', signal: oneLine(d.signal), url: oneLine(d.url) }))
  return { products, papers, basis, demand, extraBasis, all: [].concat(products, papers, basis, demand) }
}

function searchCoverage(searches) {
  const counts = {}
  for (const k of Object.keys(SOURCE_MIN)) counts[k] = 0
  for (const q of Array.isArray(searches) ? searches : []) {
    if (q && q.ok === true && Object.prototype.hasOwnProperty.call(counts, q.source)) counts[q.source] += 1
  }
  const missing = Object.keys(SOURCE_MIN).filter((k) => counts[k] < SOURCE_MIN[k])
  return { complete: missing.length === 0, counts, missing }
}

function noveltyFrom(kept, coverage) {
  let best = null
  for (const m of kept) {
    const d = clampDistance(m.distance)
    if (best === null || d < best.d) best = { d, m }
  }
  let value = best ? best.d : 3
  let basis = best
    ? `nearest match: ${best.m.kind} "${oneLine(labelOf(best.m))}", distance ${best.d}`
    : (coverage.complete ? 'no close match after the required searches' : 'no match found')
  let capped = false
  if (!coverage.complete && value > 2) {
    value = 2
    capped = true
    basis += `; capped at 2 because these required searches did not run in full: ${coverage.missing.join(', ')}`
  }
  return { value, basis, capped, nearest: best ? best.m.ref : null }
}

function ideaInfo(idea) {
  const b = idea.basis && typeof idea.basis === 'object' ? idea.basis : {}
  return {
    id: idea.id,
    title: oneLine(idea.title),
    pitch: oneLine(idea.pitch),
    cluster: oneLine(idea.cluster),
    merged_from: Array.isArray(idea.merged_from) ? idea.merged_from.filter((x) => typeof x === 'string') : [],
    basis_type: ['evidence', 'prior-art', 'argument'].includes(b.type) ? b.type : 'argument',
    basis_text: oneLine(b.text),
  }
}

function failedEntry(idea, reason) {
  return Object.assign(ideaInfo(idea), { status: 'failed', fail_reason: reason })
}

function validFound(f) {
  return !!(f && typeof f === 'object' && Array.isArray(f.products) && Array.isArray(f.papers) &&
    Array.isArray(f.searches) && f.feasibility && typeof f.feasibility === 'object')
}

function buildPriorArt(idea, found, refs, chk) {
  const checked = !!(chk && Array.isArray(chk.items))
  const byRef = {}
  if (checked) for (const it of chk.items) if (it && typeof it.ref === 'string') byRef[it.ref.trim()] = it
  const stamp = (x) => {
    const it = byRef[x.ref]
    const status = it && CHECK_STATUSES.includes(it.status) ? it.status : 'unchecked'
    const note = it ? oneLine(it.note) : (checked ? 'the checker returned no status for this ref' : 'the citation checker failed')
    const out = Object.assign({}, x, { status, check_note: note })
    if (it && it.actual_title) out.actual_title = oneLine(it.actual_title)
    const rated = it && Number.isInteger(it.distance) && it.distance >= 0 && it.distance <= 3
    if ((x.kind === 'product' || x.kind === 'paper') && rated) {
      out.distance_searcher = x.distance
      out.distance_checker = it.distance
      out.distance = Math.min(x.distance, it.distance)
    }
    return out
  }
  const products = refs.products.map(stamp)
  const papers = refs.papers.map(stamp)
  const basis = refs.basis.map(stamp).concat(refs.extraBasis.map((url, i) => ({
    ref: `B${refs.basis.length + i + 1}`, kind: 'basis', url, status: 'unchecked', check_note: 'only the first 3 basis links are checked',
  })))
  const demand = refs.demand.map(stamp)
  const everything = [].concat(products, papers, basis, demand)
  const keep = (x) => x.status !== 'mismatch' && x.status !== 'not_found'
  const kept = { products: products.filter(keep), papers: papers.filter(keep), basis: basis.filter(keep), demand: demand.filter(keep) }
  const dropped = everything.filter((x) => !keep(x)).map((x) => ({
    ref: x.ref, kind: x.kind, label: oneLine(labelOf(x)), url: x.url, status: x.status, note: x.check_note, actual_title: x.actual_title || '',
  }))
  const unchecked = everything.filter((x) => x.status === 'unchecked').map((x) => x.ref)
  const coverage = searchCoverage(found.searches)
  const matchesKept = kept.products.concat(kept.papers)
  const nov = noveltyFrom(matchesKept, coverage)
  const nearest = nov.nearest ? matchesKept.find((x) => x.ref === nov.nearest) : null
  return Object.assign(ideaInfo(idea), {
    status: 'ok',
    products, papers, basis_links: basis, demand_signals: demand,
    kept, dropped, unchecked,
    searches: (found.searches || []).map((q) => ({
      source: oneLine(q.source), tool: oneLine(q.tool), query: oneLine(q.query),
      results: Number.isInteger(q.results) ? q.results : 0, ok: q.ok === true,
    })),
    searches_complete: coverage.complete,
    missing_searches: coverage.missing,
    search_counts: coverage.counts,
    novelty_distance: nov.value,
    novelty_basis: nov.basis,
    novelty_capped: nov.capped,
    nearest_ref: nov.nearest,
    difference: nearest ? `vs ${oneLine(labelOf(nearest))}: ${nearest.difference}` : 'No surviving match to differ from.',
    feasibility: { key_risk: oneLine(found.feasibility.key_risk), cheapest_test: oneLine(found.feasibility.cheapest_test) },
    notes: oneLine(found.notes),
    checker: checked ? 'ok' : 'failed',
  })
}

// Citation counts over the entries that passed the prior-art check.
function citationTally(entries) {
  const citations = { verified: 0, unreachable: 0, unchecked: 0, dropped: 0 }
  const dropped = []
  const unchecked = []
  for (const e of entries) {
    if (e.status !== 'ok') continue
    for (const x of [].concat(e.products, e.papers, e.basis_links, e.demand_signals)) {
      if (x.status === 'verified') citations.verified += 1
      else if (x.status === 'unreachable') citations.unreachable += 1
      else if (x.status === 'unchecked') { citations.unchecked += 1; unchecked.push({ id: e.id, ref: x.ref, kind: x.kind, label: oneLine(labelOf(x)), url: x.url }) }
      else { citations.dropped += 1; dropped.push({ id: e.id, ref: x.ref, kind: x.kind, label: oneLine(labelOf(x)), url: x.url, status: x.status }) }
    }
  }
  return { citations, dropped, unchecked }
}

// The citations in a prior-art.json that step 7 must still settle: every
// unchecked one, and every paper whose page was not confirmed.
const JSON_LISTS = [['products', 'product'], ['papers', 'paper'], ['basis_links', 'basis'], ['demand_signals', 'demand']]
function jsonLabel(kind, x) {
  return oneLine(labelOf(Object.assign({ kind }, x)))
}
function pendingCitations(pa) {
  const out = []
  for (const e of Array.isArray(pa) ? pa : []) {
    if (!e || e.entered_tournament === false) continue
    for (const [list, kind] of JSON_LISTS) {
      for (const x of Array.isArray(e[list]) ? e[list] : []) {
        if (x.check === 'unchecked' || (kind === 'paper' && x.check === 'unreachable')) {
          out.push({ id: e.id, ref: x.ref || '?', kind, check: x.check, label: jsonLabel(kind, x), url: x.url })
        }
      }
    }
  }
  return out
}

// The reply of a headless `claude -p --output-format json --json-schema` call:
// the envelope's structured_output, else JSON dug out of its result text.
function headlessReply(text) {
  let d = null
  try { d = JSON.parse(String(text)) } catch (e) { return null }
  if (!d || typeof d !== 'object' || Array.isArray(d)) return null
  if (d.is_error === true) return null
  if (d.structured_output && typeof d.structured_output === 'object') return d.structured_output
  if (typeof d.result === 'string') {
    const raw = d.result.trim()
    try { return JSON.parse(raw) } catch (e) {
      const a = raw.indexOf('{')
      const b = raw.lastIndexOf('}')
      try { return a >= 0 && b > a ? JSON.parse(raw.slice(a, b + 1)) : null } catch (e2) { return null }
    }
  }
  return d.type === 'result' ? null : d
}

// ---- prompts ----
function flagText(status) {
  if (status === 'unreachable') return ' (page not confirmed)'
  if (status === 'unchecked') return ' (not checked)'
  return ''
}

function checkText(status) {
  if (status === 'mismatch') return '**dropped**: wrong link'
  if (status === 'not_found') return '**dropped**: not found'
  if (status === 'unreachable') return 'page not confirmed'
  if (status === 'unchecked') return 'not checked'
  return status
}

function distanceText(x) {
  if (x.distance_checker === undefined || x.distance_checker === x.distance_searcher) return String(x.distance)
  return `${x.distance} (searcher ${x.distance_searcher}, checker ${x.distance_checker})`
}

function basisLine(info) {
  return info.basis_text ? `Basis (${info.basis_type}): ${info.basis_text}` : 'Basis: none given'
}

function judgeCard(pa) {
  const L = []
  L.push(`Title: ${pa.title}`)
  L.push(`Pitch: ${pa.pitch}`)
  L.push(basisLine(pa))
  const bl = pa.kept.basis.map((x) => x.url + flagText(x.status))
  L.push(`Basis links: ${bl.length ? bl.join(' ; ') : 'none'}`)
  L.push(`Prior-art searches: ${pa.searches_complete ? 'all required searches ran' : `incomplete, these did not run in full: ${pa.missing_searches.join(', ')}`}`)
  L.push('Nearest products:')
  if (!pa.kept.products.length) L.push('  none found')
  pa.kept.products.forEach((p, i) => L.push(`  ${i + 1}. ${p.name} <${p.url}>, distance ${p.distance}${flagText(p.status)}: ${p.difference}`))
  L.push('Nearest papers:')
  if (!pa.kept.papers.length) L.push('  none found')
  pa.kept.papers.forEach((p, i) => L.push(`  ${i + 1}. ${p.title} (${p.first_author || 'unknown author'}, ${p.year || 'n.d.'}) <${p.url}>, distance ${p.distance}${flagText(p.status)}: ${p.difference}`))
  L.push(`Novelty distance: ${pa.novelty_distance} of 3 (${pa.novelty_basis})`)
  L.push(`Key risk: ${pa.feasibility.key_risk || 'not stated'}`)
  L.push(`Cheapest test: ${pa.feasibility.cheapest_test || 'not stated'}`)
  const ds = pa.kept.demand.map((d) => `${d.signal} <${d.url}>${flagText(d.status)}`)
  L.push(`Demand signals seen during the searches: ${ds.length ? ds.join(' ; ') : 'none found'}`)
  return L.join('\n')
}

function briefText(problem, constraints, evidenceSummary) {
  const c = oneLine(constraints) ? String(constraints).trim() : 'none stated'
  const e = oneLine(evidenceSummary) ? String(evidenceSummary).trim() : 'No problem evidence file was provided. Judge evidence only from each idea\'s basis.'
  return [`Problem: ${oneLine(problem)}`, `User constraints (HARD = must hold): ${c}`, `Problem evidence summary: ${e}`].join('\n')
}

function judgePrompt(brief, cardA, cardB) {
  return [
    'Compare two product ideas and decide which is the better bet for the brief below. Judge only from this text: do not search, browse, read files or run commands.',
    '',
    '=== BRIEF ===',
    brief,
    '',
    '=== IDEA A ===',
    cardA,
    '',
    '=== IDEA B ===',
    cardB,
    '',
    '=== HOW TO JUDGE ===',
    'Rate each criterion as A_much, A, even, B or B_much. A_much means A is clearly stronger, A means somewhat stronger, even means no real difference; B and B_much mirror them.',
    ...JUDGED.map((c) => `- ${c.key}: ${c.text}`),
    '- hard_constraint_breach: which idea breaks a constraint marked HARD in the brief: none, A, B or both.',
    '- overall: the idea you would back if you had to pick one, A or B.',
    '- reason: one or two plain sentences on the difference that decided it. Name the ideas by their titles, not as A or B.',
    'Novelty is not yours to rate. It is scored separately from each idea\'s novelty distance, which comes from the searches in its card.',
    'A longer or more polished card is not a better idea. Both ideas went through the same search procedure and the same citation check; a card says so when one of its searches did not run.',
    'Write plain sentences in every text field: no Markdown, no LaTeX and no coloured lines.',
  ].join('\n')
}

function codexPrompt(prompt) { return `${prompt}\nReturn only a JSON object that matches the output schema.` }

function codexFiles(run, runTag, round, index, slot) {
  const dir = `${run}/.tournament/${runTag}/codex`
  const base = `${dir}/r${round}-m${index}-j${slot}`
  return { dir, base, prompt: `${base}.prompt.txt`, schema: `${base}.schema.json`, out: `${base}.out.json`, log: `${base}.log` }
}

// The Codex flags match blind-council's codex seat (scripts/council.sh): plugins,
// ChatGPT apps, image generation, hooks, the notify command, exec-policy rules,
// every MCP server and the skills list are turned off, because they run outside
// the read-only sandbox or would tell the judge that a tournament exists. The
// judge's shell inherits only core environment variables (PATH, HOME and the
// like), so no token from this session and no CLAUDECODE variable reaches it.
const CODEX_ISOLATION = "--ignore-rules --disable plugins --disable apps --disable image_generation --disable hooks -c skills.include_instructions=false -c 'notify=[]' -c 'shell_environment_policy.inherit=\"core\"'"
// blind-council's run_limited watchdog on one line, with no single quote so it
// fits inside perl -e '...'. It runs the command in its own process group and,
// at the time limit, sends TERM to that group and to every descendant read from
// ps, then KILL 5 seconds later. The codex npm wrapper does not pass an alarm
// on to the native binary, and Codex starts each shell command in a process
// group of its own, so a plain alarm or a group-only kill leaves processes
// running. Exit 124 = timed out; 127 = the command could not start.
const WATCHDOG = 'use strict;use POSIX ":sys_wait_h";my $secs=shift @ARGV;my $pid=fork();die "watchdog: fork failed: $!\\n" unless defined $pid;if($pid==0){setpgrp(0,0);exec {$ARGV[0]} @ARGV;print STDERR "cannot run $ARGV[0]: $!\\n";POSIX::_exit(127);}setpgrp($pid,$pid);my($status,$done,$timed_out)=(0,0,0);my $reap=sub{if(!$done&&waitpid($pid,$_[0])==$pid){$status=$?;$done=1;}return $done;};my $tree=sub{my(%kids,@all);for(`ps -A -o pid= -o ppid=`){my($p,$pp)=split " ";push @{$kids{$pp}},$p if defined $pp;}my @todo=($pid);while(@todo){my $p=shift @todo;for my $c(@{$kids{$p}||[]}){push @all,$c;push @todo,$c;}}return @all;};my $stop=sub{my @desc=$tree->();kill "TERM",-$pid,@desc;for(1..50){$reap->(WNOHANG);last unless kill 0,-$pid,@desc;select(undef,undef,undef,0.1);}kill "KILL",-$pid,@desc;};$SIG{ALRM}=sub{$timed_out=1;$stop->();};$SIG{$_}=sub{$stop->();$reap->(0);exit 130;} for qw(INT TERM HUP);alarm $secs;$reap->(0) until $done||$timed_out;alarm 0;$reap->(0) until $done;exit 124 if $timed_out;exit(($status&127)?128+($status&127):$status>>8)'

function codexCommand(f, cfg) {
  const off = (cfg.codex_mcp_off || []).map((n) => ` -c mcp_servers.${n}.enabled=false`).join('')
  const model = cfg.codex_model ? ` -m ${cfg.codex_model}` : ''
  return `W=$(mktemp -d /tmp/review.XXXXXX 2>/dev/null || mktemp -d) && perl -e '${WATCHDOG}' ${cfg.codex_timeout_s} codex exec -s read-only --skip-git-repo-check --ephemeral ${CODEX_ISOLATION}${off} -C "$W" -c model_reasoning_effort="${cfg.codex_effort}"${model} --output-schema '${f.schema}' -o '${f.out}' - < '${f.prompt}' > '${f.log}' 2>&1; echo "exit=$?"; rmdir "$W" 2>/dev/null`
}

function relayPrompt(prompt, f, cfg) {
  return [
    'You run one judgment through the Codex command-line tool and report exactly what it returned. You are a relay: you do not judge the ideas, you do not change the prompt, and you do not answer it yourself.',
    '',
    `1. Run this with the Bash tool: mkdir -p '${f.dir}' && rm -f '${f.prompt}' '${f.schema}' '${f.out}' '${f.log}'`,
    `2. With the Write tool, write the text between the PROMPT markers below to ${f.prompt}, exactly as given, without the marker lines.`,
    `3. With the Write tool, write the JSON between the SCHEMA markers below to ${f.schema}, exactly as given, without the marker lines.`,
    `4. Run this command once with the Bash tool, with the Bash timeout set to 600000. It runs Codex in a read-only sandbox from an empty temporary folder, and stops it after ${cfg.codex_timeout_s} seconds:`,
    codexCommand(f, cfg),
    `5. Read ${f.out}.`,
    '   - If step 4 printed exit=0 and the file holds one JSON object, return status OK, raw_output set to the file contents exactly, exit_code 0 and note "".',
    `   - Otherwise return status FAILED, raw_output "", exit_code set to the number after exit= (or -1), and in note the last 5 lines of ${f.log} with anything that looks like a token, key, email address or account ID removed.`,
    'Run Codex only once. If it fails, report the failure; another judge takes the slot.',
    '',
    '<<<PROMPT',
    codexPrompt(prompt),
    'PROMPT>>>',
    '',
    '<<<SCHEMA',
    JSON.stringify(JUDGE_SCHEMA, null, 2),
    'SCHEMA>>>',
  ].join('\n')
}

function toolsLine(tools) {
  const t = tools || {}
  return (k) => (typeof t[k] === 'string' && t[k] ? t[k] : '')
}

const PAGE_RULE = 'Open pages with WebFetch, or with curl -sL -m 20 in Bash when WebFetch is blocked; this job needs no browser. Run every WebSearch call in standard mode.'

function searchPrompt(info, problem, tools, cfg) {
  const tool = toolsLine(tools)
  const confidential = !!(cfg && cfg.confidential)
  const load = ['WebSearch', 'WebFetch'].concat(['exa_search', 'exa_advanced', 'alphaxiv_search', 'hf_paper_search', 'openalex_search'].map(tool).filter(Boolean))
  const web = tool('exa_search') ? `Exa search (${tool('exa_search')})` : 'WebSearch'
  const site = (domains) => (tool('exa_advanced')
    ? `Exa advanced search (${tool('exa_advanced')}) with its domain filter set to ${domains}`
    : `WebSearch with allowed_domains set to ${domains}`)
  // The Hugging Face server searches papers through its hf_fs tool.
  const hfCall = (name) => (/hf_fs$/.test(name) ? `${name}, called as {"operations":[{"cmd":"search","args":["hf://papers","<query>","--limit","10"]}]}` : name)
  const paperTools = [['alphaxiv_search', 'alphaXiv'], ['hf_paper_search', 'Hugging Face paper search'], ['openalex_search', 'OpenAlex search_works']]
    .filter(([k]) => tool(k)).map(([k, n]) => `${n} (${k === 'hf_paper_search' ? hfCall(tool(k)) : tool(k)})`)
  const paper = paperTools.length
    ? `${paperTools.join(', ')}; use each of these at least once`
    : `${site('arxiv.org')}, because no paper search tool is connected`
  const phrasing = confidential
    ? 'This idea is confidential, and search services see every query and may retain it. Phrase every query in the words of the problem and in generic terms for the kind of product and the technique. Never put the idea\'s title, its pitch, or a phrase that is distinctive to it into a query.'
    : 'Phrase queries two ways: in the words a user would use for the problem, and with the technical name of the mechanism.'
  return [
    'You check one product idea against what already exists. You are a searcher, not a judge: find the nearest real products and papers, rate how far the idea is from each, and name the key feasibility risk. List only products and papers that appeared in a search result or a page you opened in this session, with the URL as it appeared there. Never add one from memory.',
    '',
    '## The idea',
    `Title: ${info.title}`,
    `Pitch: ${info.pitch}`,
    basisLine(info),
    '',
    '## The problem it addresses (context only)',
    oneLine(problem),
    '',
    '## Tools',
    `Load your tools first with ToolSearch, query "select:${load.join(',')}". If a tool fails to load or errors, use the fallback for its source (WebSearch) and say so in notes.`,
    PAGE_RULE,
    'For GitHub, run gh with the Bash tool, for example: gh search repos "<keywords>" --limit 10 --json fullName,description,stargazersCount,pushedAt,url',
    '',
    '## Required searches',
    `Record every query in searches: its source, the tool, the query, the number of results, and ok = false when the call errored. ${phrasing}`,
    `- products_web, at least 2 queries: ${web}.`,
    `- product_hunt, at least 1 query: ${site('producthunt.com')}.`,
    `- app_stores, at least 1 query: ${site('apps.apple.com and play.google.com')}.`,
    '- github, at least 1 query: the gh command above.',
    `- papers, at least 2 queries: ${paper}.`,
    'Keep searching past the minimum until new queries stop turning up closer matches. Open a candidate\'s page before you rate it closer than 3, so the rating rests on what the page says.',
    '',
    '## Rate each match by distance',
    ...NOVELTY_RUBRIC,
    'Products include apps, websites, SaaS, browser extensions and open-source projects. Rate against what the idea does and for whom, not against its wording.',
    '',
    '## Return',
    '- products: up to 3 nearest products, nearest first, each with name, url, distance, and difference: one line on how the idea differs from it.',
    '- papers: up to 3 nearest papers, nearest first, each with title, first_author, year (0 when unknown), url (the arXiv abs page, or a https://doi.org/ link when there is a DOI), distance and difference.',
    '- feasibility: key_risk, the one thing most likely to stop a small team shipping a working first version; and cheapest_test, the smallest experiment that would confirm or retire that risk, with how long it takes and what result counts as a pass.',
    '- demand_signals: up to 3 signs, seen during your searches, that people pay for or want this: paid nearby products, review counts, upvotes, stars, waitlists, busy forum threads. Each with the url where you saw it.',
    '- searches: every query, as described above.',
    '- notes: anything a judge should know, such as the idea being a feature of a large platform; "" when nothing.',
    'Write plain sentences in every text field: no Markdown and no coloured lines.',
  ].join('\n')
}

function describeRef(r) {
  if (r.kind === 'product') return `- ${r.ref}: product "${r.name}" at ${r.url}`
  if (r.kind === 'paper') return `- ${r.ref}: paper "${r.title}", first author ${r.first_author || 'unknown'}, ${r.year || 'year unknown'}, at ${r.url}`
  if (r.kind === 'demand') return `- ${r.ref}: demand signal "${r.signal}" at ${r.url}`
  return `- ${r.ref}: basis link ${r.url}, cited for: "${r.cited_for || ''}"`
}

function checkPrompt(info, refs, tools) {
  const tool = toolsLine(tools)
  const resolve = tool('openalex_resolve')
  const load = ['WebFetch', 'WebSearch'].concat(resolve ? [resolve] : [])
  const lines = refs.all.map((r) => describeRef(r.kind === 'basis' ? Object.assign({ cited_for: info.basis_text }, r) : r))
  return [
    'You check the citations another agent collected for one product idea. Confirm each one against its source, and rate how close each product and paper is to the idea. Do not look for new sources.',
    '',
    '## The idea',
    `Title: ${info.title}`,
    `Pitch: ${info.pitch}`,
    '',
    `Load your tools first with ToolSearch, query "select:${load.join(',')}". ${PAGE_RULE}`,
    '',
    '## How to check',
    resolve
      ? `- Papers (refs starting with A): pass them all to OpenAlex resolve_references (${resolve}) in one call. For any it does not match, open the url (the arXiv abs page, or https://doi.org/<doi>) with WebFetch and compare the title and first author.`
      : '- Papers (refs starting with A): open the url (the arXiv abs page, or https://doi.org/<doi>) with WebFetch and compare the title and first author.',
    '- When a paper\'s page is blocked, fetch https://export.arxiv.org/abs/<arXiv id> for an arXiv paper, or https://api.crossref.org/works/<doi> for a DOI. Neither has a bot wall, so a paper is unreachable only when these fail too.',
    '- Products (P), basis links (B) and demand signals (D): open the url. A product is verified when the page names that product. A basis link or demand signal is verified when the page supports what it is cited for.',
    '- When a page is blocked (403, a bot wall, a timeout), search for the item by name with WebSearch. It is verified when a result shows it; otherwise it is unreachable.',
    '',
    '## Status for each ref',
    '- verified: the source exists and matches.',
    '- mismatch: the link works but shows a different work or product. Put what it actually shows in actual_title.',
    '- not_found: the link is dead (404, no such domain) and a search finds no such work or product.',
    '- unreachable: the page is blocked, and a search neither confirms nor rules it out.',
    '',
    '## Distance, for products and papers you could see',
    'From what the page or abstract says, rate how far the idea is from that product or paper on this scale, and put the number in distance:',
    ...NOVELTY_RUBRIC,
    'Rate against what the idea does and for whom, not against its wording. Leave distance out for B and D refs, and for any ref you could not see.',
    '',
    'Return one item per ref below, with ref, status, a one-line note on what you saw, and distance where it applies. Plain sentences only: no Markdown and no coloured lines.',
    '',
    '## Refs',
    ...lines,
  ].join('\n')
}

// ---- rendering the four files ----
function evidenceSection(ec) {
  const L = ['## Problem evidence check', '']
  if (!ec || typeof ec !== 'object') return L.concat(['No evidence check was passed to the tournament.', ''])
  if (ec.present === false) return L.concat([`No evidence.md was found. ${cell(ec.note)}`.trim(), ''])
  const items = Array.isArray(ec.items) ? ec.items : []
  if (items.length) {
    L.push('| Item | Covered | Best source | Note |', '|---|---|---|---|')
    for (const it of items) L.push(`| ${cell(it.item)} | ${it.covered ? 'yes' : 'no'} | ${it.source ? mdLink('source', it.source) : ''} | ${cell(it.note)} |`)
    L.push('')
  }
  L.push(`Verdict: ${ec.thin ? '**thin**' : 'covers the problem'}. ${cell(ec.note)}`.trim(), '')
  return L
}

function methodSection(ctx) {
  const cfg = ctx.cfg
  const w = cfg.weights
  const pct = (k) => `${Math.round(w[k] * 100)}%`
  const off = ctx.codex_off_round || 0
  const tiebreak = cfg.codex
    ? `When the two disagree, a third judge from the other model family decides${off ? ` (a Claude judge from round ${off} on)` : ''}; its order alternates with the match number.`
    : 'When the two disagree, a third Claude judge decides; its order alternates with the match number.'
  const codexRule = !cfg.codex
    ? 'Codex was switched off for this run, so every judge was Claude.'
    : `Codex judges ${[cfg.codex_final_round ? 'every match of the final round' : '', cfg.codex_every > 0 ? `every match whose number is a multiple of ${cfg.codex_every}` : ''].filter(Boolean).join(' and ') || 'no match by rule'}; Claude judges the rest. Each Codex judgment is one codex exec call, run by a Claude relay agent in a read-only sandbox from an empty temporary folder, with plugins, apps, MCP servers, hooks, exec-policy rules and the skills list turned off and only core environment variables passed to its shell, at reasoning effort ${cfg.codex_effort}${cfg.codex_model ? `, model ${cfg.codex_model}` : ', with the model from ~/.codex/config.toml'}. A failed Codex judgment goes to a Claude judge. When Codex fails on all of its first 3 or more judgments, or on 4 in a row, Claude judges every later round.${off ? ` That happened in this run: Claude judged every match from round ${off} on (see Warnings).` : ''}`
  return [
    '## Method',
    '',
    `- **Judging.** Every match is judged twice by fresh judges, once in each order. ${tiebreak} ${codexRule} Each judge sees only the brief (problem, constraints, problem evidence summary), the two idea cards and their prior-art summaries.`,
    `- **Criteria and weights.** ${CRITERIA.map((c) => `${c.label} ${pct(c.key)}`).join(', ')}. Judges rate the four judged criteria as A_much (+2), A (+1), even (0), B (-1) or B_much (-2). Novelty is ${CRITERIA.find((c) => c.key === 'novelty').text} The weighted sum picks the winner of a judgment. A judge-flagged break of a HARD constraint loses the judgment outright. The judge's overall pick decides only an exact tie.`,
    `- **Pairing.** Round 1 pairs seed 1 with the first seed past the middle (1 v N/2+1, 2 v N/2+2, and so on). Later rounds sort by points, then seed, and pair each idea with the nearest idea below it that it has not met, backtracking when a choice would leave an idea without a new opponent. In an odd field, the lowest-placed idea that has not had a bye sits out and scores ${cfg.bye_points}. A rematch happens only when no pairing without one exists. Seeds follow adhd's weighted score, highest first, then the order in ideas.json.`,
    `- **Ranking.** Swiss points: 1 per match won, 0.5 per drawn match, ${cfg.bye_points} per bye. Two ideas tied on points that met are ordered by their head-to-head result. Otherwise, and for three or more tied ideas, the order is Buchholz (the sum of the final points of every opponent faced), then vote margin (judge votes won minus votes lost), then seed.`,
    '- **Novelty distance.** Each match gets a distance from the idea:',
    ...NOVELTY_RUBRIC.map((r) => `  - ${r}`),
    `  ${NOVELTY_RULE}`,
    '',
  ]
}

// One row of prior-art.md's Summary table. e is an entry, or a prior-art.json item.
function summaryRow(e, near) {
  const f = e.feasibility || {}
  return `| ${cell(e.id)} | ${cell(e.title)} | ${e.novelty_distance}${e.novelty_capped ? ' (capped)' : ''} | ${near ? `${mdLink(labelOf(near), near.url)} (distance ${near.distance})` : 'none'} | ${cell(f.key_risk)} | ${e.searches_complete ? 'complete' : `missing ${cell((e.missing_searches || []).join(', '))}`} |`
}

function renderPriorArtMd(ctx) {
  const L = [`# Prior art: ${oneLine(ctx.title)}`, '']
  const c = ctx.citations
  L.push(`${ctx.date}. One searcher and one citation checker per idea, each in a fresh context. Citation check: ${c.verified} verified, ${c.unreachable} page not confirmed, ${c.unchecked} not checked, ${c.dropped} dropped as fabricated or wrong.`, '')
  L.push('Novelty distance is the distance from the nearest real match:', '')
  for (const r of NOVELTY_RUBRIC) L.push(`- ${r}`)
  L.push('', NOVELTY_RULE, '')
  L.push('## Summary', '', '| ID | Title | Novelty distance | Nearest match | Key risk | Searches |', '|---|---|---|---|---|---|')
  for (const e of ctx.entries) {
    if (e.status !== 'ok') { L.push(`| ${cell(e.id)} | ${cell(e.title)} | - | - | - | failed: ${cell(e.fail_reason)} |`); continue }
    const near = e.nearest_ref ? e.kept.products.concat(e.kept.papers).find((x) => x.ref === e.nearest_ref) : null
    L.push(summaryRow(e, near))
  }
  L.push('')
  for (const e of ctx.entries) {
    L.push(`## ${e.id}: ${oneLine(e.title)}`, '', e.pitch, '')
    if (e.status !== 'ok') { L.push(`Prior-art check failed: ${e.fail_reason}. This idea did not enter the tournament.`, ''); continue }
    L.push(`- **Novelty distance: ${e.novelty_distance}** (${e.novelty_basis}).`)
    L.push(`- **Difference:** ${e.difference}`)
    L.push(`- **Searches:** ${Object.keys(e.search_counts).map((k) => `${k} ${e.search_counts[k]}`).join(', ')}${e.searches_complete ? '; all required searches ran.' : `; missing: ${e.missing_searches.join(', ')}.`}`)
    if (e.searches.length) L.push(`- **Queries:** ${e.searches.map((q) => `${q.source} via ${cell(q.tool)}: "${cell(q.query)}" (${q.ok ? `${q.results} results` : 'errored'})`).join('; ')}`)
    if (e.merged_from.length) L.push(`- **Merged from:** ${e.merged_from.join(', ')}`)
    L.push(`- **Basis:** ${e.basis_text ? `${e.basis_type}: ${e.basis_text}` : 'none given'}`)
    if (e.basis_links.length) L.push(`- **Basis links:** ${e.basis_links.map((b, i) => `${mdLink(`link ${i + 1}`, b.url)} (${checkText(b.status)})`).join(', ')}`)
    L.push('', '| Nearest products | Distance | How the idea differs | Check |', '|---|---|---|---|')
    if (!e.products.length) L.push('| none found | | | |')
    for (const p of e.products) L.push(`| ${mdLink(p.name, p.url)} | ${distanceText(p)} | ${cell(p.difference)} | ${checkText(p.status)} |`)
    L.push('', '| Nearest papers | Distance | How the idea differs | Check |', '|---|---|---|---|')
    if (!e.papers.length) L.push('| none found | | | |')
    for (const p of e.papers) L.push(`| ${mdLink(p.title, p.url)}, ${cell(p.first_author || 'unknown author')}, ${p.year || 'n.d.'} | ${distanceText(p)} | ${cell(p.difference)} | ${checkText(p.status)} |`)
    L.push('')
    L.push(`- **Key risk:** ${e.feasibility.key_risk || 'not stated'}`)
    L.push(`- **Cheapest test:** ${e.feasibility.cheapest_test || 'not stated'}`)
    L.push(`- **Demand signals:** ${e.demand_signals.length ? e.demand_signals.map((d) => `${oneLine(d.signal)} (${mdLink('source', d.url)}, ${checkText(d.status)})`).join('; ') : 'none found'}`)
    if (e.dropped.length) L.push(`- **Dropped citations:** ${e.dropped.map((d) => `${d.kind} "${oneLine(d.label)}" (${d.status === 'mismatch' ? 'the link shows a different work or product' : 'not found'}${d.actual_title ? `: "${oneLine(d.actual_title)}"` : ''}; checker note: ${oneLine(d.note)})`).join('; ')}. A dropped citation counts for nothing: not for novelty, not for the judges.`)
    if (e.checker !== 'ok') L.push('- **Citation checker failed twice**, so these citations are marked "unchecked".')
    if (e.notes) L.push(`- **Notes:** ${e.notes}`)
    L.push('')
  }
  return fileText(L)
}

function priorArtJson(ctx) {
  const ratings = (p) => (p.distance_checker === undefined ? {} : { distance_searcher: p.distance_searcher, distance_checker: p.distance_checker })
  const out = ctx.entries.map((e) => {
    if (e.status !== 'ok') return { id: e.id, title: e.title, entered_tournament: false, error: e.fail_reason }
    return {
      id: e.id,
      title: e.title,
      merged_from: e.merged_from,
      entered_tournament: true,
      products: e.kept.products.map((p) => Object.assign({ ref: p.ref, name: p.name, url: p.url, distance: p.distance }, ratings(p), { difference: p.difference, check: p.status })),
      papers: e.kept.papers.map((p) => Object.assign({ ref: p.ref, title: p.title, first_author: p.first_author, year: p.year, url: p.url, distance: p.distance }, ratings(p), { difference: p.difference, check: p.status })),
      difference: e.difference,
      novelty_distance: e.novelty_distance,
      novelty_basis: e.novelty_basis,
      novelty_capped: e.novelty_capped,
      searches_complete: e.searches_complete,
      missing_searches: e.missing_searches,
      feasibility: e.feasibility,
      demand_signals: e.kept.demand.map((d) => ({ ref: d.ref, signal: d.signal, url: d.url, check: d.status })),
      basis_links: e.basis_links.map((b) => ({ ref: b.ref, url: b.url, check: b.status })),
      dropped_citations: e.dropped.map((d) => ({ ref: d.ref, kind: d.kind, label: d.label, url: d.url, check: d.status, note: d.note, actual_title: d.actual_title })),
      search_counts: e.search_counts,
      notes: e.notes,
    }
  })
  return JSON.stringify(out, null, 1) + '\n'
}

function edgeText(j) {
  if (j.by === 'hard_constraint') return `hard constraint broken by ${j.winner === j.first ? j.second : j.first}`
  const sign = j.winner === j.first ? 1 : -1
  const parts = CRITERIA_KEYS.map((k) => `${SHORT[k]} ${signedInt(sign * j.edge[k])}`).join(', ')
  return `${signed(j.margin)} (${parts})${j.by === 'overall' ? ', overall pick' : ''}`
}

function renderTournamentMd(ctx) {
  const L = [`# Tournament: ${oneLine(ctx.title)}`, '']
  const k = ctx.counts
  L.push(`${ctx.date}. ${plural(k.entered, 'idea', 'ideas')} entered, ${plural(k.rounds, 'Swiss round', 'Swiss rounds')}, ${plural(k.matches, 'match', 'matches')}, ${plural(k.judgments, 'judgment', 'judgments')} (${k.codex_judgments} by Codex, ${k.codex_substitutions} Codex slots taken by Claude, ${k.empty_slots} empty), ${plural(k.splits, 'split', 'splits')}, ${plural(k.draws, 'draw', 'draws')}.`, '')
  if (ctx.stopped_round) L.push(`**The run stopped in round ${ctx.stopped_round} of ${ctx.planned_rounds}:** the judges stopped answering, likely a usage or session limit. The standings below are partial, and no shortlist was written.`, '')
  if (ctx.warnings.length) {
    L.push('## Warnings', '')
    for (const w of ctx.warnings) L.push(`- ${w}`)
    L.push('')
  }
  L.push(...methodSection(ctx))
  L.push(...evidenceSection(ctx.evidence_check))
  L.push('## Field', '')
  L.push(`- **Entered (seed order):** ${ctx.seeds.join(', ')}`)
  if (ctx.merges.length) for (const m of ctx.merges) L.push(`- **Merge:** ${cell(m.kept)} absorbed ${cell((Array.isArray(m.absorbed) ? m.absorbed : [m.absorbed]).join(', '))}. ${cell(m.reason)}`)
  else L.push('- **Merges:** none')
  const out = ctx.not_entered.concat(ctx.excluded)
  if (out.length) for (const x of out) L.push(`- **Not entered:** ${cell(x.id)}: ${cell(x.reason)}`)
  L.push('')
  L.push(ctx.stopped_round ? '## Standings when the run stopped' : '## Final standings', '', '| Rank | ID | Title | Points | W-L-D | Byes | Buchholz | Vote margin | Novelty distance | Tie note |', '|---|---|---|---|---|---|---|---|---|---|')
  for (const s of ctx.table) L.push(`| ${s.rank} | ${s.id} | ${cell(ctx.titleOf[s.id])} | ${s.points} | ${s.wins}-${s.losses}-${s.draws} | ${s.byes} | ${s.buchholz} | ${signedInt(s.margin)} | ${ctx.ndOf[s.id]} | ${cell(s.tie_note)} |`)
  L.push('')
  L.push('## Rounds', '')
  for (let r = 1; r <= ctx.rounds; r += 1) {
    const ms = ctx.matches.filter((m) => m.round === r)
    L.push(`### Round ${r}`, '', '| Match | Pair | Judge | Shown first | Winner | Winner\'s edge | Reason |', '|---|---|---|---|---|---|---|')
    for (const m of ms) {
      if (!m.judgments.length) L.push(`| ${m.index} | ${m.x} v ${m.y} | - | - | - | - | match crashed |`)
      for (const j of m.judgments) {
        const judge = `${seatName(j.seat)}${j.slot === 3 ? ', tiebreak' : ''}`
        if (!j.winner) L.push(`| ${m.index} | ${m.x} v ${m.y} | ${judge} | ${j.first} | none | - | ${cell(j.note)} |`)
        else L.push(`| ${m.index} | ${m.x} v ${m.y} | ${judge} | ${j.first} | ${j.winner} | ${cell(edgeText(j))} | ${cell(j.reason)}${j.note ? ` [${cell(j.note)}]` : ''} |`)
      }
    }
    L.push('', 'Results:')
    for (const m of ms) {
      const v = `${m.votes[m.x] || 0}-${m.votes[m.y] || 0}`
      if (m.draw) L.push(`- Match ${m.index}: ${m.x} and ${m.y} drew (votes ${v}). ${cell(m.flags.join('; '))}`.trim())
      else L.push(`- Match ${m.index}: ${m.winner} beat ${m.loser}, votes ${m.votes[m.winner]}-${m.votes[m.loser]}${m.split ? ' after a split' : ''}.${m.flags.length ? ` ${cell(m.flags.join('; '))}.` : ''}`)
    }
    const b = ctx.byes.find((x) => x.round === r)
    if (b) L.push(`- Bye: ${b.id} (+${ctx.cfg.bye_points}).`)
    const note = ctx.pairing_notes.find((x) => x.round === r)
    if (note) L.push(`- Pairing: ${note.text}`)
    L.push('')
  }
  return fileText(L)
}

function story(id, matches, rankOf) {
  const wins = []
  const losses = []
  const draws = []
  for (const m of matches) {
    if (m.x !== id && m.y !== id) continue
    const opp = m.x === id ? m.y : m.x
    if (m.draw) { draws.push({ m, opp }); continue }
    const best = m.judgments.filter((j) => j.winner === m.winner).sort((p, q) => (Math.abs(q.margin) - Math.abs(p.margin)) || (p.slot - q.slot))[0]
    ;(m.winner === id ? wins : losses).push({ m, opp, j: best })
  }
  const byOpp = (p, q) => (rankOf[p.opp] - rankOf[q.opp]) || (p.m.round - q.m.round)
  return { wins: wins.sort(byOpp), losses: losses.sort(byOpp), draws: draws.sort(byOpp) }
}

function renderShortlistMd(ctx) {
  const top = ctx.table.slice(0, ctx.cfg.top_k)
  const rankOf = {}
  ctx.table.forEach((s) => { rankOf[s.id] = s.rank })
  const L = [`# Shortlist: ${oneLine(ctx.title)}`, '']
  L.push(`${ctx.date}. The top ${top.length} of ${ctx.table.length} ideas from the tournament, in rank order. Rerank them: write your order in the Human rank column (1 = build first) and leave an idea blank to drop it. In a study with more than 100 researchers, a person picking from the AI's ideas raised the overall score from 4.85 to 5.34 ([Si et al., ICLR 2025](https://arxiv.org/abs/2409.04109)).`, '')
  if (ctx.warnings.length) L.push(`Read first: ${ctx.warnings.length} warning${ctx.warnings.length === 1 ? '' : 's'} in [tournament.md](tournament.md).`, '')
  L.push('| Rank | ID | Title | Points | Novelty distance | Key risk | Human rank |', '|---|---|---|---|---|---|---|')
  for (const s of top) L.push(`| ${s.rank} | ${s.id} | ${cell(ctx.titleOf[s.id])} | ${s.points} | ${ctx.ndOf[s.id]} | ${cell(ctx.paOf[s.id].feasibility.key_risk)} |  |`)
  L.push('')
  for (const s of top) {
    const pa = ctx.paOf[s.id]
    const st = story(s.id, ctx.matches, rankOf)
    L.push(`## ${s.rank}. ${s.id}: ${oneLine(pa.title)}`, '', pa.pitch, '')
    L.push(`- **Record:** ${s.points} points, ${s.wins}-${s.losses}-${s.draws}${s.byes ? `, ${plural(s.byes, 'bye', 'byes')}` : ''}; Buchholz ${s.buchholz}; vote margin ${signedInt(s.margin)}.`)
    L.push('- **Why it won:**')
    if (!st.wins.length) L.push('  - It won no matches; its place comes from byes, draws or tiebreaks.')
    for (const w of st.wins) L.push(`  - Beat ${w.opp} (${cell(ctx.titleOf[w.opp])}, rank ${rankOf[w.opp]}) in round ${w.m.round}, votes ${w.m.votes[s.id]}-${w.m.votes[w.opp]}. ${judgeName(w.j.seat)}: ${oneLine(w.j.reason)}`)
    if (st.losses.length || st.draws.length) L.push('- **Where it lost:**')
    for (const l of st.losses) L.push(`  - Lost to ${l.opp} (${cell(ctx.titleOf[l.opp])}, rank ${rankOf[l.opp]}) in round ${l.m.round}, votes ${l.m.votes[s.id]}-${l.m.votes[l.opp]}. ${judgeName(l.j.seat)}: ${oneLine(l.j.reason)}`)
    for (const d of st.draws) L.push(`  - Drew with ${d.opp} in round ${d.m.round}: ${oneLine(d.m.flags.join('; ')) || 'no valid votes'}.`)
    const near = pa.nearest_ref ? pa.kept.products.concat(pa.kept.papers).find((x) => x.ref === pa.nearest_ref) : null
    const capNote = pa.novelty_capped ? ` Capped at 2 because these required searches did not run in full: ${pa.missing_searches.join(', ')}.` : ''
    L.push(near
      ? `- **Novelty distance:** ${pa.novelty_distance} of 3. Nearest match: ${mdLink(labelOf(near), near.url)} (${near.kind}, distance ${near.distance}${flagText(near.status)}). How the idea differs: ${near.difference}${capNote}`
      : `- **Novelty distance:** ${pa.novelty_distance} of 3: ${pa.novelty_capped ? 'no match found.' : 'no close match after the required searches.'}${capNote}`)
    L.push(`- **Key risk:** ${pa.feasibility.key_risk || 'not stated'}`)
    L.push(`- **Cheapest test:** ${pa.feasibility.cheapest_test || 'not stated'}`)
    L.push(`- **Basis:** ${pa.basis_text ? `${pa.basis_type}: ${pa.basis_text}` : 'none given'}`)
    const links = []
    pa.kept.basis.forEach((b, i) => links.push(`${mdLink(`basis link ${i + 1}`, b.url)}${flagText(b.status)}`))
    for (const p of pa.kept.products) links.push(`${mdLink(p.name, p.url)} (product, distance ${p.distance})${flagText(p.status)}`)
    for (const p of pa.kept.papers) links.push(`${mdLink(p.title, p.url)} (paper, distance ${p.distance})${flagText(p.status)}`)
    for (const d of pa.kept.demand) links.push(`${mdLink(d.signal, d.url)} (demand signal)${flagText(d.status)}`)
    L.push(`- **Links:** ${links.length ? links.join('; ') : 'none'}`)
    L.push('')
  }
  L.push('Full record: [tournament.md](tournament.md) has every judgment; [prior-art.md](prior-art.md) has every search and citation check.')
  return fileText(L)
}

// ---- the reduced method without the Workflow tool (references/fallback.md) ----
// Searchers and checkers run as headless claude -p calls with built-in tools only:
// a headless run names connector tools differently (mcp__claude_ai_Exa__... where
// the session has mcp__<uuid>__...), so it grants none of them.
const HEADLESS = 'claude -p --model opus --tools "WebSearch,WebFetch,Bash,ToolSearch" --allowedTools "WebSearch,WebFetch,ToolSearch,Bash(gh search *),Bash(curl -sL -m 20 *)" --permission-mode dontAsk --no-session-persistence --output-format json'
function headlessLine(dir, stem, schemaFile) {
  return `( perl -e 'alarm 900; exec @ARGV or die "cannot run $ARGV[0]: $!\\n"' ${HEADLESS} --json-schema "$(cat '${dir}/${schemaFile}')" < '${dir}/${stem}.txt' > '${dir}/${stem}.json' 2> '${dir}/${stem}.err'; echo $? > '${dir}/${stem}.rc' ) &`
}

function renderFallbackTournamentMd(ctx) {
  const L = [`# Tournament: ${oneLine(ctx.title)}`, '']
  L.push(`${ctx.date}. No tournament ran. The Workflow tool was missing, so the reduced method in references/fallback.md ran: one headless searcher and one headless citation checker per idea, and no judges. product-loop records this as degraded=idea-tournament:inline.`, '')
  if (ctx.warnings.length) {
    L.push('## Warnings', '')
    for (const w of ctx.warnings) L.push(`- ${w}`)
    L.push('')
  }
  L.push(...evidenceSection(ctx.evidence_check))
  L.push('## Field', '')
  L.push(`- **Checked (ideas.json order):** ${ctx.checked.join(', ') || 'none'}`)
  if (ctx.merges.length) for (const m of ctx.merges) L.push(`- **Merge:** ${cell(m.kept)} absorbed ${cell((Array.isArray(m.absorbed) ? m.absorbed : [m.absorbed]).join(', '))}. ${cell(m.reason)}`)
  else L.push('- **Merges:** none')
  for (const x of ctx.not_entered.concat(ctx.excluded)) L.push(`- **Not entered:** ${cell(x.id)}: ${cell(x.reason)}`)
  return fileText(L)
}

function nearestOf(list) {
  let best = null
  for (const x of Array.isArray(list) ? list : []) if (!best || clampDistance(x.distance) < clampDistance(best.distance)) best = x
  return best
}

// Built from prior-art.json alone, so the settle command can rebuild it.
// human maps an idea ID to the Human rank already written in the file.
function renderFallbackShortlistMd(pa, title, date, human) {
  const h = human || {}
  const L = [`# Shortlist: ${oneLine(title)}`, '']
  L.push(`${date}. No tournament ran, so these ideas are not ranked; they keep the order of ideas.json. Pick and order them yourself: write your order in the Human rank column (1 = build first) and leave an idea blank to drop it. Novelty distance and the nearest matches come from the prior-art check in [prior-art.md](prior-art.md).`, '')
  L.push('| ID | Title | Novelty distance | Nearest product | Nearest paper | Key risk | Cheapest test | Human rank |', '|---|---|---|---|---|---|---|---|')
  for (const e of Array.isArray(pa) ? pa : []) {
    if (!e || e.entered_tournament === false) continue
    const p = nearestOf(e.products)
    const a = nearestOf(e.papers)
    const f = e.feasibility || {}
    L.push(`| ${cell(e.id)} | ${cell(e.title)} | ${e.novelty_distance}${e.novelty_capped ? ' (capped)' : ''} | ${p ? `${mdLink(p.name, p.url)} (distance ${p.distance})${flagText(p.check)}` : 'none found'} | ${a ? `${mdLink(a.title, a.url)} (distance ${a.distance})${flagText(a.check)}` : 'none found'} | ${cell(f.key_risk)} | ${cell(f.cheapest_test)} | ${cell(h[e.id] || '')} |`)
  }
  L.push('', 'Full record: [prior-art.md](prior-art.md) has every search and citation check; [tournament.md](tournament.md) lists the ideas left out.')
  return fileText(L)
}

function tableCells(line) { return line.split(/(?<!\\)\|/).slice(1, -1).map((s) => s.trim()) }

function humanRanks(text) {
  const out = {}
  const lines = String(text).split('\n')
  const at = lines.findIndex((l) => /^\| ID \|/.test(l) && /\| Human rank \|\s*$/.test(l))
  if (at < 0) return out
  for (let i = at + 2; i < lines.length && lines[i].startsWith('|'); i += 1) {
    const c = tableCells(lines[i])
    if (c.length && c[c.length - 1]) out[c[0]] = c[c.length - 1]
  }
  return out
}

// ---- settling a citation after the run (SKILL.md step 7.4) ----
function jsonTally(pa) {
  const c = { verified: 0, unreachable: 0, unchecked: 0, dropped: 0 }
  for (const e of Array.isArray(pa) ? pa : []) {
    if (!e || e.entered_tournament === false) continue
    for (const [list] of JSON_LISTS) {
      for (const x of Array.isArray(e[list]) ? e[list] : []) {
        if (x.check === 'verified') c.verified += 1
        else if (x.check === 'unreachable') c.unreachable += 1
        else if (x.check === 'unchecked') c.unchecked += 1
      }
    }
    c.dropped += Array.isArray(e.dropped_citations) ? e.dropped_citations.length : 0
  }
  return c
}

// The segment of a Markdown line that holds the link to url: from its "[" to
// the next "; [" or the end of the line. test(line, start, after) picks among
// several links to the same url.
function findLinkSegment(line, url, test) {
  const needle = `](${safeUrl(url)})`
  let from = 0
  for (;;) {
    const i = line.indexOf(needle, from)
    if (i < 0) return null
    const start = line.lastIndexOf('[', i)
    const after = i + needle.length
    if (!test || test(line, start, after)) {
      const next = line.indexOf('; [', after)
      return { start, after, end: next < 0 ? line.length : next }
    }
    from = after
  }
}

const SEG_TEST = {
  product: (line, start, after) => line.startsWith(' (product,', after),
  paper: (line, start, after) => line.startsWith(' (paper,', after),
  demand: (line, start, after) => line.startsWith(' (demand signal)', after),
  basis: (line, start) => line.startsWith('[basis link', start),
}

function reflag(line, seg, oldFlag, newFlag) {
  const part = line.slice(seg.after, seg.end)
  const k = oldFlag ? part.indexOf(oldFlag) : -1
  if (k < 0) return line
  return line.slice(0, seg.after) + part.slice(0, k) + newFlag + part.slice(k + oldFlag.length) + line.slice(seg.end)
}

function removeSegment(line, seg, head) {
  if (seg.end < line.length) return line.slice(0, seg.start) + line.slice(seg.end + 2)
  if (seg.start > head.length) return line.slice(0, seg.start - 2)
  return `${head}none`
}

function settlePriorArtMd(text, e, s) {
  const lines = String(text).split('\n')
  const top = lines.findIndex((l) => l.startsWith(`## ${e.id}: `))
  let found = false
  if (top >= 0) {
    let end = top + 1
    while (end < lines.length && !lines[end].startsWith('## ')) end += 1
    let table = ''
    for (let i = top + 1; i < end && !found; i += 1) {
      const l = lines[i]
      if (l.startsWith('| Nearest products |')) { table = 'product'; continue }
      if (l.startsWith('| Nearest papers |')) { table = 'paper'; continue }
      if (!l.trim()) { table = ''; continue }
      const row = table === s.kind && l.startsWith('| [')
      const bullet = (s.kind === 'basis' && l.startsWith('- **Basis links:**')) || (s.kind === 'demand' && l.startsWith('- **Demand signals:**'))
      if (!row && !bullet) continue
      const seg = findLinkSegment(l, s.url)
      if (!seg) continue
      lines[i] = row
        ? l.replace(/\| [^|]*\|$/, `| ${checkText(s.status)} |`)
        : l.slice(0, seg.after) + l.slice(seg.after).replace(checkText(s.old), checkText(s.status))
      found = true
    }
    for (let i = top + 1; i < end && s.renovelty; i += 1) {
      if (lines[i].startsWith('- **Novelty distance: ')) lines[i] = `- **Novelty distance: ${e.novelty_distance}** (${e.novelty_basis}).`
      else if (lines[i].startsWith('- **Difference:** ')) lines[i] = `- **Difference:** ${e.difference}`
    }
    let at = end
    while (at > top + 1 && !lines[at - 1].trim()) at -= 1
    lines.splice(at, 0, `- **Checked after the run:** ${s.ref} ${s.kind} "${s.label}": ${checkText(s.status)}${s.note ? `; ${s.note}` : ''}.${s.dropped ? ' A dropped citation counts for nothing.' : ''}`)
    if (s.renovelty) {
      const r = lines.findIndex((l) => l.startsWith(`| ${cell(e.id)} | `))
      if (r >= 0 && r < top) lines[r] = summaryRow(e, s.near)
    }
  }
  const t = s.tally
  const out = lines.join('\n').replace(/Citation check: \d+ verified, \d+ page not confirmed, \d+ not checked, \d+ dropped as fabricated or wrong\./,
    `Citation check: ${t.verified} verified, ${t.unreachable} page not confirmed, ${t.unchecked} not checked, ${t.dropped} dropped as fabricated or wrong.`)
  return { text: out, found, section: top >= 0 }
}

// shortlist.md as the tournament wrote it: only the idea's card changes. Its
// table keeps the novelty distance the judges saw.
function settleShortlistMd(text, e, s) {
  const lines = String(text).split('\n')
  const head = new RegExp(`^## \\d+\\. ${e.id}: `)
  const top = lines.findIndex((l) => head.test(l))
  if (top < 0) return { text, card: false }
  let end = top + 1
  while (end < lines.length && !lines[end].startsWith('## ') && !lines[end].startsWith('Full record:')) end += 1
  let links = -1
  for (let i = top + 1; i < end; i += 1) {
    const l = lines[i]
    if (l.startsWith('- **Links:** ')) links = i
    const seg = findLinkSegment(l, s.url, SEG_TEST[s.kind])
    if (!seg) continue
    if (!s.dropped) lines[i] = reflag(l, seg, flagText(s.old), flagText(s.status))
    else if (i === links) lines[i] = removeSegment(l, seg, '- **Links:** ')
    else lines[i] = reflag(l, seg, flagText(s.old), ` (${checkText(s.status).replace(/\*/g, '')})`)
  }
  if (s.dropped) {
    const moved = e.novelty_distance !== s.nd_before
    const note = `- **Checked after the run:** ${s.kind} "${s.label}" ${checkText(s.status)}; it counts for nothing.${moved ? ` It was the nearest match, so the novelty distance the judges saw (${s.nd_before}) is understated: without it the distance is ${e.novelty_distance}.` : ''}`
    let at = links >= 0 ? links + 1 : end
    if (links < 0) while (at > top + 1 && !lines[at - 1].trim()) at -= 1
    lines.splice(at, 0, note)
  }
  return { text: lines.join('\n'), card: true }
}

// ---- the skill's local helper commands (node, outside the workflow) ----
// Near-duplicate candidates: content words of title and pitch, minus words
// that more than half the ideas share (the problem's own vocabulary), compared
// by Jaccard overlap. A short list for a human-style merge decision, not a rule.
const STOP_WORDS = new Set(('the and for with that this from into your their they them than then what when where which while will would about after also any are but can each has have how its not only our out over per such use used uses using via who why you app apps tool tools user users people make makes help helps lets let new one two way ways like just more most less get gets give gives based every all own').split(' '))
function stem(w) {
  const v = w.length > 5 ? w.replace(/(ing|ed)$/, '') : w
  return v.length > 4 && v.endsWith('s') && !v.endsWith('ss') ? v.slice(0, -1) : v
}
function contentWords(s) {
  return String(s || '').toLowerCase().split(/[^a-z0-9]+/)
    .filter((w) => w.length >= 3 && !STOP_WORDS.has(w))
    .map(stem)
}
function nearPairs(ideas, opts) {
  const o = Object.assign({ threshold: 0.15, max: 20 }, opts || {})
  const sets = ideas.map((x) => Array.from(new Set(contentWords(`${x.title} ${x.pitch}`))))
  const df = {}
  for (const s of sets) for (const w of s) df[w] = (df[w] || 0) + 1
  const common = ideas.length >= 4 ? Object.keys(df).filter((w) => df[w] > ideas.length / 2).sort() : []
  const kept = sets.map((s) => s.filter((w) => !common.includes(w)))
  const found = []
  for (let i = 0; i < ideas.length; i += 1) {
    for (let j = i + 1; j < ideas.length; j += 1) {
      const shared = kept[j].filter((w) => kept[i].includes(w)).sort()
      const union = new Set(kept[i].concat(kept[j])).size
      const score = union ? shared.length / union : 0
      if (score >= o.threshold) {
        const ci = oneLine(ideas[i].cluster)
        found.push({ a: ideas[i].id, b: ideas[j].id, score: Math.round(score * 100) / 100, shared, same_cluster: !!ci && ci === oneLine(ideas[j].cluster), i, j })
      }
    }
  }
  found.sort((p, q) => (q.score - p.score) || (p.i - q.i) || (p.j - q.j))
  return {
    pairs: found.slice(0, o.max).map((p) => ({ a: p.a, b: p.b, score: p.score, shared: p.shared, same_cluster: p.same_cluster })),
    common,
    cut: Math.max(0, found.length - o.max),
  }
}

// Merge groups of near-duplicates. The survivor is the idea with the strongest
// basis (evidence, then prior-art, then argument, then none), then the earliest
// in ideas.json. It keeps its own pitch and scores, gains the absorbed ideas'
// basis links and lists them in merged_from.
const BASIS_RANK = { evidence: 3, 'prior-art': 2, argument: 1 }
function basisRank(x) {
  const b = x && x.basis && typeof x.basis === 'object' ? x.basis : {}
  return oneLine(b.text) ? (BASIS_RANK[b.type] || 0) : 0
}
function applyMerges(ideas, groups) {
  if (!Array.isArray(ideas)) return { errors: ['ideas.json is not a JSON array'], field: [], merges: [] }
  if (!Array.isArray(groups)) return { errors: ['merges.json must be a JSON array of {"ids": [...], "reason": "..."}'], field: ideas, merges: [] }
  const errors = []
  const pos = {}
  ideas.forEach((x, i) => { if (x && typeof x.id === 'string') pos[x.id] = i })
  const taken = {}
  const merges = []
  groups.forEach((g, k) => {
    const where = `merge ${k + 1}`
    const ids = g && Array.isArray(g.ids) ? g.ids : null
    const before = errors.length
    if (!ids || ids.length < 2) { errors.push(`${where}: ids needs 2 or more idea IDs`); return }
    if (!oneLine(g.reason)) errors.push(`${where}: reason is empty`)
    for (const id of ids) {
      if (!Object.prototype.hasOwnProperty.call(pos, id)) errors.push(`${where}: ${id} is not in ideas.json`)
      else if (taken[id]) errors.push(`${where}: ${id} is already in merge ${taken[id]}`)
      else taken[id] = k + 1
    }
    if (errors.length > before) return
    const order = ids.slice().sort((p, q) => (basisRank(ideas[pos[q]]) - basisRank(ideas[pos[p]])) || (pos[p] - pos[q]))
    merges.push({ kept: order[0], absorbed: order.slice(1).sort((p, q) => pos[p] - pos[q]), reason: oneLine(g.reason) })
  })
  if (errors.length) return { errors, field: ideas, merges: [] }
  const absorbed = {}
  const byKept = {}
  for (const m of merges) { byKept[m.kept] = m; for (const id of m.absorbed) absorbed[id] = true }
  const field = []
  for (const x of ideas) {
    if (absorbed[x.id]) continue
    const m = byKept[x.id]
    if (!m) { field.push(x); continue }
    const links = []
    const add = (y) => {
      for (const u of (y.basis && Array.isArray(y.basis.links) ? y.basis.links : [])) {
        if (typeof u === 'string' && u.trim() && !links.includes(u.trim())) links.push(u.trim())
      }
    }
    add(x)
    for (const id of m.absorbed) add(ideas[pos[id]])
    const basis = Object.assign({ type: 'argument', text: '' }, x.basis && typeof x.basis === 'object' ? x.basis : {}, { links })
    field.push(Object.assign({}, x, { basis, merged_from: m.absorbed.slice() }))
  }
  return { errors: [], field, merges }
}

// The workflow needs only these fields of each idea; leaving out frames,
// adhd's sub-scores and deepening text keeps the args small.
function trimIdea(x) {
  const b = x.basis && typeof x.basis === 'object' ? x.basis : {}
  const out = {
    id: x.id,
    title: x.title,
    pitch: x.pitch,
    basis: {
      type: ['evidence', 'prior-art', 'argument'].includes(b.type) ? b.type : 'argument',
      text: typeof b.text === 'string' ? b.text : '',
      links: Array.isArray(b.links) ? b.links.filter((u) => typeof u === 'string' && u.trim()) : [],
    },
    cluster: typeof x.cluster === 'string' ? x.cluster : '',
  }
  if (x.scores && typeof x.scores.weighted === 'number' && isFinite(x.scores.weighted)) out.scores = { weighted: x.scores.weighted }
  if (Array.isArray(x.merged_from) && x.merged_from.length) out.merged_from = x.merged_from.slice()
  return out
}

function buildArgs(inputs, field, run, tag, merges) {
  const inp = inputs && typeof inputs === 'object' && !Array.isArray(inputs) ? inputs : {}
  const errors = []
  const ids = field.map((x) => x.id)
  const keep = Array.isArray(inp.keep) && inp.keep.length ? inp.keep : null
  if (keep) for (const id of keep) if (!ids.includes(id)) errors.push(`inputs.keep lists ${id}, which is not in field.json`)
  const entered = keep ? field.filter((x) => keep.includes(x.id)) : field
  const cut = keep ? field.filter((x) => !keep.includes(x.id)).map((x) => ({ id: x.id, reason: oneLine(inp.cut_reason) || 'left out at the cost gate' })) : []
  const a = {
    run: stripSlash(run),
    run_tag: tag,
    date: inp.date,
    title: oneLine(inp.title) || 'Idea tournament',
    problem: typeof inp.problem === 'string' ? inp.problem.trim() : inp.problem,
    constraints: typeof inp.constraints === 'string' ? inp.constraints.trim() : '',
  }
  if (typeof inp.evidence_summary === 'string' && inp.evidence_summary.trim()) a.evidence_summary = inp.evidence_summary.trim()
  if (inp.evidence_check != null) a.evidence_check = inp.evidence_check
  a.ideas = entered.map(trimIdea)
  a.merges = Array.isArray(merges) ? merges : []
  a.not_entered = (Array.isArray(inp.not_entered) ? inp.not_entered : []).concat(cut)
  a.tools = inp.tools && typeof inp.tools === 'object' ? inp.tools : {}
  a.config = inp.config && typeof inp.config === 'object' ? inp.config : {}
  return { args: a, errors }
}

function smokePrompt() {
  const brief = briefText('People forget to water their house plants while they travel.', 'HARD: no physical hardware', 'Plant owners say plants die while they are away (a test brief with no links).')
  const card = (title, pitch) => [
    `Title: ${title}`, `Pitch: ${pitch}`, 'Basis: none given', 'Basis links: none', 'Prior-art searches: all required searches ran',
    'Nearest products:', '  none found', 'Nearest papers:', '  none found', 'Novelty distance: 1 of 3 (a test card)',
    'Key risk: not stated', 'Cheapest test: not stated', 'Demand signals seen during the searches: none found',
  ].join('\n')
  return codexPrompt(judgePrompt(brief, card('Watering reminder app', 'A phone app that reminds owners to water each plant on its own schedule.'),
    card('Self-watering pot', 'A pot with a water tank that feeds the soil for two weeks.')))
}

const HELPER_USAGE = [
  'commands:',
  '  pairs <run>                 list near-duplicate candidates in <run>/ideas.json',
  '  merge <run> <tag>           apply .tournament/<tag>/merges.json; write field.json and merges-applied.json',
  '  cap <run> <tag> <k>         print the k ideas to keep, every cluster in play',
  '  estimate <n> [config-json]  print the agent and Codex call estimate',
  '  smoke <run> <tag>           write the Codex smoke-test files and smoke.sh, the relays\' exact command',
  '  args <run> <tag>            build and check .tournament/<tag>/args.json; print the cost line',
  '  prompt <run> <tag> <id>     print the searcher prompt for one idea in args.json',
  '  extract <result-file> <run> write the four files from a finished run; print the summary',
  '  settle <run> [<id> <ref> <status> [note]]   record a citation checked after the run in all three files; alone, list what is left to settle',
  '  fallback <run> <tag> search|check|files     the reduced method without the Workflow tool (references/fallback.md)',
]

function cli(argv, io) {
  const out = []
  const say = (s) => { out.push(String(s)) }
  const finish = (code) => ({ code, out: out.length ? `${out.join('\n')}\n` : '' })
  const fail = (s) => { say(`ERROR: ${s}`); return finish(1) }
  const readJson = (p) => JSON.parse(io.readFileSync(p, 'utf8'))
  const writeJson = (p, v) => io.writeFileSync(p, `${JSON.stringify(v, null, 1)}\n`)
  const list = Array.isArray(argv) ? argv : []
  const cmd = list[0]
  const rest = list.slice(1)
  const tdirOf = (run, tag) => {
    if (!/^[A-Za-z0-9_-]{1,40}$/.test(String(tag || ''))) throw new Error('the run tag must be 1 to 40 letters, digits, - or _')
    return `${stripSlash(run)}/.tournament/${tag}`
  }
  // Writes the output files into run. A file on disk that is about to change or
  // go is kept first in <tdir>/previous/: the first copy of a name is never
  // overwritten, and a later, different one goes to previous/<name>.<n>. An
  // output file that this result lacks is removed, so no earlier run's copy
  // looks current.
  const writeOutputs = (run, tdir, files) => {
    const names = Object.keys(files)
    const prev = `${tdir}/previous`
    io.mkdirSync(prev, { recursive: true })
    const kept = []
    const removed = []
    for (const n of OUTPUT_FILES) {
      if (!io.existsSync(`${run}/${n}`)) continue
      const cur = io.readFileSync(`${run}/${n}`, 'utf8')
      if (names.includes(n) && cur === files[n]) continue
      let dest = `${prev}/${n}`
      let same = false
      for (let k = 2; io.existsSync(dest) && !same; k += 1) {
        if (io.readFileSync(dest, 'utf8') === cur) same = true
        else dest = `${prev}/${n}.${k}`
      }
      if (!same) { io.writeFileSync(dest, cur); kept.push(dest) }
    }
    for (const n of names) io.writeFileSync(`${run}/${n}`, files[n])
    for (const n of OUTPUT_FILES) {
      if (!names.includes(n) && io.existsSync(`${run}/${n}`)) { io.unlinkSync(`${run}/${n}`); removed.push(n) }
    }
    return { names, kept, removed, prev }
  }
  const reportWrite = (run, w) => {
    say(`Wrote ${w.names.map((n) => `${run}/${n}`).join(', ')}.`)
    if (w.kept.length) say(`Kept the earlier versions: ${w.kept.join(', ')}.`)
    if (w.removed.length) say(`Removed ${w.removed.join(', ')} from ${run}: this run did not write ${w.removed.length === 1 ? 'that file' : 'those files'}, so an earlier run's copy would have looked current. The earlier copies are in ${w.prev}/.`)
  }
  const readReply = (p) => (io.existsSync(p) ? headlessReply(io.readFileSync(p, 'utf8')) : null)
  try {
    if (cmd === 'pairs') {
      const ideas = readJson(`${stripSlash(rest[0])}/ideas.json`)
      const r = nearPairs(ideas)
      say(`${ideas.length} ideas. Words shared by more than half of them are ignored: ${r.common.join(', ') || 'none'}.`)
      if (!r.pairs.length) say('No pair shares enough distinctive words. Still scan each cluster by eye.')
      for (const p of r.pairs) say(`${p.a} ~ ${p.b}  overlap ${p.score}${p.same_cluster ? ', same cluster' : ''}: ${p.shared.join(', ')}`)
      if (r.cut) say(`(${r.cut} weaker pairs not shown)`)
      return finish(0)
    }
    if (cmd === 'merge') {
      const run = stripSlash(rest[0])
      const tdir = tdirOf(run, rest[1])
      const ideas = readJson(`${run}/ideas.json`)
      const mpath = `${tdir}/merges.json`
      const groups = io.existsSync(mpath) ? readJson(mpath) : []
      const r = applyMerges(ideas, groups)
      if (r.errors.length) return fail(r.errors.join('\n'))
      io.mkdirSync(tdir, { recursive: true })
      writeJson(`${tdir}/field.json`, r.field)
      writeJson(`${tdir}/merges-applied.json`, r.merges)
      for (const m of r.merges) say(`merge: ${m.kept} absorbed ${m.absorbed.join(', ')} (${m.reason})`)
      say(`field.json: ${r.field.length} ideas (${ideas.length} in ideas.json, ${ideas.length - r.field.length} absorbed)`)
      return finish(0)
    }
    if (cmd === 'cap') {
      const field = readJson(`${tdirOf(rest[0], rest[1])}/field.json`)
      const k = Number(rest[2])
      if (!Number.isInteger(k) || k < 2) return fail('k must be a whole number of 2 or more')
      say(capField(field, k).join(' '))
      return finish(0)
    }
    if (cmd === 'estimate') {
      const n = Number(rest[0])
      if (!Number.isInteger(n) || n < 2) return fail('n must be a whole number of 2 or more')
      say(JSON.stringify(estimateCost(n, rest[1] ? JSON.parse(rest[1]) : {})))
      return finish(0)
    }
    if (cmd === 'smoke') {
      const tdir = tdirOf(rest[0], rest[1])
      const inputs = io.existsSync(`${tdir}/inputs.json`) ? readJson(`${tdir}/inputs.json`) : {}
      const r = resolveConfig(inputs.config)
      if (r.errors.length) return fail(r.errors.join('; '))
      const dir = `${tdir}/codex`
      io.mkdirSync(dir, { recursive: true })
      const f = { dir, base: `${dir}/smoke`, prompt: `${dir}/smoke.prompt.txt`, schema: `${dir}/smoke.schema.json`, out: `${dir}/smoke.out.json`, log: `${dir}/smoke.log` }
      io.writeFileSync(f.prompt, smokePrompt())
      io.writeFileSync(f.schema, `${JSON.stringify(JUDGE_SCHEMA, null, 2)}\n`)
      const command = `rm -f '${f.out}' '${f.log}'; ${codexCommand(f, Object.assign({}, r.cfg, { codex_timeout_s: Math.min(r.cfg.codex_timeout_s, 240) }))}; cat '${f.out}' 2>/dev/null; echo`
      io.writeFileSync(`${dir}/smoke.sh`, `${command}\n`)
      say(`Wrote ${dir}/smoke.sh, the relays' exact Codex command on a test prompt. Run it with: bash '${dir}/smoke.sh'`)
      return finish(0)
    }
    if (cmd === 'args') {
      const run = stripSlash(rest[0])
      const tag = rest[1]
      const tdir = tdirOf(run, tag)
      const inputs = readJson(`${tdir}/inputs.json`)
      const field = readJson(`${tdir}/field.json`)
      const merges = io.existsSync(`${tdir}/merges-applied.json`) ? readJson(`${tdir}/merges-applied.json`) : []
      const b = buildArgs(inputs, field, run, tag, merges)
      const v = validateArgs(b.args)
      const errs = b.errors.concat(v.errors)
      if (errs.length) return fail(errs.join('\n'))
      writeJson(`${tdir}/args.json`, b.args)
      const n = b.args.ideas.length
      const e = estimateCost(n, b.args.config)
      const mtok = (t) => (t / 1e6).toFixed(2)
      const servers = Object.keys(b.args.tools).filter((k) => b.args.tools[k])
      say(`args.json written: ${tdir}/args.json`)
      say(`Field: ${n} ideas entered${b.args.not_entered.length ? `, ${b.args.not_entered.length} not entered` : ''}.`)
      say(`Rounds ${e.rounds}, matches ${e.matches}${v.cfg.codex ? `, ${e.codex_matches} of them with Codex judges` : ''}.`)
      say(`Agents: ${e.agents_min} to ${e.agents_max} (2 per idea, 2 per match, 1 more per split; each retry or Codex failure adds 1).`)
      say(v.cfg.codex
        ? `Codex: ${e.codex_calls_min} to ${e.codex_calls_max} calls, about ${mtok(e.codex_tokens_min)} to ${mtok(e.codex_tokens_max)} million Codex tokens. Idea cards go to OpenAI in those calls.`
        : 'Codex: off. Every judge is Claude, the model family that wrote the ideas.')
      say(`Search: ${servers.length ? `${servers.join(', ')}, plus WebSearch and gh` : 'WebSearch and gh only'}${v.cfg.confidential ? '; confidential: queries keep the ideas\' own wording out' : ''}.`)
      if (v.cfg.confidential && v.cfg.codex) say('Confidential: ask the user before launching whether idea cards may go to OpenAI for the Codex judgments. On a no, set config.codex to false and run args again.')
      if (n > 16) say(`More than 16 ideas: ask the user before launching (run all ${n}, keep 16, pick, or cancel).`)
      return finish(0)
    }
    if (cmd === 'prompt') {
      const tdir = tdirOf(rest[0], rest[1])
      if (!io.existsSync(`${tdir}/args.json`)) return fail(`${tdir}/args.json is missing; run the args command first`)
      const a = readJson(`${tdir}/args.json`)
      const x = (a.ideas || []).find((i) => i.id === rest[2])
      if (!x) return fail(`${rest[2]} is not in args.json`)
      say(searchPrompt(ideaInfo(x), a.problem, a.tools || {}, resolveConfig(a.config).cfg))
      return finish(0)
    }
    if (cmd === 'extract') {
      const file = rest[0]
      const run = stripSlash(rest[1])
      if (!file || !run) return fail('usage: extract <result-file> <run>')
      const d = readJson(file)
      const res = d && typeof d === 'object' && !Array.isArray(d) && d.result !== undefined ? d.result : d
      if (!res || typeof res !== 'object' || Array.isArray(res)) return fail(`${file} holds no tournament result`)
      if (!res.files || typeof res.files !== 'object') return fail(`the result has no files${res.error ? `: ${res.error}` : ''}`)
      if (stripSlash(res.run) !== run) return fail(`the result belongs to ${res.run}, not ${run}`)
      const names = Object.keys(res.files)
      for (const n of names) if (!OUTPUT_FILES.includes(n)) return fail(`unexpected file name in the result: ${n}`)
      const tdir = tdirOf(run, res.run_tag)
      const w = writeOutputs(run, tdir, res.files)
      writeJson(`${tdir}/result.json`, res)
      const problems = []
      for (const n of names) {
        const lines = countLines(io.readFileSync(`${run}/${n}`, 'utf8'))
        if (res.file_lines && res.file_lines[n] !== lines) problems.push(`${n} has ${lines} lines on disk; the result says ${res.file_lines[n]}`)
      }
      let pending = []
      if (names.includes('prior-art.json')) { try { pending = pendingCitations(JSON.parse(io.readFileSync(`${run}/prior-art.json`, 'utf8'))) } catch (e) { problems.push('prior-art.json does not parse') } }
      reportWrite(run, w)
      say(problems.length ? `PROBLEMS: ${problems.join('; ')}` : 'Line counts match the result.')
      if (res.ok !== true) say(`The run stopped early: ${res.error || 'no reason given'}.${names.includes('shortlist.md') ? '' : ' It wrote no shortlist.md.'}`)
      const s = res.summary || {}
      const k = s.counts || {}
      if (k.matches !== undefined) say(`Counts: ${k.entered} entered, ${k.rounds} rounds, ${k.matches} matches, ${k.judgments} judgments (${k.codex_judgments} by Codex, ${k.codex_substitutions} Codex slots taken by Claude, ${k.empty_slots} empty), ${k.splits} splits, ${k.draws} draws.`)
      if (s.citations) say(`Citations: ${s.citations.verified} verified, ${s.citations.unreachable} page not confirmed, ${s.citations.unchecked} not checked, ${s.citations.dropped} dropped.`)
      const warns = Array.isArray(res.warnings) ? res.warnings : []
      if (warns.length) { say('Warnings:'); for (const w of warns) say(`- ${w}`) }
      const dropped = Array.isArray(s.dropped_citations) ? s.dropped_citations : []
      if (dropped.length) { say('Dropped citations (fabricated or wrong; they count for nothing):'); for (const x of dropped) say(`- ${x.id} ${x.ref} ${x.kind} "${x.label}" (${x.status}) ${x.url}`) }
      const unchecked = Array.isArray(s.unchecked_citations) ? s.unchecked_citations : []
      if (unchecked.length) { say('Not checked yet (check and settle each one now):'); for (const x of unchecked) say(`- ${x.id} ${x.ref} ${x.kind} "${x.label}" ${x.url}`) }
      const unconfirmed = pending.filter((x) => x.check === 'unreachable')
      if (unconfirmed.length) { say('Paper page not confirmed (re-check and settle each one now):'); for (const x of unconfirmed) say(`- ${x.id} ${x.ref} paper "${x.label}" ${x.url}`) }
      const audit = Array.isArray(res.codex_audit) ? res.codex_audit : []
      if (audit.length) {
        const bad = []
        for (const c of audit) {
          let why = ''
          try {
            const fileJ = JSON.stringify(JSON.parse(io.readFileSync(`${c.base}.out.json`, 'utf8')))
            const rawJ = JSON.stringify(JSON.parse(String(c.raw).trim()))
            const logT = io.readFileSync(`${c.base}.log`, 'utf8')
            if (fileJ !== rawJ) why = 'the output file differs from the verdict used'
            else if (!/OpenAI Codex/.test(logT) || !/tokens used/i.test(logT)) why = 'the log lacks the Codex header or token count'
          } catch (e) { why = `cannot read its files (${oneLine(e.message).slice(0, 120)})` }
          if (why) bad.push(`${c.base}: ${why}`)
        }
        say(bad.length ? `Codex audit: ${bad.length} of ${audit.length} Codex judgments do not match their files:` : `Codex audit: all ${audit.length} Codex judgments match their output file and log.`)
        for (const b of bad) say(`- ${b}`)
      }
      const sl = Array.isArray(s.shortlist) ? s.shortlist : []
      if (sl.length) {
        say('Shortlist:')
        say('| Rank | ID | Title | Points | Record | Novelty distance | Key risk |')
        say('|---|---|---|---|---|---|---|')
        for (const x of sl) say(`| ${x.rank} | ${x.id} | ${cell(x.title)} | ${x.points} | ${x.record} | ${x.novelty_distance} | ${cell(x.key_risk)} |`)
      }
      return finish(problems.length ? 1 : 0)
    }
    if (cmd === 'settle') {
      const run = stripSlash(rest[0])
      if (!run) return fail('usage: settle <run> [<id> <ref> <status> [note]]')
      const paPath = `${run}/prior-art.json`
      const pa = readJson(paPath)
      if (!Array.isArray(pa)) return fail('prior-art.json is not a JSON array')
      const listLeft = () => {
        const left = pendingCitations(pa)
        if (!left.length) { say('Nothing left to settle: no citation is unchecked, and every paper resolved or was dropped.'); return }
        say(`${left.length} left to settle:`)
        for (const x of left) say(`- ${x.id} ${x.ref} ${x.kind} "${x.label}" (${checkText(x.check)}) ${x.url}`)
      }
      if (rest.length === 1) { listLeft(); return finish(0) }
      const [id, ref, status] = rest.slice(1, 4)
      const note = oneLine(rest.slice(4).join(' '))
      if (!SETTLE_STATUSES.includes(status)) return fail(`status must be one of ${SETTLE_STATUSES.join(', ')}`)
      const e = pa.find((x) => x && x.id === id)
      if (!e || e.entered_tournament === false) return fail(`${id} has no prior-art entry with citations`)
      let kind = null
      let list = null
      let item = null
      for (const [l, k] of JSON_LISTS) {
        const it = (Array.isArray(e[l]) ? e[l] : []).find((x) => x && x.ref === ref)
        if (it) { kind = k; list = l; item = it; break }
      }
      if (!item) {
        if ((e.dropped_citations || []).some((x) => x && x.ref === ref)) return fail(`${id} ${ref} is already dropped`)
        const noRefs = JSON_LISTS.some(([l]) => (e[l] || []).some((x) => x && x.ref === undefined))
        return fail(`${id} has no citation ${ref} in prior-art.json${noRefs ? '; this prior-art.json carries no refs, so it predates the settle command' : ''}`)
      }
      if (kind === 'paper' && status === 'unreachable') return fail('a paper must resolve: settle it as verified, mismatch, or not_found when nothing resolves it')
      const old = item.check
      if (old !== 'unchecked' && old !== 'unreachable') return fail(`${id} ${ref} is already ${old}`)
      const dropped = status === 'not_found' || status === 'mismatch'
      const label = jsonLabel(kind, item)
      const ndBefore = e.novelty_distance
      if (!dropped || list === 'basis_links') item.check = status
      if (dropped) {
        if (list !== 'basis_links') e[list] = e[list].filter((x) => x !== item)
        e.dropped_citations = (Array.isArray(e.dropped_citations) ? e.dropped_citations : []).concat([{ ref, kind, label, url: item.url, check: status, note: note || 'checked after the run', actual_title: '' }])
      }
      const renovelty = dropped && (kind === 'product' || kind === 'paper')
      const matches = (e.products || []).map((p) => Object.assign({ kind: 'product' }, p)).concat((e.papers || []).map((p) => Object.assign({ kind: 'paper' }, p)))
      const nov = noveltyFrom(matches, { complete: !!e.searches_complete, missing: Array.isArray(e.missing_searches) ? e.missing_searches : [] })
      const near = nov.nearest ? matches.find((m) => m.ref === nov.nearest) : null
      if (renovelty) {
        e.novelty_distance = nov.value
        e.novelty_basis = nov.basis
        e.novelty_capped = nov.capped
        e.difference = near ? `vs ${oneLine(labelOf(near))}: ${near.difference}` : 'No surviving match to differ from.'
      }
      io.writeFileSync(paPath, `${JSON.stringify(pa, null, 1)}\n`)
      const s = { kind, ref, url: item.url, label, old, status, note, dropped, renovelty, near, nd_before: ndBefore, tally: jsonTally(pa) }
      const done = ['prior-art.json']
      const notes = []
      let judged = false
      if (io.existsSync(`${run}/prior-art.md`)) {
        const r = settlePriorArtMd(io.readFileSync(`${run}/prior-art.md`, 'utf8'), e, s)
        io.writeFileSync(`${run}/prior-art.md`, r.text)
        done.push('prior-art.md')
        if (!r.section) notes.push(`prior-art.md has no section for ${id}; only its counts line changed`)
        else if (!r.found) notes.push(`prior-art.md: the line for ${ref} was not found; a "Checked after the run" line was added to ${id}'s section`)
      }
      if (io.existsSync(`${run}/shortlist.md`)) {
        const t = io.readFileSync(`${run}/shortlist.md`, 'utf8')
        if (/^\d{4}-\d{2}-\d{2}\. No tournament ran/m.test(t)) {
          const title = ((/^# Shortlist: (.*)$/m.exec(t) || [])[1] || 'Idea tournament').trim()
          const date = (/^(\d{4}-\d{2}-\d{2})\. No tournament ran/m.exec(t) || [])[1]
          io.writeFileSync(`${run}/shortlist.md`, renderFallbackShortlistMd(pa, title, date, humanRanks(t)))
          done.push('shortlist.md')
        } else {
          judged = true
          const r = settleShortlistMd(t, e, s)
          if (r.card) { io.writeFileSync(`${run}/shortlist.md`, r.text); done.push('shortlist.md') } else notes.push(`${id} has no card in shortlist.md`)
        }
      }
      say(`${id} ${ref} ${kind} "${label}": ${checkText(old)} -> ${checkText(status)}. Updated ${done.join(', ')}.`)
      if (renovelty && e.novelty_distance !== ndBefore) say(`Novelty distance of ${id}: ${ndBefore} -> ${e.novelty_distance} (${e.novelty_basis}).${judged ? ` The judges saw ${ndBefore}; tournament.md keeps that record.` : ''}`)
      for (const n of notes) say(`Note: ${n}.`)
      listLeft()
      return finish(0)
    }
    if (cmd === 'fallback') {
      const run = stripSlash(rest[0])
      const tdir = tdirOf(run, rest[1])
      const stage = rest[2]
      if (!['search', 'check', 'files'].includes(stage)) return fail('usage: fallback <run> <tag> search|check|files')
      if (!io.existsSync(`${tdir}/args.json`)) return fail(`${tdir}/args.json is missing; run the args command first`)
      const a = readJson(`${tdir}/args.json`)
      const v = validateArgs(a)
      if (v.errors.length) return fail(v.errors.join('\n'))
      const dir = `${tdir}/fallback`
      io.mkdirSync(dir, { recursive: true })
      if (stage === 'search') {
        io.writeFileSync(`${dir}/search.schema.json`, `${JSON.stringify(PRIOR_ART_SCHEMA)}\n`)
        const lines = v.ideas.map((x) => {
          io.writeFileSync(`${dir}/${x.id}.search.txt`, `${searchPrompt(ideaInfo(x), a.problem, {}, v.cfg)}\n`)
          return headlessLine(dir, `${x.id}.search`, 'search.schema.json')
        })
        io.writeFileSync(`${dir}/run-search.sh`, `${lines.join('\n')}\nwait\n`)
        say(`Wrote ${lines.length} searcher prompts and ${dir}/run-search.sh. The searchers use WebSearch, WebFetch, gh and curl only.`)
        say(`Run it in the background: bash '${dir}/run-search.sh'`)
        return finish(0)
      }
      if (stage === 'check') {
        io.writeFileSync(`${dir}/check.schema.json`, `${JSON.stringify(CHECK_SCHEMA)}\n`)
        const lines = []
        const missing = []
        for (const x of v.ideas) {
          const found = readReply(`${dir}/${x.id}.search.json`)
          if (!validFound(found)) { missing.push(x.id); continue }
          const refs = assignRefs(x, found)
          if (!refs.all.length) continue
          io.writeFileSync(`${dir}/${x.id}.check.txt`, `${checkPrompt(ideaInfo(x), refs, {})}\n`)
          lines.push(headlessLine(dir, `${x.id}.check`, 'check.schema.json'))
        }
        io.writeFileSync(`${dir}/run-check.sh`, `${lines.join('\n')}\nwait\n`)
        say(`Wrote ${lines.length} checker prompts and ${dir}/run-check.sh. Run it in the background: bash '${dir}/run-check.sh'`)
        if (missing.length) say(`No usable searcher reply for ${missing.join(', ')}: rerun their lines of run-search.sh once, or go on and they are recorded as not entered.`)
        return finish(0)
      }
      const entries = v.ideas.map((x) => {
        const found = readReply(`${dir}/${x.id}.search.json`)
        if (!validFound(found)) return failedEntry(x, 'the headless searcher returned no usable result')
        const refs = assignRefs(x, found)
        if (!refs.all.length) return buildPriorArt(x, found, refs, { items: [] })
        const chk = readReply(`${dir}/${x.id}.check.json`)
        return buildPriorArt(x, found, refs, chk && Array.isArray(chk.items) ? chk : null)
      })
      const tally = citationTally(entries)
      const excluded = entries.filter((e) => e.status !== 'ok').map((e) => ({ id: e.id, reason: `prior-art check failed: ${e.fail_reason}` }))
      const warnings = excluded.map((x) => `${x.id} was not checked: ${x.reason}.`)
      if (tally.dropped.length) warnings.push(`${plural(tally.dropped.length, 'citation was', 'citations were')} dropped as fabricated or wrong; see prior-art.md.`)
      if (tally.unchecked.length) warnings.push(`${plural(tally.unchecked.length, 'citation is', 'citations are')} marked "not checked"; settle each one before the user picks.`)
      const capped = entries.filter((e) => e.status === 'ok' && e.novelty_capped).map((e) => e.id)
      if (capped.length) warnings.push(`Novelty capped at 2 for ${capped.join(', ')}: a required search did not run.`)
      const title = oneLine(a.title) || 'Idea tournament'
      const pctx = { title, date: a.date, entries, citations: tally.citations }
      const paText = priorArtJson(pctx)
      const files = {
        'prior-art.json': paText,
        'prior-art.md': renderPriorArtMd(pctx),
        'tournament.md': renderFallbackTournamentMd({
          title, date: a.date, warnings, evidence_check: a.evidence_check,
          checked: entries.filter((e) => e.status === 'ok').map((e) => e.id),
          merges: Array.isArray(a.merges) ? a.merges : [],
          not_entered: (Array.isArray(a.not_entered) ? a.not_entered : []).map((x) => ({ id: oneLine(x && x.id), reason: oneLine(x && x.reason) })),
          excluded,
        }),
        'shortlist.md': renderFallbackShortlistMd(JSON.parse(paText), title, a.date, {}),
      }
      reportWrite(run, writeOutputs(run, tdir, files))
      say(`Prior-art check: ${entries.length - excluded.length} of ${entries.length} ideas checked. Citations: ${tally.citations.verified} verified, ${tally.citations.unreachable} page not confirmed, ${tally.citations.unchecked} not checked, ${tally.citations.dropped} dropped.`)
      for (const w2 of warnings) say(`- ${w2}`)
      const left = pendingCitations(JSON.parse(paText))
      if (left.length) { say('Settle each of these before the user picks:'); for (const x of left) say(`- ${x.id} ${x.ref} ${x.kind} "${x.label}" (${checkText(x.check)}) ${x.url}`) }
      return finish(0)
    }
    say(HELPER_USAGE.join('\n'))
    return finish(cmd ? 1 : 0)
  } catch (e) {
    return fail(e && e.message ? e.message : String(e))
  }
}
// ==== PURE-BLOCK-END ====

// ---- orchestration: every agent() call goes through ask(), which pins the model ----
function ask(prompt, label, phaseName, schema) {
  return agent(prompt, { label, phase: phaseName, schema, model: 'opus' })
}

// First key of every result: the task notification shows only the start of it.
const NEXT_STEP = 'idea-tournament step 7: run the helper\'s extract command on this notification\'s output file; never copy files from this text'

async function main() {
  const v = validateArgs(A)
  if (v.errors.length) {
    log(`idea-tournament: bad args, nothing spawned: ${v.errors.join('; ')}`)
    return { next: 'idea-tournament: no agent ran; fix this error with the helper\'s args command and launch again', ok: false, error: v.errors.join('; ') }
  }
  const cfg = v.cfg
  const ideas = v.ideas
  const tools = A.tools || {}
  const title = oneLine(A.title) || 'Idea tournament'
  const warnings = []
  const notEntered = (A.not_entered || []).map((x) => ({ id: oneLine(x && x.id), reason: oneLine(x && x.reason) }))
  const merges = A.merges || []
  const codexAudit = []

  // ---- step 3: prior art, one searcher and one fresh checker per idea ----
  phase('Prior art')
  log(`Prior art: ${ideas.length} ideas, one searcher and one citation checker each`)
  const paResults = await pipeline(ideas,
    async (idea) => {
      const info = ideaInfo(idea)
      let found = await ask(searchPrompt(info, A.problem, tools, cfg), `prior-art:${idea.id}`, 'Prior art', PRIOR_ART_SCHEMA)
      if (!validFound(found)) {
        log(`prior-art:${idea.id} ${found ? 'returned an unusable result' : 'failed'}; retrying once`)
        found = await ask(searchPrompt(info, A.problem, tools, cfg), `prior-art:${idea.id}:retry`, 'Prior art', PRIOR_ART_SCHEMA)
      }
      return validFound(found) ? found : null
    },
    async (found, idea) => {
      if (!found) return failedEntry(idea, 'the prior-art search failed twice')
      const info = ideaInfo(idea)
      const refs = assignRefs(idea, found)
      if (!refs.all.length) return buildPriorArt(idea, found, refs, { items: [] })
      let chk = await ask(checkPrompt(info, refs, tools), `check:${idea.id}`, 'Prior art', CHECK_SCHEMA)
      if (!chk || !Array.isArray(chk.items)) {
        log(`check:${idea.id} failed; retrying once`)
        chk = await ask(checkPrompt(info, refs, tools), `check:${idea.id}:retry`, 'Prior art', CHECK_SCHEMA)
      }
      if (!chk || !Array.isArray(chk.items)) {
        log(`check:${idea.id} failed twice; its citations stay marked unchecked`)
        chk = null
      }
      return buildPriorArt(idea, found, refs, chk)
    })

  const entries = ideas.map((idea, i) => paResults[i] || failedEntry(idea, 'the prior-art check crashed'))
  const entered = entries.filter((e) => e.status === 'ok')
  const excluded = entries.filter((e) => e.status !== 'ok').map((e) => ({ id: e.id, reason: `prior-art check failed: ${e.fail_reason}` }))
  for (const x of excluded) { log(`Not entered: ${x.id}: ${x.reason}`); warnings.push(`${x.id} did not enter: ${x.reason}.`) }

  const tally = citationTally(entered)
  const citations = tally.citations
  const droppedList = tally.dropped
  const uncheckedList = tally.unchecked
  for (const d of droppedList) log(`Dropped citation ${d.id} ${d.ref} (${d.kind}, ${d.status}): ${d.label}`)
  if (droppedList.length) warnings.push(`${plural(droppedList.length, 'citation was', 'citations were')} dropped as fabricated or wrong; see prior-art.md.`)
  if (uncheckedList.length) warnings.push(`${plural(uncheckedList.length, 'citation is', 'citations are')} marked "not checked"; the skill settles them after the run.`)
  const capped = entered.filter((e) => e.novelty_capped).map((e) => e.id)
  if (capped.length) warnings.push(`Novelty capped at 2 for ${capped.join(', ')}: a required search did not run.`)
  const ev = A.evidence_check
  if (!ev || ev.present === false) warnings.push('No problem evidence file: judges weighed evidence from each idea\'s basis only.')
  else if (ev.thin) warnings.push('The problem evidence is thin; see the evidence check below.')
  if (!cfg.codex) warnings.push('Codex was off, so every judge was Claude, the same model family that wrote the ideas.')

  const priorCtx = { title, date: A.date, entries, citations }
  const priorFiles = { 'prior-art.json': priorArtJson(priorCtx), 'prior-art.md': renderPriorArtMd(priorCtx) }
  if (entered.length < 2) {
    log('Fewer than 2 ideas survived the prior-art check: no tournament')
    const lines = {}
    for (const name of Object.keys(priorFiles)) lines[name] = countLines(priorFiles[name])
    return { next: NEXT_STEP, ok: false, error: 'fewer than 2 ideas survived the prior-art check', run: A.run, run_tag: A.run_tag, warnings, file_lines: lines, files: priorFiles }
  }

  // ---- step 4: Swiss tournament ----
  phase('Tournament')
  const seeds = seedOrder(entered.map((e) => ideas.find((x) => x.id === e.id)))
  const seedRank = {}
  seeds.forEach((id, i) => { seedRank[id] = i + 1 })
  const paOf = {}
  const titleOf = {}
  const ndOf = {}
  const cards = {}
  for (const e of entered) { paOf[e.id] = e; titleOf[e.id] = e.title; ndOf[e.id] = e.novelty_distance; cards[e.id] = judgeCard(e) }
  const brief = briefText(A.problem, A.constraints, A.evidence_summary)
  const rounds = roundsFor(seeds.length, cfg)
  if (cfg.rounds > rounds) warnings.push(`Rounds capped at ${rounds}, the most this field allows without rematches.`)
  const points = {}
  const met = {}
  const hadBye = {}
  for (const id of seeds) { points[id] = 0; met[id] = [] }
  const matches = []
  const byes = []
  const pairingNotes = []

  async function claudeVerdict(prompt, label) {
    for (let attempt = 1; attempt <= 2; attempt += 1) {
      const out = await ask(prompt, attempt === 1 ? label : `${label}:retry`, 'Tournament', JUDGE_SCHEMA)
      if (validJudgment(out)) return out
      log(`${label}: Claude judge ${out ? 'gave an invalid verdict' : 'failed'}${attempt === 1 ? '; retrying once' : '; slot left empty'}`)
    }
    return null
  }

  async function judgeSlot(m, slot, seat, first, second) {
    const prompt = judgePrompt(brief, cards[first], cards[second])
    const label = `r${m.round}m${m.index}:j${slot}:${seat}`
    const rec = { slot, seat, first, second, winner: null, note: '' }
    let verdict = null
    if (seat === 'codex') {
      const files = codexFiles(A.run, A.run_tag, m.round, m.index, slot)
      const relay = await ask(relayPrompt(prompt, files, cfg), label, 'Tournament', RELAY_SCHEMA)
      const parsed = parseRelay(relay)
      if (parsed.ok) {
        verdict = parsed.judgment
        codexAudit.push({ base: files.base, raw: String(relay.raw_output) })
      } else {
        rec.seat = 'claude-sub'
        if (relay == null) rec.relay_died = true
        rec.note = relay == null ? 'the relay agent died before running Codex, so Claude took the slot' : `Codex failed: ${parsed.reason}; Claude took the slot`
        log(`${label}: ${rec.note}`)
        verdict = await claudeVerdict(prompt, `${label}:sub`)
      }
    } else {
      verdict = await claudeVerdict(prompt, label)
    }
    if (!verdict) {
      rec.note = `${rec.note ? `${rec.note}; ` : ''}no valid verdict after a retry, so the slot is empty`
      return rec
    }
    const s = scoreJudgment(verdict, ndOf[first], ndOf[second], cfg.weights)
    return Object.assign(rec, {
      winner: s.pick === 'A' ? first : second,
      margin: Math.abs(s.margin),
      by: s.by,
      edge: s.edge,
      overall_agrees: s.overall_agrees,
      breach: verdict.hard_constraint_breach,
      reason: oneLine(verdict.reason),
    })
  }

  async function runMatch(m) {
    const pair = await parallel([
      () => judgeSlot(m, 1, m.seat, m.x, m.y),
      () => judgeSlot(m, 2, m.seat, m.y, m.x),
    ])
    const j1 = pair[0] || { slot: 1, seat: m.seat, first: m.x, second: m.y, winner: null, note: 'the judge call crashed' }
    const j2 = pair[1] || { slot: 2, seat: m.seat, first: m.y, second: m.x, winner: null, note: 'the judge call crashed' }
    const judgments = [j1, j2]
    const split = !!(j1.winner && j2.winner && j1.winner !== j2.winner)
    if (split) {
      const first = m.index % 2 === 1 ? m.x : m.y
      const second = first === m.x ? m.y : m.x
      const seat3 = m.tiebreak_seat
      let j3 = null
      try { j3 = await judgeSlot(m, 3, seat3, first, second) } catch (e) { j3 = null }
      judgments.push(j3 || { slot: 3, seat: seat3, first, second, winner: null, note: 'the judge call crashed' })
    }
    const winners = judgments.filter((j) => j.winner).map((j) => j.winner)
    const d = decideVotes(m.x, m.y, winners)
    const flags = []
    if (winners.length === 0) flags.push('no valid votes, so the match is a draw')
    else if (winners.length === 1) flags.push('decided by a single valid vote')
    else if (d.draw) flags.push('split with no valid tiebreak vote, so the match is a draw')
    return Object.assign({}, m, d, { split, judgments, flags })
  }

  let index = 0
  let seatCfg = cfg
  let codexOffRound = 0
  let stoppedRound = 0
  for (let round = 1; round <= rounds; round += 1) {
    if (seatCfg.codex) {
      const cd = codexDown(matches)
      if (cd.down) {
        seatCfg = Object.assign({}, cfg, { codex: false })
        codexOffRound = round
        const text = `${cd.why}, so Claude judged every match from round ${round} on.`
        warnings.push(text)
        log(text)
      }
    }
    const order = round === 1 ? seeds.slice() : pairingOrder(seeds, points, seedRank)
    const plan = pairRound(order, met, hadBye, round)
    if (plan.bye) { hadBye[plan.bye] = true; points[plan.bye] += cfg.bye_points; byes.push({ round, id: plan.bye }) }
    if (plan.rematches) {
      const text = `${plural(plan.rematches, 'rematch', 'rematches')}: no pairing without one existed.`
      pairingNotes.push({ round, text })
      warnings.push(`Round ${round}: ${text}`)
    }
    const planned = plan.pairs.map(([x, y]) => {
      index += 1
      const seat = judgeSeat(index, round, rounds, seatCfg)
      return { round, index, x, y, seat, tiebreak_seat: otherSeat(seat, seatCfg) }
    })
    log(`Round ${round}/${rounds}: ${plural(planned.length, 'match', 'matches')}, ${planned.filter((m) => m.seat === 'codex').length} with Codex judges${plan.bye ? `; bye ${plan.bye}` : ''}`)
    const results = await parallel(planned.map((m) => () => runMatch(m)))
    results.forEach((res, i) => {
      const m = res || Object.assign({}, planned[i], decideVotes(planned[i].x, planned[i].y, []), { split: false, judgments: [], flags: ['the match crashed, so it counts as a draw'] })
      matches.push(m)
      met[m.x].push(m.y)
      met[m.y].push(m.x)
      if (m.draw) { points[m.x] += 0.5; points[m.y] += 0.5 } else points[m.winner] += 1
    })
    const done = matches.filter((m) => m.round === round)
    log(`Round ${round} done: ${done.filter((m) => m.split).length} splits, ${done.filter((m) => m.draw).length} draws, ${done.reduce((t, m) => t + m.judgments.filter((j) => j.seat === 'claude-sub').length, 0)} Codex slots taken by Claude`)
    // Judges that stop answering (a usage or session limit) leave empty slots.
    // A crashed match counts as 2 empty slots. Half or more empty: stop here.
    let slots = 0
    let empty = 0
    for (const m of done) {
      if (!m.judgments.length) { slots += 2; empty += 2; continue }
      slots += m.judgments.length
      empty += m.judgments.filter((j) => !j.winner).length
    }
    if (slots && empty * 2 >= slots) {
      stoppedRound = round
      const text = `Judges stopped answering in round ${round}: ${empty} of ${slots} judge slots ended empty, likely a usage or session limit. The run stopped there and wrote no shortlist.`
      warnings.push(text)
      log(text)
      break
    }
  }

  const playedRounds = stoppedRound || rounds
  const table = standings(seeds, seedRank, matches, byes, cfg.bye_points)
  const allJ = matches.reduce((t, m) => t.concat(m.judgments), [])
  const counts = {
    entered: seeds.length,
    rounds: playedRounds,
    matches: matches.length,
    judgments: allJ.length,
    codex_judgments: allJ.filter((j) => j.seat === 'codex' && j.winner).length,
    codex_substitutions: allJ.filter((j) => j.seat === 'claude-sub').length,
    empty_slots: allJ.filter((j) => !j.winner).length,
    splits: matches.filter((m) => m.split).length,
    draws: matches.filter((m) => m.draw).length,
    single_vote: matches.filter((m) => m.flags.some((f) => f.startsWith('decided by a single'))).length,
    rematches: pairingNotes.length,
  }
  if (counts.codex_substitutions) warnings.push(`${plural(counts.codex_substitutions, 'Codex slot was', 'Codex slots were')} judged by Claude after Codex or its relay agent failed; see the round tables.`)
  if (counts.empty_slots) warnings.push(`${plural(counts.empty_slots, 'judge slot', 'judge slots')} ended empty after a retry.`)

  const ctx = {
    title, date: A.date, cfg, entries, citations, warnings, seeds, merges, not_entered: notEntered, excluded,
    evidence_check: A.evidence_check, table, matches, byes, rounds: playedRounds, planned_rounds: rounds,
    stopped_round: stoppedRound, codex_off_round: codexOffRound, pairing_notes: pairingNotes,
    counts, paOf, titleOf, ndOf,
  }
  const files = Object.assign({}, priorFiles, { 'tournament.md': renderTournamentMd(ctx) })
  if (!stoppedRound) files['shortlist.md'] = renderShortlistMd(ctx)
  const fileLines = {}
  for (const name of Object.keys(files)) fileLines[name] = countLines(files[name])
  log(stoppedRound
    ? `Stopped in round ${stoppedRound}: ${counts.matches} matches, ${counts.judgments} judgments; no shortlist`
    : `Done: ${counts.matches} matches, ${counts.judgments} judgments; top ${Math.min(cfg.top_k, table.length)} written to shortlist.md`)
  // Small parts first: the completion notice shows only the start of this object.
  return Object.assign({ next: NEXT_STEP },
    stoppedRound ? { ok: false, error: `judges stopped answering in round ${stoppedRound}, likely a usage or session limit` } : { ok: true },
    {
      run: A.run,
      run_tag: A.run_tag,
      warnings,
      summary: {
        counts,
        citations,
        shortlist: stoppedRound ? [] : table.slice(0, cfg.top_k).map((s) => ({
          rank: s.rank, id: s.id, title: titleOf[s.id], points: s.points,
          record: `${s.wins}-${s.losses}-${s.draws}`, novelty_distance: ndOf[s.id], key_risk: paOf[s.id].feasibility.key_risk,
        })),
        dropped_citations: droppedList,
        unchecked_citations: uncheckedList,
        not_entered: notEntered.concat(excluded),
      },
      config: cfg,
      file_lines: fileLines,
      codex_audit: codexAudit.slice().sort((p, q) => (p.base < q.base ? -1 : p.base > q.base ? 1 : 0)),
      files,
    })
}

return await main()
