#!/usr/bin/env python3
"""Validate a Tensor I.F. story card project and pack it into a .charx.

    python3 pack.py <project-dir> [-o out.charx]   validate, then write the charx
    python3 pack.py <project-dir> --check          validate only

Project layout (zip paths = asset uri without "embeded://"):
    card.json                     chara_card_v3, platform data in data.extensions.personax (format 1)
    *.lua                         a lua template may say "file": "main.lua" instead of carrying "html"
    assets/icon/image/cover.png   every embeded:// uri in data.assets must exist here

The checks cover mistakes the import does not report: one wrong type anywhere in
extensions.personax makes the whole block be ignored and the card imports as a plain card.
Errors stop the build; warnings are printed and the card is still written.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, zipfile

SLOTS = {'hud', 'panel', 'regex', 'regex_prompt', 'style', 'lua'}
ASSET_KINDS = {'cover', 'opening', 'icon', 'portrait', 'background', 'item', 'cg', 'other', 'bgm'}
ASSET_KEY = re.compile(r'^[a-z0-9_]+$')
NESTED_QUANT = re.compile(r'[+*}]\??\)(?:[+*]|\{\d+,\d*\})')

LANGUAGES = {'en', 'zh-CN', 'zh-TW', 'ja', 'ko'}
STYLE = {'difficulty': ['easy', 'normal', 'hard', 'extreme'], 'pace': ['slow', 'natural', 'fast'], 'pov': ['second', 'first', 'third'],
         'length': ['short', 'medium', 'long'], 'dialogue': ['less', 'balanced', 'more']}

errors, warnings = [], []
err, warn = errors.append, warnings.append


def tokens(text):
    """The budget estimate: 1 per non-ASCII character, 1 per 4 ASCII characters."""
    ascii_chars = sum(1 for c in text if ord(c) < 128)
    return len(text) - ascii_chars + ascii_chars // 4


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check_type(path, v, kind):
    ok = {'int': is_int(v), 'str': isinstance(v, str), 'bool': isinstance(v, bool),
          'list': isinstance(v, list), 'dict': isinstance(v, dict)}[kind]
    if not ok:
        err(f'{path} must be {kind}, got {type(v).__name__} ({json.dumps(v, ensure_ascii=False)[:60]})')
    return ok


def literal_prefix(pattern):
    """Length of the fixed literal the player needs to hide a half-streamed block."""
    n, i = 0, 0
    while i < len(pattern):
        c = pattern[i]
        if c == '\\' and i + 1 < len(pattern) and not pattern[i + 1].isalnum():
            step = 2
        elif c in '.^$*+?()[]{}|\\':
            break
        else:
            step = 1
        if i + step < len(pattern) and pattern[i + step] in '?*{':
            break  # optional char cuts the literal
        n, i = n + 1, i + step
    return n


RULE_KEY = re.compile(r'^[a-z][a-z0-9_]{0,39}$')
RESERVED = {'turn', 'arg', 'args', 'true', 'false', 'nil', 'in', 'not', 'and', 'or', 'matches', 'contains', 'let', 'if', 'else'}
EXPR_NAMES = RESERVED | {'clamp', 'rand', 'date_add', 'weekday',  # platform functions, then common built-ins
                         'len', 'abs', 'min', 'max', 'int', 'float', 'string', 'upper', 'lower', 'trim', 'split', 'join',
                         'filter', 'map', 'any', 'all', 'none', 'one', 'count', 'sum', 'mean', 'first', 'last', 'keys',
                         'values', 'round', 'floor', 'ceil', 'indexOf', 'hasPrefix', 'hasSuffix', 'startsWith', 'endsWith',
                         'repeat', 'replace', 'sort', 'reverse', 'uniq', 'concat', 'toJSON', 'fromJSON', 'type', 'now', 'date'}
DICE = re.compile(r'^(\d{1,3})d(\d{1,4})([+-]\d{1,4})?$')
RULE_TYPES = {'int', 'enum', 'string', 'bool', 'list', 'computed'}


def expr_names(src):
    """Identifiers an expression reads, outside string literals and member access (a.b)."""
    s = re.sub(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`[^`]*`", "''", src)
    return {m.group(1) for m in re.finditer(r'(?<![\w.])([A-Za-z_]\w*)', s)}


def check_rules(r):
    """Structural checks of the rules layer. Expressions are only scanned for unknown names:
    the platform compiles them on import, and any error there fails the whole import."""
    if not isinstance(r, dict):
        return
    vars_ = {}
    for i, v in enumerate(r.get('vars') or []):
        where = f'rules.vars[{i}]'
        if not isinstance(v, dict):
            err(f'{where} must be an object')
            continue
        bad = set(v) - {'key', 'type', 'label', 'desc', 'min', 'max', 'default', 'values', 'show', 'bar', 'from', 'expr'}
        if bad:
            err(f'{where}: unknown keys {sorted(bad)}')
        k, t = v.get('key', ''), v.get('type')
        if not isinstance(k, str) or not RULE_KEY.match(k) or k in RESERVED:
            err(f'{where}: key {k!r} must match {RULE_KEY.pattern} and not be a reserved word')
        if k in vars_:
            err(f'{where}: duplicate key {k}')
        if t not in RULE_TYPES:
            err(f'{where} ({k}): type must be one of {sorted(RULE_TYPES)}')
        if any(s not in ('ui', 'prompt') for s in v.get('show') or []):
            err(f'{where} ({k}): show only takes "ui" / "prompt"')
        if t == 'int':
            for b in ('min', 'max'):
                if b in v and (not is_int(v[b]) or abs(v[b]) > 1_000_000_000):
                    err(f'{where} ({k}): {b} must be an integer within ±1e9')
            if is_int(v.get('min')) and is_int(v.get('max')) and v['min'] > v['max']:
                err(f'{where} ({k}): min > max')
        if v.get('bar') and (t != 'int' or 'min' not in v or 'max' not in v):
            err(f'{where} ({k}): bar needs an int with min and max')
        if t == 'enum' and not v.get('values'):
            err(f'{where} ({k}): enum needs values')
        if t == 'enum' and 'default' in v and v['default'] not in (v.get('values') or []):
            err(f'{where} ({k}): default {v["default"]!r} is not one of values')
        if t == 'computed':
            if 'from' in v or 'default' in v:
                err(f'{where} ({k}): computed takes neither from nor default')
            if not v.get('expr'):
                err(f'{where} ({k}): computed needs expr')
        elif 'expr' in v:
            err(f'{where} ({k}): expr only for computed')
        if v.get('from') not in (None, '', 'state_model'):
            err(f'{where} ({k}): from must be empty or "state_model"')
        if v.get('from') == 'state_model':
            if t not in ('int', 'enum'):
                err(f'{where} ({k}): from state_model only for int or enum')
            if t == 'int' and not (is_int(v.get('min')) and is_int(v.get('max')) and v['max'] - v['min'] <= 20):
                err(f'{where} ({k}): state_model int needs min and max at most 20 apart')
            if 'default' not in v or not str(v.get('desc', '')).strip():
                err(f'{where} ({k}): state_model needs default (= no change) and desc')
        vars_[k] = t
    known = set(vars_) | EXPR_NAMES

    def expr(where, src):
        if not isinstance(src, str) or not src.strip():
            err(f'{where}: empty expression')
            return
        unknown = expr_names(src) - known
        if unknown:
            err(f'{where}: unknown name(s) {sorted(unknown)} in {src!r} — string values need quotes: "\'search\'"')

    def text(where, s):
        for m in re.finditer(r'\{\{\s*(.+?)\s*\}\}', s or ''):
            e = m.group(1)
            if '::' in e or e[:1] in '#/' or (re.fullmatch(r'[A-Za-z_]\w*', e) and e not in vars_ and e not in RESERVED):
                continue  # a platform macro like {{user}}
            expr(where, e)

    def writable(where, k, types=None):
        if k not in vars_:
            err(f'{where}: no var {k!r}')
        elif vars_[k] == 'computed':
            err(f'{where}: var {k!r} is computed (read-only)')
        elif types and vars_[k] not in types:
            err(f'{where}: var {k!r} is {vars_[k]}, needs {"/".join(types)}')

    for k, v in (r.get('vars') and [(v.get('key'), v) for v in r['vars'] if isinstance(v, dict) and v.get('type') == 'computed'] or []):
        expr(f'rules.vars {k}.expr', v.get('expr', ''))
    tables = r.get('tables') or {}
    for name, t in tables.items():
        if not RULE_KEY.match(name) or not t:
            err(f'rules.tables {name!r}: name must match {RULE_KEY.pattern} and the table must not be empty')
    actions = {}
    for i, a in enumerate(r.get('actions') or []):
        where = f'rules.actions[{i}]'
        n = a.get('name', '')
        if not RULE_KEY.match(n) or n in actions:
            err(f'{where}: name {n!r} must match {RULE_KEY.pattern} and be unique')
        if a.get('mode') == 'turn':
            if not str(a.get('text', '')).strip():
                err(f'{where} ({n}): mode turn needs text')
            text(where, a.get('text'))
        elif a.get('mode') != 'state':
            err(f'{where} ({n}): mode must be "state" or "turn"')
        actions[n] = a
    for i, ru in enumerate(r.get('rules') or []):
        where = f'rules.rules[{i}]'
        on = ru.get('on', '')
        if on.startswith('action:'):
            if on[7:] not in actions:
                err(f'{where}: no action {on[7:]!r}')
        elif on not in ('start', 'before_turn', 'after_turn'):
            err(f'{where}: on must be start, before_turn, after_turn or action:<name>')
        if ru.get('if'):
            expr(f'{where}.if', ru['if'])
        if not ru.get('do'):
            err(f'{where}: do is empty')
        for j, op in enumerate(ru.get('do') or []):
            w = f'{where}.do[{j}]'
            kinds = [x for x in ('set', 'add', 'push', 'remove', 'roll', 'pick') if op.get(x)]
            if len(kinds) != 1:
                err(f'{w}: exactly one of set / add / push / remove / roll / pick')
                continue
            kd = kinds[0]
            if kd == 'set':
                writable(w, op['set']); expr(f'{w}.to', op.get('to'))
            elif kd == 'add':
                writable(w, op['add'], ('int',)); expr(f'{w}.by', op.get('by'))
            elif kd in ('push', 'remove'):
                writable(w, op[kd], ('list',)); expr(f'{w}.value', op.get('value'))
            elif kd == 'roll':
                m = DICE.match(op['roll'])
                if not m or not 1 <= int(m.group(1)) <= 100 or not 2 <= int(m.group(2)) <= 1000:
                    err(f'{w}: roll must look like 3d6 or 1d20+2 (1..100 dice, 2..1000 sides)')
                writable(w, op.get('into', ''), ('int', 'list'))
            elif kd == 'pick':
                if op['pick'] not in tables:
                    err(f'{w}: no table {op["pick"]!r}')
                writable(w, op.get('into', ''))
                if not 0 <= op.get('exclude_recent', 0) <= 50:
                    err(f'{w}: exclude_recent 0..50')
    for i, x in enumerate(r.get('extract') or []):
        where = f'rules.extract[{i}]'
        if not x.get('pattern'):
            err(f'{where}: pattern is empty')
        elif re.search(r'\(\?[=!<]|\\[1-9]', x['pattern']):
            err(f'{where}: RE2 has no lookaround / backreferences')
        if not x.get('set') and not x.get('strip'):
            err(f'{where}: set is empty')
        for k in x.get('set') or {}:
            writable(where, k)
    for i, p in enumerate(r.get('prompts') or []):
        where = f'rules.prompts[{i}]'
        if p.get('at') not in ('system_end', 'before_user'):
            err(f'{where}: at must be "system_end" or "before_user"')
        if p.get('if'):
            expr(f'{where}.if', p['if'])
        elif p.get('once'):
            err(f'{where}: once needs if')
        text(where, p.get('text'))


def check_ext(px, card):
    if px.get('format') != 1 or not is_int(px.get('format')):
        err('extensions.personax.format must be the number 1')
    st = px.get('story', {})
    if not check_type('story', st, 'dict'):
        return
    if 'kind' in st and check_type('story.kind', st['kind'], 'int') and st['kind'] not in (0, 1, 3):
        warn('story.kind: only 3 (visual novel) is honoured; anything else imports as a plain story')
    langs = st.get('languages')
    if not langs:
        err('story.languages is required in platform format (e.g. ["zh-CN"]); it is not auto-detected')
    elif check_type('story.languages', langs, 'list'):
        for l in langs:
            check_type('story.languages[]', l, 'str')
    if isinstance(langs, list) and any(l not in LANGUAGES for l in langs):
        warn(f'story.languages {langs}: the site serves {sorted(LANGUAGES)}')
    for k in ('entry_visibility',):
        if k in st and check_type(f'story.{k}', st[k], 'int') and st[k] not in (0, 1):
            err(f'story.{k} must be 0 or 1')
    if (card.get('mes_example') or '').strip() and not (st.get('lore_settings') or {}).get('examples'):
        warn('data.mes_example is ignored in platform format: move it to story.lore_settings.examples')
    if 'is_nsfw' in st:
        check_type('story.is_nsfw', st['is_nsfw'], 'bool')
    ls = st.get('lore_settings', {})
    if check_type('story.lore_settings', ls, 'dict'):
        for k, t in (('scan_depth', 'int'), ('token_budget', 'int'), ('recursive', 'bool'), ('full_word_match', 'bool')):
            if k in ls:
                check_type(f'story.lore_settings.{k}', ls[k], t)
        style = ls.get('style')
        if style is not None and check_type('story.lore_settings.style', style, 'dict'):
            for k, v in style.items():
                check_type(f'story.lore_settings.style.{k}', v, 'list' if k == 'infobox' else 'str')
                if k in STYLE and v not in STYLE[k]:
                    err(f'story.lore_settings.style.{k} {v!r} is not one of {STYLE[k]}')
            if isinstance(style.get('tone'), str) and len(style['tone']) > 40:
                warn('story.lore_settings.style.tone is longer than 40 characters')
        budget = ls.get('token_budget') if is_int(ls.get('token_budget')) and ls.get('token_budget') > 0 else 6000
        always = sum(tokens(e.get('content') or '') for e in (card.get('character_book') or {}).get('entries') or []
                     if e.get('constant') and e.get('enabled', True))
        if always > budget:
            warn(f'always-on entries come to about {always} tokens, over the lorebook budget of {budget}: the last ones are dropped')
    for k in ('state_schema', 'rules'):
        if k in st:
            check_type(f'story.{k}', st[k], 'dict')
    dv = st.get('default_vars', {})
    if check_type('story.default_vars', dv, 'dict'):
        for k, v in dv.items():
            if not isinstance(v, str):
                err(f'story.default_vars.{k} must be a string (write "{v}" with quotes)')
    rules = st.get('rules') or {}
    if isinstance(rules, dict):
        raw = json.dumps(rules, ensure_ascii=False)
        if len(raw.encode()) > 256 * 1024:
            err('story.rules over 256 KB')
        if len(rules.get('vars', [])) > 200:
            err('story.rules.vars: at most 200')
        bad = set(rules) - {'vars', 'rules', 'tables', 'actions', 'prompts', 'extract'}
        if bad:
            err(f'story.rules: unknown keys {sorted(bad)} (import fails)')
        check_rules(rules)

    texts = [card.get(k) or '' for k in ('description', 'scenario', 'personality', 'system_prompt', 'post_history_instructions')]
    texts += [e.get('content') or '' for e in (card.get('character_book') or {}).get('entries') or []]
    for name in sorted(set(re.findall(r'\{\{\s*getvar::([^{}:]+)\}\}', '\n'.join(texts), re.I))):
        if isinstance(dv, dict) and name.strip() not in dv:
            warn(f'{{{{getvar::{name}}}}} has no default in story.default_vars: an {{{{#if}}}} on it keeps its text every turn until a script sets it')

    greetings = 1 + len(card.get('alternate_greetings') or [])
    ops = px.get('openings', [])
    if check_type('openings', ops, 'list'):
        if len(ops) != greetings:
            warn(f'openings has {len(ops)} items but first_mes + alternate_greetings = {greetings}; they pair by index')
        if greetings > 24:
            err('at most 24 openings')
        for i, o in enumerate(ops):
            if check_type(f'openings[{i}]', o, 'dict'):
                for k in ('title', 'image_asset_key'):
                    if k in o:
                        check_type(f'openings[{i}].{k}', o[k], 'str')
                if 'initial_state' in o:
                    check_type(f'openings[{i}].initial_state', o['initial_state'], 'dict')

    uris = {a.get('uri') for a in card.get('assets') or []}
    keys = set()
    assets = px.get('assets', {})
    if check_type('assets', assets, 'dict'):
        for uri, a in assets.items():
            if uri not in uris:
                err(f'assets["{uri}"] is not in data.assets')
            if not check_type(f'assets["{uri}"]', a, 'dict'):
                continue
            if not a.get('key'):
                err(f'assets["{uri}"].key is required')
            keys.add(a.get('key'))
            if a.get('kind') not in ASSET_KINDS:
                warn(f'assets["{uri}"].kind {a.get("kind")!r} is unknown and becomes "other"')
            if not ASSET_KEY.match(str(a.get('key', ''))):
                warn(f'assets["{uri}"].key {a.get("key")!r}: use lowercase letters, digits and underscores')
    if px.get('cover') and px['cover'] not in keys:
        err(f'cover "{px["cover"]}" is not an asset key')
    for i, o in enumerate(ops if isinstance(ops, list) else []):
        if isinstance(o, dict) and o.get('image_asset_key') and o['image_asset_key'] not in keys:
            err(f'openings[{i}].image_asset_key "{o["image_asset_key"]}" is not an asset key')

    refs = {}
    for i, e in enumerate((card.get('character_book') or {}).get('entries') or []):
        epx = (e.get('extensions') or {}).get('personax')
        if not epx:
            continue
        if not isinstance(epx.get('ref'), str) or not epx['ref']:
            err(f'character_book.entries[{i}] ({e.get("name")}): extensions.personax.ref must be a non-empty string')
        elif epx['ref'] in refs:
            err(f'entry ref "{epx["ref"]}" is used twice')
        else:
            refs[epx['ref']] = epx.get('kind', 0)
        if 'kind' in epx and check_type(f'entries[{i}].personax.kind', epx['kind'], 'int') and not 0 <= epx['kind'] <= 9:
            warn(f'entries[{i}].personax.kind {epx["kind"]} out of 0..9 becomes 0')
        if 'aliases' in epx:
            check_type(f'entries[{i}].personax.aliases', epx['aliases'], 'list')
    for i, b in enumerate(px.get('bindings') or []):
        if b.get('asset') not in keys:
            err(f'bindings[{i}].asset "{b.get("asset")}" is not an asset key')
        if b.get('entry') not in refs:
            err(f'bindings[{i}].entry "{b.get("entry")}" is not an entry ref')
        if 'default' in b:
            check_type(f'bindings[{i}].default', b['default'], 'bool')
    for i, l in enumerate(px.get('links') or []):
        for k in ('from', 'to'):
            if l.get(k) not in refs:
                err(f'links[{i}].{k} "{l.get(k)}" is not an entry ref')


def check_templates(px, root):
    tpls = px.get('templates', [])
    if not check_type('templates', tpls, 'list'):
        return
    if len(tpls) > 200:
        err('at most 200 templates')
    for i, t in enumerate(tpls):
        name = f'templates[{i}] ({t.get("name", "")})'
        if 'file' in t:
            path = os.path.join(root, t.pop('file'))
            if not os.path.isfile(path):
                err(f'{name}: file {path} not found')
                continue
            t['html'] = open(path, encoding='utf-8').read()
        if t.get('id', 0) != 0 or not is_int(t.get('id', 0)):
            err(f'{name}: id must be the number 0')
        t['id'] = 0 if is_int(t.get('id', 0)) else t.get('id')
        if t.get('slot') not in SLOTS:
            err(f'{name}: slot {t.get("slot")!r} is not one of {sorted(SLOTS)} (import fails)')
        if t.get('enabled') is not True:
            err(f'{name}: write "enabled": true explicitly')
        if 'sort' in t:
            check_type(f'{name}.sort', t['sort'], 'int')
        for k in ('name', 'html', 'css', 'pattern', 'flags'):
            if k in t:
                check_type(f'{name}.{k}', t[k], 'str')
        slot, pat, flags = t.get('slot'), t.get('pattern', ''), t.get('flags', '')
        if slot in ('regex', 'regex_prompt'):
            if not pat or len(pat.encode()) > 8192:
                err(f'{name}: pattern must be 1..8192 bytes')
            if not re.fullmatch(r'[gimsuy]*(?:<[^<>]{1,64}>){0,8}', flags or ''):
                err(f'{name}: flags {flags!r} must be gimsuy plus up to 8 <...> markers')
            if '<img' in pat:
                err(f'{name}: patterns cannot match <img="..."> (replaced by a placeholder before regexes run)')
        if slot == 'regex':
            if NESTED_QUANT.search(pat):
                err(f'{name}: nested quantifier — the player skips this template; use a bounded class like [\\s\\S]{{0,3000}}?')
            if 'i' in re.sub(r'<[^>]*>', '', flags):
                warn(f'{name}: the i flag stops the player hiding a half-streamed block')
            if literal_prefix(pat) < 2:
                warn(f'{name}: pattern should start with a fixed literal of 2+ chars (e.g. \\[LETTER\\|) so streaming can hide it')
        if slot == 'regex_prompt':
            if re.search(r'\(\?[=!<]|\\[1-9]', pat):
                err(f'{name}: regex_prompt uses RE2 syntax — no lookaround or backreferences (silently skipped)')
            if '{{' in pat or '{{' in t.get('html', ''):
                err(f'{name}: regex_prompt cannot contain {{{{...}}}} macros (silently skipped)')
            if '<' in flags or t.get('html', '').startswith('@@'):
                err(f'{name}: regex_prompt takes no <...> markers or @@ directives (silently skipped)')
        if slot == 'lua':
            src = t.get('html', '')
            if len(src.encode()) > 1 << 20:
                err(f'{name}: lua source over 1 MB')
            luac = shutil.which('luac5.4') or shutil.which('luac')
            if luac and src:
                with tempfile.NamedTemporaryFile('w', suffix='.lua', delete=False, encoding='utf-8') as f:
                    f.write(src)
                r = subprocess.run([luac, '-p', f.name], capture_output=True, text=True)
                os.unlink(f.name)
                if r.returncode:
                    err(f'{name}: lua syntax: {r.stderr.strip().replace(f.name, "lua")}')
            elif not luac:
                warn('luac not found: Lua syntax not checked here (check.mjs still loads it)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('-o', '--out')
    ap.add_argument('--check', action='store_true', help='validate only, write nothing')
    a = ap.parse_args()
    root = os.path.abspath(a.project)
    doc = json.load(open(os.path.join(root, 'card.json'), encoding='utf-8'))
    if doc.get('spec') != 'chara_card_v3':
        err('card.json: spec must be "chara_card_v3"')
    card = doc.get('data', {})
    if not card.get('name'):
        err('data.name (story title) is required')
    if len(card.get('name', '')) > 30:
        warn('data.name longer than 30 characters')
    if not card.get('first_mes'):
        err('data.first_mes (first opening) is required')
    px = (card.get('extensions') or {}).get('personax')
    if px is None:
        err('data.extensions.personax is missing: write the platform format (see references/card-format.md)')
    else:
        check_ext(px, card)
        check_templates(px, root)
    files = []
    for i, asset in enumerate(card.get('assets') or []):
        uri = asset.get('uri', '')
        m = re.match(r'embedd?ed://(.+)', uri)
        if not m:
            err(f'data.assets[{i}] uri {uri!r}: put the file in the project and write embeded://<path>')
            continue
        path = os.path.join(root, m.group(1))
        if '..' in m.group(1) or not os.path.isfile(path):
            err(f'data.assets[{i}]: file {m.group(1)} not found in the project')
        else:
            files.append((path, m.group(1)))
    for w in warnings:
        print('warning:', w)
    for e in errors:
        print('error:', e)
    if errors:
        sys.exit(f'{len(errors)} error(s); nothing written')
    if a.check:
        print(f'ok ({len(warnings)} warning(s))')
        return
    out = a.out or os.path.join(root, re.sub(r'[^\w.-]+', '_', card['name']) + '.charx')
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('card.json', json.dumps(doc, ensure_ascii=False, indent=1))
        for path, arc in files:
            z.write(path, arc, compress_type=zipfile.ZIP_STORED)
    print(f'wrote {out} ({os.path.getsize(out)} bytes, {len(files)} assets, {len(warnings)} warning(s))')


if __name__ == '__main__':
    main()
