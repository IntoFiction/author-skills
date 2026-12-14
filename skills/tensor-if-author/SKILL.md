---
name: tensor-if-author
description: Use when a creator wants to make a Tensor I.F. story (if.tensorhub.art interactive fiction; 剧本 / 劇本 / ストーリー / 스토리) from scratch — designing the gameplay, writing the setting, characters, openings and lore, adding rules, display regexes or Lua scripts, and packing a .charx that imports and plays directly. Also for checking or fixing a hand-written Tensor I.F. card.json or Lua script before upload. Works in English, Simplified Chinese, Traditional Chinese, Japanese and Korean.
---

# Tensor I.F. story authoring

Take the creator from an idea to a `.charx` that imports and plays as is: gameplay design → choosing implementations → writing → mechanics (rules layer / regexes / Lua) → assets → assembly and validation → pack, import, test play.

| File | When to read it |
|-|-|
| `references/writing-guide.md` | Before stages 1 and 3: what a story is made of, how to write each part, how to keep the story moving, content rules |
| `references/card-format.md` | Stage 6, field by field while assembling card.json: types, defaults, limits, and which mistakes fail silently |
| `references/mechanics.md` | Stages 2 and 4: the four layers, rules layer, protocol markers and display regexes, HTML / CSS, macros, state, images and music, limits, common failures |
| `references/lua-guide.md` | Required before writing Lua in stage 4: run model, skeleton, common patterns, function list, local test format |
| `example/rain-inn/` | Rules layer (numbers, dice, event table, action buttons, HUD) + a letter regex + a minimal Lua script |
| `example/fog-telegraph/` | Lua in full: collecting markers, a panel on the newest page, buttons, card-provided suggestions, a model call, an entry switched by a variable, with interaction tests |
| `scripts/pack.py` | Validates and packs. `--check` validates only |
| `scripts/check.mjs` | Offline run: display regexes, Lua, how openings and sample narrations are drawn, interaction tests |

## Languages

The skill's documents and examples are in English. The creator and the story do not have to be.

- **Conversation.** Reply in the language the creator writes in. Supported: English, Simplified Chinese, Traditional Chinese, Japanese, Korean. When the language is unclear, use English. Write `design.md` in the same language.
- **Story language.** Ask in stage 1. Default to the language the creator is speaking. A story has one language: `story.languages` is `["en"]`, `["zh-CN"]`, `["zh-TW"]`, `["ja"]` or `["ko"]`, and it cannot be changed after import.
- **Write, do not translate.** Every piece of story text — setting, entries, openings, instructions, labels, button text, Lua strings shown to the player or sent to the model — is written directly in the story language. Do not copy the English examples' wording into a story in another language. For `zh-TW` use Traditional characters and Taiwan usage, not converted Simplified text.
- **What stays ASCII in every language:** the marker name and its brackets and separators (`[LETTER|…|…]`; an uppercase English or romanised word), JSON keys, asset keys and file names, variable names, entry `ref`s, and the enum values the format defines (`time_of_day`, `weather`, style options). The category tag is always `Role Play` or `Simulator`; other tags are in the story language. Inside a marker the content is in the story language, and so are the slot names in the format instruction's example.
- **Lengths.** Limits are in characters. Writing guidance differs by script: an opening is 300–800 CJK characters or roughly 200–500 English words. Budgets count about 1 token per CJK character and about 1 token per 4 characters of other text.
- **Lua.** Cut text with `utf8.offset`, never `string.sub`, so Chinese, Japanese and Korean text is not cut mid-character. The examples' length caps (in the format instruction, the Lua `cut` calls and the regex bounds) are tuned for English: for CJK use roughly 40% of them, e.g. a 30 / 100 character name / note becomes 12 / 40.

The site's labels in each language:

| | en | zh-CN | zh-TW | ja | ko |
|-|-|-|-|-|-|
| Author area | My stories | 我的剧本 | 我的劇本 | マイストーリー | 내 스토리 |
| Create | New story | 新建剧本 | 新建劇本 | 新しいストーリー | 새 스토리 |
| Upload | Import a character card | 导入角色卡 | 匯入角色卡 | キャラクターカードを取り込む | 캐릭터 카드 가져오기 |

## How to work

- **One stage at a time.** At the end of each stage give the creator a short result, wait for a yes or changes, then move on. Do not write the whole card in one go. If the creator says to go ahead with your recommendations for everything, carry on through the stages and summarise the decisions at the end.
- **Ask at most 3–4 questions per round.** Give each question 2–3 concrete options and a recommendation, so the creator can answer "go with your picks". Do not ask what they have already told you.
- **Write decisions into `design.md`** in the project directory (template in stage 1) and update it at the end of each stage. All later writing follows it.
- Follow the content rules (`writing-guide.md` section 5) while writing; there is no need to ask.
- Use only text and images the creator made or has the rights to. If they ask for fan work of an existing title, raise the rights question and proceed as they answer.
- These documents describe the behaviour authors can rely on. Do not guess at anything they do not cover: check with `scripts/`, then confirm with a test play on the site.

## Stage 0: Setup

1. Create a project directory, laid out as in `card-format.md` section 1. The easiest start is to copy an example directory and change it.
2. Check the tools:
   - `python3` (pack.py; standard library only).
   - `luac5.4` or `luac` (optional; pack.py uses it to check Lua syntax).
   - `node` 18 or later (check.mjs). Before first use run `npm install` in this skill's `scripts/` directory (it installs one package, the Lua engine wasmoon, into `scripts/node_modules`).
3. If the node dependency cannot be installed, skip check.mjs, tell the creator which layer of checking is missing, and make up for it with test play on the site.

## Stage 1: Gameplay design

Read `writing-guide.md` first. Then ask (skip what is known):

1. **Subject and tone**: the story in one sentence, genre, voice (restrained / heated / light…), and the story language.
2. **Who the player is**: a fixed identity, a few preset identities (at most 5), or the player as themselves.
3. **Core loop**: what the player mostly does each turn (talk, investigate, manage, fight, court…), and roughly how many turns a playthrough takes.
4. **Momentum**: at least two of these three — an end point or a clock (days, rounds, chapters), a source of events (event table, clues, schedule), NPCs with their own agenda (what each main NPC wants, what they will do for it, where it collides with `{{user}}`).
5. **Openings**: 2–4, each with its own starting point, relationship stage or timeline.
6. **Mechanics**: numbers, dice, collected records, custom interface, model judgments — which are wanted.
7. **Category**: `Role Play` (fixed cast, fixed storyline) or `Simulator` (open world, many characters, rules and numbers). The visual novel (`story.kind = 3`) is a separate kind; see `card-format.md` section 9.

Write `design.md` for the creator to confirm:

```markdown
# <Title> (≤ 30 characters)
- One sentence:
- Category / language / adult content or not:
- Player identity:
- Core loop:
- Momentum: end point or clock / source of events / NPC agendas
- Openings: 1. … 2. …
- Mechanics: (one line each; stage 2 fills in the implementation)
- Size: about N characters of always-on setting, N characters, N entries for places and the rest
```

## Stage 2: Choosing implementations

For each mechanic take the first of the four layers that is enough (`mechanics.md` section 1) and write it into `design.md` as a table:

| Mechanic | Implementation | Notes |
|-|-|-|
| Place, time, who is present | Platform state | `state_schema` |
| Trust 0–100 | Rules layer int + graded field | |
| Search roll | Rules layer action + roll | |
| Letters | Protocol marker + display regex + regex_prompt | |
| Clue board | Lua | collecting, panel, suggestions |

Rules:

- Rules-layer variables and Lua variables cannot see each other: put a whole feature in one layer.
- Do not write Lua for what platform state and the rules layer can do. When Lua is needed, read all of `lua-guide.md` first.
- For every marker the model is asked to write, name its consumer (display regex / Lua editDisplay / rules-layer extract).
- A visual novel takes no format instructions, display regexes or Lua.

## Stage 3: Writing

Write in this order. Show each block to the creator and revise as they ask:

1. **Story setting** (`description`): the world, the situation, who `{{user}}` is, the clock that drives things. It is sent every turn, so its length is a direct cost: write what is needed.
2. **Opening scenario** (`scenario`): time, place, the state of play.
3. **Characters** (lorebook kind 1 entries, one each): looks, temperament, way of speaking, what they call `{{user}}`, what they want, what they will do for it, where it collides with `{{user}}`. Main characters are always-on; the rest use keywords. Spell each person's name one way throughout.
4. **Other entries**: places, items, factions, rules. Keep each under 500 CJK characters or about 300 English words. A place entry gets one line on "what is going on here and who wants what". Keep always-on entries few and tight, their total below the budget (default 6,000 tokens).
5. **Openings** (`first_mes`, `alternate_greetings`): each ends on something unresolved with a deadline, not on "you look around". The opening text sets the narration's language and voice.
6. **Preset identities** (kind 9 entries, optional).
7. **Post-history instructions** (`post_history_instructions`): way of speaking, hard constraints, format instructions for protocol markers. A format instruction gives a filled-in example, not placeholders.
8. **Style** (`story.lore_settings.style`): pace, point of view, length, share of dialogue, a line on tone.
9. **Listing**: the blurb on the story page (`creator_notes`; for players, not for the narrator model) and tags.

Writing requirements: the player character is always `{{user}}`; never write "reply in language X"; never tell the model to print a status bar or a numbers panel (the platform keeps state); leave `system_prompt` empty.

## Stage 4: Mechanics

- **Rules layer**: write `vars` first, then `rules`, `actions`, `prompts`; the interface is a `hud` template. Follow `example/rain-inn/card.json`; fields are in `card-format.md` section 8. String values take quotes (`"'search'"`).
- **Protocol markers**: write the format instruction (`post_history_instructions`), the display regex, the `regex_prompt` and the `style` together. The rules are in `mechanics.md` section 3.
- **Lua**: read `lua-guide.md`; start from the skeleton in its section 3 and from `example/fog-telegraph/main.lua`. Write `tests/*.json` as you go (`lua-guide.md` section 7) and run check.mjs each time you add an entry point.
- For each kind of protocol marker write one or two `samples/*.txt`: narration as the model might write it. check.mjs checks that no raw marker is left on screen after drawing them.

## Stage 5: Assets

- At least a cover (`kind: "cover"`) and one picture per main character (`portrait`, bound to the character's entry, `default: true`). At most 5 per character; the first is the avatar.
- Pictures used only by the interface (referenced from Lua or regexes with `{{raw::key}}`) are `icon`. The rest go into the available-images list, and the narrator model inserts them with `<img="key">`.
- Keys and file names: lowercase letters, digits, underscores; neutral, descriptive names (`lin_default`, `inn_hall`). webp, longest side ≤ 1280 px.
- Pictures go through the platform's moderation review; rejected ones are listed in the import report.
- If the creator has no pictures yet, run the whole flow with placeholders and tell them to replace these before publishing. The pictures in the example directories are placeholders.
- Music (optional): audio files import as `bgm`. Describe when each track fits in `state_schema.properties.bgm.description`; the first track of an opening goes in `initial_state.bgm`.

## Stage 6: Assembly and validation

1. Assemble `card.json` following `card-format.md` (platform format, `format: 1`, `story.languages` required). An example's card.json works as a template.
2. `python3 scripts/pack.py <project> --check`. Fix every error; judge each warning. It checks the mistakes that fail without an error: types, `enabled`, slots, asset and binding references, rules-layer structure, regex style, Lua syntax.
3. `node scripts/check.mjs <project>`, until it prints `ok`. It runs the Lua and the display regexes. It does not run the rules layer or draw `hud` / `panel` templates: those are confirmed by the import and the test play.
4. Self-check:
   - [ ] Every protocol marker has a consumer; no raw marker shows in the sample narrations.
   - [ ] Always-on entries total less than `token_budget`.
   - [ ] Every entry switched by Lua has its switch variable in `default_vars`.
   - [ ] Every record that grows has a cap.
   - [ ] Player and model text is escaped wherever HTML is built.
   - [ ] No leftover placeholders, no misspelt `{{`, no "reply in language X".
   - [ ] All story text is in the story's one language.

## Stage 7: Pack, import, test play

1. `python3 scripts/pack.py <project>` writes `<title>.charx` into the project directory, with spaces in the title turned into `_` (`-o <path>` to put it elsewhere). Only `card.json`, the Lua files its templates name and the assets it lists go into the file.
2. On if.tensorhub.art the creator opens My stories → New story → Import a character card and uploads the charx. The import runs in the background and takes a few minutes. An author can have at most 50 stories and one import at a time.
3. Read the import report: it must say `personax: true` (if not, the extension block was ignored as a whole: back to stage 6), and `rejected_assets` must be empty.
4. Test play (the author can play the draft from the editor):
   - At least 5 turns per opening. Watch whether the narration writes markers in the given format, whether half-written markers show while it streams, whether panels and buttons work.
   - For a card with Lua state, play one long session and confirm the variables do not keep growing.
   - The browser console shows no card script errors.
   - Components lay out properly on desktop and at a 390 px phone width.
5. To fix something: change the project files → validate again → pack and import again. Scripts only arrive with the card; the editor cannot change Lua. Delete the old draft.
6. Before publishing go through the checklist in `writing-guide.md` section 6. Publishing and visibility are the creator's actions on the site. Stories have no versions: after publishing, saved changes reach readers immediately.

Offline checks prove the structure and the script logic. **Whether the model writes the markers in the given format** is only settled by test play.

## Common pitfalls

| Symptom | Cause |
|-|-|
| After import the templates, rules and Lua are all gone and default templates appear | One wrong type in the extension block (a number in `default_vars`, `enabled` not written as true, a string `id`) → pack.py reports it |
| Import fails with `extensions.personax rules: …` | Rules-layer error, usually a string without quotes |
| Import fails with `unknown slot` | A slot outside `card-format.md` section 6 |
| Example dialogue has no effect | It is in `mes_example`; the platform format reads `story.lore_settings.examples` |
| `[XXX\|…]` shows on the page | The marker has no consumer, or full-width punctuation was used |
| `regex_prompt` has no effect | Lookaround, backreference, `{{…}}` or a `<…>` flag: skipped silently |
| The background picture in `style` is gone | A `style` template cannot contain `url()`; put it in the `style` attribute of an element the regex / Lua outputs |
| A picture is missing | It failed moderation review (see the import report), or it was an external link: pictures are embedded in the charx |
| The player's message shows a stale dice number | An action's `text` is filled in before its rules run; tell the model the result with `prompts` |
| Anything Lua | `lua-guide.md` section 8 |
