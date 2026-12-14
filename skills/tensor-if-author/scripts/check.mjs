// Offline check of a Tensor I.F. story card: runs the card's Lua and display regexes against a
// small stand-in for the player, so most mistakes show up before the upload.
//
//   cd scripts && npm install        (once: installs wasmoon, the Lua 5.4 engine)
//   node scripts/check.mjs <project-dir>
//
//   1. Compiles every display regex.
//   2. Loads the Lua templates (joined by sort) with the documented card API.
//   3. Draws every opening and every samples/*.txt (a narration the model might write) through
//      Lua editDisplay + display regexes, and reports protocol text left on screen.
//   4. Runs tests/*.json: scripted turns, buttons and forms with expectations (references/lua-guide.md §7).
// Exit code 1 when anything is wrong.
//
// This is a stand-in, not the site: it follows references/lua-guide.md. It does not sanitise HTML,
// apply CSS, enforce time limits or call a model. A card that passes here still needs a test play.
import { readFileSync, readdirSync, existsSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { createHash } from 'node:crypto'

let LuaFactory
try {
  ({ LuaFactory } = await import('wasmoon'))
} catch {
  console.error('wasmoon is not installed: run `npm install` in the scripts folder first')
  process.exit(2)
}

const src = resolve(process.argv[2] || '.')
const readDir = (dir, ext) => (existsSync(dir) ? readdirSync(dir).filter((f) => f.endsWith(ext)).sort().map((f) => [f, readFileSync(join(dir, f), 'utf8')]) : [])
const doc = JSON.parse(readFileSync(join(src, 'card.json'), 'utf8'))
const card = doc.data
const px = card.extensions?.personax
if (!px) { console.error('not a platform-format card (no data.extensions.personax)'); process.exit(1) }
const samples = readDir(join(src, 'samples'), '.txt')
const tests = readDir(join(src, 'tests'), '.json').map(([f, s]) => [f, JSON.parse(s)])

const problems = []
const hints = new Set()
const bad = (m) => problems.push(m)

const templates = (px.templates || []).filter((t) => t.enabled === true).sort((a, b) => (a.sort || 0) - (b.sort || 0))
const luaSource = templates.filter((t) => t.slot === 'lua').map((t) => (t.file ? readFileSync(join(src, t.file), 'utf8') : t.html || '')).join('\n')
const regexes = []
for (const t of templates.filter((t) => t.slot === 'regex')) {
  const flags = (t.flags || 'g').replace(/<[^>]*>/g, '') || 'g'
  try {
    regexes.push({ name: t.name, re: new RegExp(t.pattern, flags), out: /<inject>/.test(t.flags || '') ? '' : (t.html || '').replace(/\$n/g, '\n') })
  } catch (e) {
    bad(`template "${t.name}": ${e.message}`)
  }
}

const assetKeys = new Set((card.assets || []).map((a) => px.assets?.[a.uri]?.key || a.name))
// getLoreBooks sees entry text only when story.entry_visibility is 1, as on the site.
const lore = (card.character_book?.entries || []).map((e) => ({ comment: e.name || e.comment || '', content: px.story?.entry_visibility === 1 ? e.content || '' : '', key: (e.keys || []).join(',') }))
const profile = { user: 'Tester', userDescription: '', char: card.name }
const greetings = [card.first_mes, ...(card.alternate_greetings || [])]

// ---- display macros ---------------------------------------------------------------------------
// ponytail: only the macros a panel usually needs. Anything else is left as written and listed once
// as "not evaluated offline"; add cases here when a card needs more.
const truthy = (v) => v === '1' || v === 'true'
const num = (v) => Number(v)
const macro = (body, c) => {
  const [name, ...a] = body.split('::')
  const k = name.trim().toLowerCase().replace(/_/g, '')
  const bool = (x) => (x ? '1' : '0')
  switch (k) {
    case 'user': case 'persona': return c.user
    case 'char': case 'bot': return c.char
    case 'getvar': case 'getglobalvar': return Object.hasOwn(c.vars, a[0]) ? c.vars[a[0]] : 'null'
    case 'setvar': case 'addvar': case 'setdefaultvar': case 'none': case 'blank': return ''
    case 'chatindex': return String(c.index)
    case 'lastmessageid': return String(c.last)
    case 'isfirstmsg': return bool(c.index === -1)
    case 'equal': return bool(a[0] === a[1])
    case 'notequal': return bool(a[0] !== a[1])
    case 'greater': return bool(num(a[0]) > num(a[1]))
    case 'greaterequal': return bool(num(a[0]) >= num(a[1]))
    case 'less': return bool(num(a[0]) < num(a[1]))
    case 'lessequal': return bool(num(a[0]) <= num(a[1]))
    case 'not': return bool(!truthy(a[0]))
    case 'and': case 'all': return bool(a.every(truthy))
    case 'or': case 'any': return bool(a.some(truthy))
    case 'br': case 'newline': return '\n'
    case 'raw': case 'path': case 'asset': case 'img': case 'image': case 'emotion': case 'audio':
      if (!assetKeys.has(a[0])) bad(`macro {{${body}}}: "${a[0]}" is not an asset key of this card`)
      return k === 'raw' || k === 'path' ? `asset://${a[0]}` : `<img src="asset://${a[0]}">`
  }
  hints.add(name.trim())
  return undefined
}
const cbs = (text, c) => {
  let prev
  do {
    prev = text
    text = text.replace(/\{\{(?![#/:])([^{}]*)\}\}/g, (m, body) => macro(body, c) ?? `\u0001${body}\u0002`)
    text = text.replace(/\{\{#(?:if|if_pure|when)[ :]+([^{}]*)\}\}((?:(?!\{\{#)[\s\S])*?)\{\{\/(?:if|if_pure|when)?\}\}/g, (m, cond, body) => {
      const [yes, no = ''] = body.split('{{:else}}')
      const p = cond.split('::')
      const ok = p[1] === 'is' ? p[0] === p[2] : p[1] === 'isnot' ? p[0] !== p[2] : truthy(cond.trim())
      return ok ? yes : no
    })
  } while (text !== prev)
  return text.replace(/\u0001/g, '{{').replace(/\u0002/g, '}}')
}

// A JSON value as a Lua table constructor: values handed to Lua as JS objects would arrive as userdata, not tables.
const toLua = (v) => {
  if (v === null || v === undefined) return 'nil'
  if (Array.isArray(v)) return `{${v.map(toLua).join(',')}}`
  if (typeof v === 'object') return `{${Object.entries(v).map(([k, x]) => `[${toLua(k)}]=${toLua(x)}`).join(',')}}`
  return typeof v === 'string' ? JSON.stringify(v).replace(/\\u([0-9a-f]{4})/g, '\\u{$1}') : String(v)
}

// ---- Lua host ---------------------------------------------------------------------------------
// The run the script currently sees. messages[0] is the opening, which the script does not count.
let run = null
let notes = []
let llmReply = ''
const PLACEHOLDER_REPLY = '(offline check: placeholder model reply)'
let answer = '0'
const ID = 'check'
const UNSUPPORTED = ['request', 'generateImage', 'loadLoreBooks', 'upsertLocalLoreBook', 'insertChat', 'cutChat', 'stopChat', 'similarity', 'setName',
  'getDescription', 'setDescription', 'getAuthorsNote', 'setCharacterFirstMessage', 'getBackgroundEmbedding', 'setBackgroundEmbedding', 'getGlobalVar',
  'getCharacterImage', 'getPersonaImage']
const chat = () => run.messages.slice(1)
const at = (i) => { const c = chat(); return c[i < 0 ? c.length + i : i] }
const host = {
  getVar: (k) => (Object.hasOwn(run.vars, k) ? run.vars[k] : undefined),
  setVar: (k, v) => { run.vars[k] = v },
  chat: () => JSON.stringify(chat().map((m) => ({ role: m.role, data: m.data, time: 0 }))),
  opening: () => run.messages[0].data,
  setChat: (i, text) => { const m = at(i); if (m) m.data = text },
  fill: (text) => { run.fill = text },
  addOpening: (text) => {
    if (chat().length) throw new Error('addChat(id, "char", …) only works before the first turn')
    run.messages[0].data += `\n\n${text}`
  },
  lore: (title) => JSON.stringify(lore.filter((e) => e.comment === title)),
  profile: (k) => profile[k],
  notify: (kind, text) => { notes.push(`${kind}: ${text}`) },
  answer: () => answer,
  llm: () => (llmReply === false ? undefined : llmReply),
  cbs: (text) => cbs(text, { vars: run.vars, user: profile.user, char: profile.char, index: chat().length - 1, last: chat().length - 1 }),
  hash: (text) => createHash('sha256').update(text).digest('hex'),
  encode: (v) => JSON.stringify(v ?? {}),
  decode: (s) => toLua(JSON.parse(s)),
  log: (v) => console.log('  lua log:', v),
}

const PRELUDE = String.raw`
local H, ID = __host, '${ID}'
__host = nil
local listeners, in_async, mode, llm_calls = {}, false, '', 0
local function chk(id) if id ~= ID then error('invalid access id', 3) end end
local function waits(what) if not in_async then error('attempt to yield across a C-call boundary (' .. what .. ' needs async(function(id, …) … end))', 3) end end
local function no_display(what) if mode == 'display' then error(what .. ' cannot be used in editDisplay', 3) end end

local function decode(s) return load('return ' .. H.decode(s))() end
json = { encode = function(v) return H.encode(v) end, decode = decode }
function log(v) H.log(type(v) == 'table' and H.encode(v) or tostring(v)) end
local wrapped = setmetatable({}, { __mode = 'k' })
function listenEdit(kind, fn)
  if wrapped[fn] then error('listenEdit("' .. kind .. '", …): do not wrap the callback in async(); it can call :await() and the model directly', 2) end
  listeners[kind] = listeners[kind] or {}
  table.insert(listeners[kind], fn)
end
function async(fn)
  local w
  w = function(...)
    local was = in_async
    in_async = true
    local r = table.pack(pcall(fn, ...))
    in_async = was
    if not r[1] then error(r[2], 0) end
    return table.unpack(r, 2, r.n)
  end
  wrapped[w] = true
  return w
end
local function waiting(what, value) return { await = function() waits(what) return value end } end

function getChatVar(id, k) chk(id) local v = H.getVar(tostring(k)) if v == nil then return 'null' end return v end
function setChatVar(id, k, v) chk(id) H.setVar(tostring(k), tostring(v)) end
function setChatVarChanged(id, k, v) chk(id) if H.getVar(tostring(k)) == tostring(v) then return nil end H.setVar(tostring(k), tostring(v)) return true end
function getState(id, k) chk(id) local v = H.getVar('__' .. k) if v == nil then return nil end return decode(v) end
function setState(id, k, v) chk(id) H.setVar('__' .. k, H.encode(v)) end
function setStateChanged(id, k, v) chk(id) local s = H.encode(v) if H.getVar('__' .. k) == s then return nil end H.setVar('__' .. k, s) return true end

local function chat() return decode(H.chat()) end
local function pick(list, i) if i < 0 then i = #list + i end return list[i + 1] end
function getChatLength(id) chk(id) return #chat() end
function getFullChat(id) chk(id) return chat() end
function getChat(id, i) chk(id) return pick(chat(), i) end
function getRecentChats(id, n) chk(id) local c, out = chat(), {} for i = math.max(1, #c - n + 1), #c do out[#out + 1] = c[i] end return out end
function getChatData(id, i) chk(id) local m = pick(chat(), i) return m and m.data or '' end
function getChatRole(id, i) chk(id) local m = pick(chat(), i) return m and m.role or '' end
function getCharacterFirstMessage(id) chk(id) return H.opening() end
local function last(role) local c = chat() for i = #c, 1, -1 do if c[i].role == role then return c[i].data end end return '' end
function getCharacterLastMessage(id) chk(id) local c = chat() if #c == 0 then return H.opening() end return last('char') end
function getUserLastMessage(id) chk(id) return last('user') end

function setChat(id, i, text) chk(id) no_display('setChat') H.setChat(i, tostring(text)) end
function setFullChat(id, list) chk(id) no_display('setFullChat') for i, m in ipairs(list) do H.setChat(i - 1, tostring(m.data)) end end
function addChat(id, role, text) chk(id) no_display('addChat') if role == 'user' then H.fill(tostring(text)) else H.addOpening(tostring(text)) end end
function removeChat(id, i) chk(id) if #chat() > 0 then error('removeChat only works before the first turn', 2) end end

function getPersonaName(id) chk(id) return H.profile('user') end
function getPersonaDescription(id) chk(id) return H.profile('userDescription') end
function getName(id) chk(id) return H.profile('char') end
function getLoreBooks(id, title) chk(id) return decode(H.lore(tostring(title))) end

function alertNormal(id, text) chk(id) no_display('alertNormal') H.notify('normal', tostring(text)) end
function alertError(id, text) chk(id) no_display('alertError') H.notify('error', tostring(text)) end
function alertInput(id, text) chk(id) no_display('alertInput') return waiting('alertInput', H.answer()) end
function alertSelect(id, items) chk(id) no_display('alertSelect') return waiting('alertSelect', H.answer()) end
function alertConfirm(id, text) chk(id) no_display('alertConfirm') return waiting('alertConfirm', H.answer() ~= 'false') end
function reloadDisplay(id) chk(id) end

local function model(id)
  chk(id) waits('a model call')
  llm_calls = llm_calls + 1
  local reply = H.llm()
  if mode == 'display' or llm_calls > 8 or reply == nil then return { success = false, result = '' } end
  return { success = true, result = reply }
end
LLM, axLLM, simpleLLM = model, model, model

function cbs(text) return H.cbs(tostring(text)) end
function sleep(id, ms) chk(id) return waiting('sleep') end
function getTokens(id, text) chk(id) local n = 0 for _, c in utf8.codes(text) do n = n + (c < 128 and 0.25 or 1) end return waiting('getTokens', math.ceil(n)) end
function hash(id, text) chk(id) return waiting('hash', H.hash(tostring(text))) end

for name in ('${UNSUPPORTED.join(' ')}'):gmatch('%S+') do
  _G[name] = function() error(name .. ' is not available on this platform', 2) end
end
io, package, require, debug, dofile, loadfile = nil, nil, nil, nil, nil, nil
string.dump = nil
os = { time = os.time, date = os.date, clock = os.clock, difftime = os.difftime }

local function edit(kind, value, ...)
  in_async = true -- listenEdit callbacks can wait without async()
  for _, fn in ipairs(listeners[kind] or {}) do
    local ok, r = pcall(fn, ID, value, ...)
    if not ok then in_async = false error(r, 0) end
    if r ~= nil then value = r end
  end
  in_async = false
  return value
end
function __listens(kind) return listeners[kind] ~= nil end
-- One entry call from the player. Returns the entry's result (text, JSON or false).
function __run(kind, a, b)
  mode, llm_calls = kind, 0
  if kind == 'display' then return edit('editDisplay', a, { index = b }) end
  if kind == 'editInput' then return edit('editInput', a, {}) end
  if kind == 'editOutput' then return edit('editOutput', a, {}) end
  if kind == 'request' then return H.encode(edit('editRequest', decode(a), {})) end
  if kind == 'button' then if onButtonClick then onButtonClick(ID, a) end return end
  if kind == 'form' then if onFormSubmit then onFormSubmit(ID, a, b) end return end
  if kind == 'drop' then if onDrop then onDrop(ID, a, b) end return end
  if kind == 'trigger' then
    if type(_G[a]) ~= 'function' then error('risu-trigger="' .. a .. '": no such global function', 0) end
    return _G[a](ID)
  end
  local fn = _G[kind] -- onInput, onStart, onOutput
  if fn then return fn(ID) end
end
`

let lua = null
if (luaSource.trim()) {
  try {
    const engine = await new LuaFactory().createEngine()
    engine.global.set('__host', host)
    run = { vars: {}, messages: [{ role: 'char', data: '' }], fill: '' }
    await engine.doString(PRELUDE)
    engine.global.set('__src', luaSource)
    await engine.doString("local f, e = load(__src, '=card.lua') __src = nil if not f then error(e, 0) end f()")
    lua = { call: engine.global.get('__run'), listens: engine.global.get('__listens') }
  } catch (e) {
    bad(`lua failed to load: ${e.message}`)
  }
}
const call = (label, kind, a, b) => {
  if (!lua) return undefined
  try {
    return lua.call(kind, a, b)
  } catch (e) {
    bad(`${label}: lua ${kind}: ${e.message}`)
    return undefined
  }
}

// ---- drawing a page and playing a turn --------------------------------------------------------
const newRun = (opening = 0) => ({ vars: { ...(px.story?.default_vars || {}) }, messages: [{ role: 'char', data: greetings[opening] ?? '' }], fill: '', request: '', page: '' })
// Draws the newest page: Lua editDisplay, then macros and display regexes, in the player's order.
const render = (label) => {
  const index = run.messages.length - 2 // the opening is -1
  const ctx = { vars: run.vars, user: profile.user, char: profile.char, index, last: index }
  let text = run.messages.at(-1).data
  if (lua?.listens('editDisplay')) text = call(label, 'display', text, index) ?? text
  text = cbs(text, ctx)
  for (const r of regexes) text = cbs(text.replace(r.re, r.out), ctx)
  for (const tag of new Set(text.match(/\[[A-Z][A-Z0-9_]+\|[^\n]{0,60}/g) || [])) bad(`${label}: protocol text left on screen: ${tag}`)
  for (const tag of new Set(text.match(/(?:[［【][A-Z][A-Z0-9_]+[｜|]|\[[A-Z][A-Z0-9_]+｜)[^\n]{0,60}/g) || [])) bad(`${label}: full-width marker (the regex will not match it): ${tag}`)
  run.page = text
  return (text.match(/<(?:div|section|figure|form|table|details|aside|article)\b/g) || []).length
}
// A player turn: editInput → onInput → onStart → editRequest → (narration) → editOutput → onOutput → page.
const turn = (label, input, narration) => {
  run.messages.push({ role: 'user', data: input })
  const edited = call(label, 'editInput', input)
  if (typeof edited === 'string') run.messages.at(-1).data = edited
  if (call(label, 'onInput') === false || call(label, 'onStart') === false) { run.messages.pop(); return false }
  const sent = [{ role: 'user', content: run.messages.at(-1).data }]
  let added = []
  try { added = Object.values(JSON.parse(call(label, 'request', JSON.stringify(sent)) || '[]')).slice(1) } catch { bad(`${label}: editRequest must return the messages table`) }
  added = added.filter((m) => m && (m.role === 'system' || m.role === 'user'))
  if (added.length > 6) bad(`${label}: editRequest added ${added.length} messages, only 6 are sent`)
  for (const m of added) if (`${m.content}`.length > 8000) bad(`${label}: an editRequest message over 8,000 characters is cut`)
  run.request = added.map((m) => `[${m.role}] ${m.content}`).join('\n')
  run.messages.push({ role: 'char', data: narration })
  const shown = call(label, 'editOutput', narration)
  call(label, 'onOutput')
  call(label, 'onOutput') // the site reruns onOutput on a page refresh: it must give the same result twice
  if (typeof shown === 'string') run.messages.at(-1).data = shown
  render(label)
  return true
}

const hooks = lua ? ['editInput', 'editRequest', 'editOutput', 'editDisplay'].filter((k) => lua.listens(k)).join(' ') : ''
console.log(`${card.name}: ${templates.length} enabled templates, ${regexes.length} display regex(es), lua ${luaSource.trim() ? `${luaSource.length} chars${hooks ? `, listens ${hooks}` : ''}` : 'none'}`)
for (const [i] of greetings.entries()) {
  run = newRun(i)
  console.log(`  opening ${i}: ${render(`opening ${i} "${px.openings?.[i]?.title || ''}"`)} component(s)`)
}
for (const [name, text] of samples) {
  run = newRun()
  turn(`sample ${name}`, 'I look around.', text)
  console.log(`  sample ${name}: ${(run.page.match(/<[a-z]/g) || []).length ? 'drawn' : 'plain text'}`)
}

const sorted = (x) => (Array.isArray(x) ? x.map(sorted) : x && typeof x === 'object' ? Object.fromEntries(Object.keys(x).sort().map((k) => [k, sorted(x[k])])) : x)
// Lua cannot tell an empty array from an empty table: both are written {}.
const norm = (x) => JSON.stringify(sorted(x)).replace(/^\{\}$/, '[]')
const STEP_KEYS = ['send', 'narration', 'stopped', 'button', 'form', 'data', 'trigger', 'drop', 'llm', 'answer', 'expect']
const EXPECT_KEYS = ['vars', 'state', 'page', 'notPage', 'request', 'notRequest', 'fill', 'suggestions', 'notices']
const unknown = (label, o, keys) => { for (const k of Object.keys(o)) if (!keys.includes(k)) bad(`${label}: unknown key "${k}" (known: ${keys.join(' ')})`) }
const expect = (label, e) => {
  unknown(`${label} expect`, e, EXPECT_KEYS)
  for (const [k, v] of Object.entries(e.vars || {})) {
    const got = Object.hasOwn(run.vars, k) ? run.vars[k] : 'null'
    if (got !== `${v}`) bad(`${label}: var ${k} = ${JSON.stringify(got)}, expected ${JSON.stringify(`${v}`)}`)
  }
  for (const [k, v] of Object.entries(e.state || {})) {
    const got = run.vars[`__${k}`] === undefined ? null : JSON.parse(run.vars[`__${k}`])
    if (norm(got) !== norm(v)) bad(`${label}: state ${k} = ${JSON.stringify(got)}, expected ${JSON.stringify(v)}`)
  }
  const match = (what, text, re, want) => { if (re && new RegExp(re).test(text) !== want) bad(`${label}: ${what} ${want ? 'lacks' : 'has'} /${re}/`) }
  match('page', run.page, e.page, true)
  match('page', run.page, e.notPage, false)
  match('request', run.request, e.request, true)
  match('request', run.request, e.notRequest, false)
  match('fill', run.fill, e.fill, true)
  if (e.suggestions !== undefined) {
    const got = Object.values(JSON.parse(run.vars.__px_suggestions || '[]')).slice(0, 3).length
    if (got !== e.suggestions) bad(`${label}: ${got} suggestion(s), expected ${e.suggestions}`)
  }
  if (e.notices && !new RegExp(e.notices).test(notes.join('\n'))) bad(`${label}: notices lack /${e.notices}/ (got: ${notes.join(' | ').slice(0, 120)})`)
}
for (const [name, t] of tests) {
  run = newRun(t.opening || 0)
  llmReply = PLACEHOLDER_REPLY
  answer = '0'
  render(`${name} opening`)
  for (const [i, s] of (t.steps || []).entries()) {
    const label = `${name} step ${i + 1}`
    unknown(label, s, STEP_KEYS)
    notes = [] // notices raised by this step only
    if (s.llm !== undefined) llmReply = s.llm
    if (s.answer !== undefined) answer = `${s.answer}`
    if (s.button) call(label, 'button', s.button)
    if (s.form) call(label, 'form', s.form, JSON.stringify({ data: s.data || {} }))
    if (s.trigger) call(label, 'trigger', s.trigger)
    if (s.drop) call(label, 'drop', s.drop[0], s.drop[1])
    if (s.button || s.form || s.trigger || s.drop) render(label)
    if (s.send !== undefined) {
      const input = s.send === '@fill' ? run.fill : s.send
      run.fill = ''
      const sent = turn(label, input, s.narration ?? 'Narration.')
      if (sent === !!s.stopped) bad(`${label}: the turn was ${sent ? 'not ' : ''}cancelled`)
    }
    if (s.expect) expect(label, s.expect)
  }
  const bytes = Buffer.byteLength(JSON.stringify(run.vars))
  console.log(`  test ${name}: ${(t.steps || []).length} steps, card variables ${bytes} bytes`)
  if (bytes > 512 * 1024) bad(`${name}: card variables over 512 KB (the cap is 1 MB per run)`)
}
if (hints.size) console.log(`note: macros not evaluated offline (check them in a test play): ${[...hints].join(', ')}`)
for (const p of problems) console.log('problem:', p)
console.log(problems.length ? `${problems.length} problem(s)` : 'ok')
process.exit(problems.length ? 1 : 0)
