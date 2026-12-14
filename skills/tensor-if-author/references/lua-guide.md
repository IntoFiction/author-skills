# Lua Development Guide

Card Lua on Tensor I.F. runs in a sandbox in the player's browser (Lua 5.4). Function names follow the conventions of community character-card trigger scripts (`getChatVar`, `listenEdit`, `risu-btn`…), but only the subset listed in this document is supported. This document covers how to write and how to test; the full function list is in section 6.

Two runnable examples: `example/rain-inn/notebook.lua` (minimal: drawer, form, editRequest) and `example/fog-telegraph/main.lua` (uses every pattern in section 5 of this document).

## 1. First decide whether you need Lua

Go down the list and take the first option that is enough:

| Need | Use | Why not Lua |
|-|-|-|
| Date, time of day, weather, location, characters present, inventory, action suggestions | Platform state (`state_schema`) | Native to the platform, no code |
| Numbers (HP, affection, money), stages, dice, random events, action buttons, conditional prompts | Rules layer (`story.rules`) | Runs on the server, can be validated, the player cannot tamper with it |
| Drawing a marker the model writes as a component (a letter, a chat box) | Display regex + `style` | Can hide a half-written marker during streaming |
| Forms, drawers, reading the message history to change the display, records that build up with the narration, calling the model to make a judgment, the card offering its own available actions | **Lua** | — |

Rules-layer variables and Lua card variables are two separate namespaces. Neither can read the other. A feature lives either entirely in the rules layer or entirely in Lua.

## 2. Execution model

### 2.1 Where it runs and who sees what

- Lua runs only in the player's browser. A script can hand the platform just two things: **card variables** (written with `setChatVar` / `setState`, saved with every turn) and **messages added by editRequest**.
- The narrator model sees: the story material + lorebook + history + player input + the system/user messages appended by editRequest. When Lua changes the display (`setChat`, `editOutput`, `editDisplay`), it does **not** change the history the model sees.
- The server macro `{{getvar::x}}` reads card variables. That is why Lua can switch lorebook entries with a variable (5.5). The variable name must appear somewhere in the story text, or the macro cannot read the value Lua wrote.

### 2.2 Call order in one turn

```text
Player presses send
  editInput(id, text) → rewrites the player's words (this is what is saved and displayed)
  onInput(id)        → return false to cancel this turn
  onStart(id)        → return false to cancel; called before every send (not on page load)
  editRequest(id, messages) → appends system / user messages for the model
—— Platform: rules layer before_turn → narration (streamed) → state extraction → rules layer after_turn ——
  editOutput(id, text) → rewrites the display of the new narration
  onOutput(id)         → updates variables from the new narration (runs again on page refresh: must be re-entrant)
Rendering each page: editDisplay(id, text, meta) → display regex → display macros → HTML sanitizing
```

Between turns, the player can trigger `onButtonClick`, `onFormSubmit`, `onDrop` and `risu-trigger` functions at any time.

The opening page only calls `editDisplay` (`meta.index == -1`). It does not call `onStart` or `onOutput`. The player cannot regenerate a narration: once a turn is saved, `onOutput` runs for it only when a new turn arrives and when the page is refreshed.

### 2.3 Where state is stored

| Method | Type | Use |
|-|-|-|
| `setChatVar(id, k, v)` / `getChatVar(id, k)` | String | Switches, counters, short text. Reads as the string `"null"` if never set |
| `setState(id, k, tbl)` / `getState(id, k)` | Table (stored as JSON, variable name is `__k`) | Lists, records. Reads as `nil` if never set |
| `story.default_vars` | String | Initial variable values, present from the opening. A switch variable read by a server macro **must** have a default here |

- Card variables are limited to 2,000 variables and 1 MB in total. Over the limit, the turn cannot be sent. **Any record that grows must have a cap** (the example keeps at most 12 clues).
- Variables the player changes between turns stay in the current browser tab only and are saved with the next turn. State that can be recomputed from the narration belongs in `onOutput`. Do not keep it only in button interactions.
- An empty table `json.encode({})` is `"{}"`, not `"[]"`.

## 3. File skeleton

One lua template is one file. In the project, write it as `{"id": 0, "slot": "lua", "name": "Main script", "enabled": true, "sort": 40, "css": "", "file": "main.lua"}`; pack.py inlines it when packing.

```lua
-- Constants and helpers
local MAX_ITEMS = 12

local function esc(s)  -- escape any text from the player or the model before building HTML
  return (tostring(s):gsub('&', '&amp;'):gsub('<', '&lt;'):gsub('>', '&gt;'):gsub('"', '&quot;'))
end

local function cut(s, n)  -- truncate by character; string.sub and # count bytes and will cut multi-byte text (Chinese, Japanese, Korean, emoji) in half
  if utf8.len(s) == nil or utf8.len(s) <= n then return s end
  return s:sub(1, utf8.offset(s, n + 1) - 1) .. '…'
end

local function list(id, key)  -- default value for getState
  local v = getState(id, key)
  return type(v) == 'table' and v or {}
end

-- State: onOutput updates it from the new narration (re-entrant)
function onOutput(id) end

-- Interaction: an entry point that uses a dialog or the model must be wrapped in async
onButtonClick = async(function(id, key) end)

-- Display: draw large UI blocks on the newest page only
listenEdit('editDisplay', function(id, text, meta)
  if meta.index ~= getChatLength(id) - 1 then return text end
  return text .. '\n<section class="my-panel">…</section>'
end)

-- Telling the model
listenEdit('editRequest', function(id, messages)
  return messages
end)
```

## 4. Hard rules

1. Except for `cbs`, `log`, `listenEdit`, `async` and `json.*`, every function takes the `id` received by the entry point as its first argument. Leaving it out raises `invalid access id`.
2. An entry-point function that calls `:await()` (dialogs, sleep) or the model (`LLM`, `simpleLLM`) must be wrapped in `async(function(id, …) … end)`. Otherwise it raises `attempt to yield across a C-call boundary`. `onStart`, `onInput`, `onOutput`, `onButtonClick`, `onFormSubmit`, `onDrop` and `risu-trigger` functions can all be wrapped this way. `listenEdit` callbacks are the opposite: `editInput`, `editRequest` and `editOutput` can await directly, and you must **not** wrap them in `async` (the return value is lost if you do).
3. Inside `editDisplay` you cannot change messages, open dialogs or call the model. You can read and write variables. It is called for every page, and the result is cached when neither the variables nor the source text have changed.
4. `onOutput` runs again when the page is refreshed: handling the same narration twice must give the same result. The safest way is to handle each narration only once (use `setChatVarChanged` to remember "message count + length", see 5.1). De-duplicating by name alone is not enough: when the record has a cap, an old entry that was pushed out is taken for a new one on the re-run and collected again.
5. Every marker you ask the model to output needs a consumer (a display regex or editDisplay). Otherwise the player sees the raw marker. Drawing markers with a display regex is better: it runs **after** editDisplay, and it can still hide a half-written marker during streaming.
6. A single call is limited to 3 seconds (time spent waiting for the player or the model does not count), and initialization to 15 seconds. After 3 consecutive failures the script is turned off for the session. Do not do heavy work at the top level.
7. Not available: `io` `package` `require` `debug` `dofile` `loadfile` `string.dump`; `os` only has `time` `date` `clock` `difftime`. These raise an error when called: `request` `generateImage` `loadLoreBooks` `upsertLocalLoreBook` `insertChat` `cutChat` `stopChat` `similarity` `setName` `getDescription` `setDescription` `getAuthorsNote` `setCharacterFirstMessage` `getBackgroundEmbedding` `setBackgroundEmbedding` `getGlobalVar` `getCharacterImage` `getPersonaImage`. There is no substitute for network requests or image generation.

## 5. Common patterns

The snippets below all come from `example/fog-telegraph/main.lua`. You can compare them directly with the full code and its test `tests/clue-board.json`.

### 5.1 Have the model output a marker, and collect it in Lua

Describe the format in `post_history_instructions` and give a **filled-in** example (the model copies placeholder words verbatim):

```text
When {{user}} really does find a new, concrete clue, write one line on its own after that passage of narration: `[CLUE|clue name|one-sentence note]`, for example `[CLUE|Half a codebook|The codebook hidden in the drawer has lost its back half, and the tear is fresh]`. One clue per turn at most; write none in a turn with no new find. Keep the clue name within 30 characters and the note within 100 characters, with no `|` or `]` in either.
```

```lua
local CLUE_LINE = '%[CLUE|([^|%]\n]+)|([^%]\n]*)%]'

function onOutput(id)
  local text = getCharacterLastMessage(id)
  local list, added = clues(id), false
  -- Handle each narration only once: return straight away on the re-run after a page refresh
  if not setChatVarChanged(id, 'clue_seen', getChatLength(id) .. ':' .. #text) then return end
  for name, note in text:gmatch(CLUE_LINE) do
    name = cut(name, 30)
    if not has(list, name) then             -- a clue with the same name is collected only once
      list[#list + 1] = { name = name, note = cut(note, 100) }
      added = true
    end
  end
  while #list > MAX_CLUES do table.remove(list, 1) end
  if added then setState(id, 'clues', list) end
end
```

Keep the two sides in step: the display regex must accept everything the Lua pattern accepts. If the regex caps a field at 60 characters and the model writes 80, Lua still collects the clue but the raw marker stays on screen. Set the regex bounds well above the lengths the format instruction asks for, and scale all of them to the story language (CJK text needs roughly 40% of the English numbers).

The marker's consumer is a display regex (which draws it as a small card), plus a `regex_prompt` that squeezes the markers in the history down to one phrase, so the model does not imitate the history and write markers at random:

```json
{"id": 0, "slot": "regex", "name": "Clue card", "enabled": true, "sort": 10, "flags": "g", "css": "",
 "pattern": "\\[CLUE\\|([^|\\]\\n]{1,60})\\|([^\\]\\n]{0,200})\\]", "html": "<div class=\"fog-clue\">🔎 Clue found: <b>$1</b> - $2</div>"},
{"id": 0, "slot": "regex_prompt", "name": "Clues in the history, squeezed to one phrase", "enabled": true, "sort": 20, "flags": "g", "css": "",
 "pattern": "\\[CLUE\\|([^|\\]\\n]{1,60})\\|[^\\]\\n]{0,200}\\]", "html": "(Clue found: $1)"}
```

Marker syntax: use a bracketed line block or a tag without a hyphen. Start with a fixed literal of at least 2 characters (`\[CLUE\|`). Do not use the `i` flag. Use ASCII separators. Do not use paired tags with a hyphen (`<x-a>…</x-a>` is removed together with its content).

### 5.2 Draw a panel on the newest page only

The play page is a conversation log, and the components of every page stay on screen. Draw UI such as a status panel on the newest page only:

```lua
listenEdit('editDisplay', function(id, text, meta)
  if meta.index ~= getChatLength(id) - 1 then return text end   -- the opening page has index = -1, and getChatLength = 0 at that point
  return text .. '\n' .. board(id)
end)
```

A component must be a block-level element or carry a `class`. Set both `color` and `background` (the site has a dark background, `#0a0a0c`), and design for a minimum width of 320 px.

### 5.3 Buttons, forms, drag and drop

```lua
-- <button risu-btn="board">Clue board</button>
-- <form risu-form="note_add"><input name="note" maxlength="120" required><button type="submit">Add</button></form>
-- <div risu-drag="piece_a">…</div> dragged onto <div risu-drop="cell_3">…</div>
onButtonClick = async(function(id, key)
  if key == 'board' then
    setChatVar(id, 'board_open', getChatVar(id, 'board_open') == '1' and '0' or '1')
  end
end)

function onFormSubmit(id, key, meta)
  local form = json.decode(meta)              -- meta is a JSON string {"data": {"field": "value"}}
  local text = form and form.data and form.data.note or ''
end

function onDrop(id, from, to) end
```

- After a click the player app re-renders, and the panel reads the new variables. Buttons on older pages can still be clicked, so their effect must not depend on which page the button is on.
- Form values are all strings: a `<select>` gives the `value` of the selected option, an unchecked checkbox does not appear, and a field name that appears more than once gives an array.
- Do not put a colon in a `risu-btn` value (`a:b` does not work). Use `a-b`.
- A form can have at most 50 fields, with 2,000 characters per value. Available controls: text, number, date, time, hidden and search inputs, `<select>`, `<textarea>`.

### 5.4 Choice buttons: fill in the input box for the player

```lua
addChat(id, 'user', 'I gather up the clues I have sorted and knock on the duty chief\'s door.')
```

The text goes into the input box and is sent only when the player presses send. A script cannot send a turn on the player's behalf.

### 5.5 Switch lorebook entries with a variable

When the lorebook selects entries by keyword, it does not look at the messages appended by editRequest. To let Lua decide when a piece of lore takes effect: make the entry always-on, wrap its content in a server macro, and have Lua write the switch variable:

```text
{{#if {{getvar::truth_open}}}}(Use only when {{user}}'s investigation is getting close.) The Petrel never sank…{{/if}}
```

```lua
setChatVar(id, 'truth_open', #list >= 3 and '1' or '0')
```

- Write `"truth_open": "0"` in `default_vars`. Without a default, the macro is handled as "keep the first branch", and the entry is injected every turn.
- An entry that evaluates to empty is not injected and does not use up budget.

### 5.6 Tell the model about script state

```lua
listenEdit('editRequest', function(id, messages)
  local list = clues(id)
  if #list == 0 then return messages end
  messages[#messages + 1] = { role = 'system', content = 'Clues ' .. getPersonaName(id) .. ' already holds: ' .. names(list) .. '. Do not hand out these clues again.' }
  return messages
end)
```

- Only newly added system / user messages are passed to the model. Changing items already in `messages` has no effect.
- At most 6 messages per turn, 8,000 characters per message and 24,000 characters in total. Anything beyond that is truncated.
- The appended messages are given to the narrator model as supplementary notes to the story, with lower priority than the post-history instructions. You can use the server macros `{{user}}` and `{{getvar::x}}` in them; concatenating `getPersonaName(id)` directly also works.

### 5.7 Call the model to make a judgment

```lua
onButtonClick = async(function(id, key)
  if key ~= 'deduce' then return end
  local r = simpleLLM(id, 'From the clues below, state the most likely inference in one sentence (100 characters or fewer):\n' .. lines)
  if not r.success then alertError(id, 'The deduction came to nothing. Try again in a moment.') return end
  setChatVar(id, 'deduction', cut(r.result, 160))
end)
```

- `LLM(id, messages)` / `axLLM` / `simpleLLM(id, text)` use the model the platform provides. They do not stream, you cannot choose the model, and there is no extra charge. Roles in `messages`: `system`, `user`, `assistant`. On failure they return `success = false` and do not throw.
- At most 8 calls per entry-point invocation, plus per-turn and per-minute rate limits (about 20 calls per minute). Call the model only when a judgment is needed, not on every render. Calls inside `editDisplay` always fail.
- Within one turn, the same request gets the same result, so a model call in `onOutput` does not change its answer after a page refresh.
- For model text shown to the player, state the length and content limits in the prompt.

### 5.8 The card offers its own action suggestions

When the script knows which actions are possible (legal moves in a board game, clues not yet examined), it can offer the suggestions itself. The player app shows these instead of the ones the platform generates:

```lua
setState(id, 'px_suggestions', {
  { title = 'Examine "Pea coat"', content = 'I take a closer look at "Pea coat"…' },
})                                    -- 3 at most; plain strings also work
```

- If this variable has never been set: the platform-generated suggestions are shown. If it is set to an empty table: no suggestions are shown (it does not fall back to the platform's).
- The opening page does not call `onOutput`. To offer suggestions before the first turn, set them in `editDisplay` (opening page, `meta.index == -1`).

### 5.9 Opening menu

Before the first turn, `addChat(id, 'char', text)` / `removeChat(id, i)` can add messages after the opening text (at most 20 messages, 20,000 characters in total), for an opening menu. `{{user}}` in these messages is not replaced; build the text yourself with `getPersonaName`. For a choice of opening, prefer multiple openings (`alternate_greetings`).

## 6. Function list

| Function | Returns | Notes |
|-|-|-|
| **Variables** | | |
| `getChatVar(id, k)` / `setChatVar(id, k, v)` | string / — | Values are always converted to strings; reads as `"null"` if never set |
| `setChatVarChanged(id, k, v)` | true / nil | Returns true only if the value changed |
| `getState(id, k)` / `setState(id, k, v)` / `setStateChanged` | any / — / true,nil | Stored as JSON, variable name `__k`; reads as nil if never set |
| **Reading messages** (indexes start at 0, negative numbers count from the end, the opening text is not counted) | | |
| `getChatLength(id)` | int | 0 = play has not started yet |
| `getChat(id, i)` | `{role, data, time}` / nil | `role` is `user` or `char` |
| `getFullChat(id)` / `getRecentChats(id, n)` | array | |
| `getChatData(id, i)` / `getChatRole(id, i)` | string | Returns an empty string when out of range |
| `getCharacterFirstMessage(id)` | string | The opening text |
| `getCharacterLastMessage(id)` / `getUserLastMessage(id)` | string | Newest narration (the opening text if play has not started yet) / newest player message |
| **Changing messages** (display only) | | |
| `setChat(id, i, text)` | — | Rewrites are saved with the next turn (about 100,000 characters in total, oldest dropped first). A card that rewrites the full text every turn in a long run should use `editDisplay` instead and recompute from variables |
| `setFullChat(id, chat)` | — | Changing text works as with setChat; deleting and inserting are not possible and are skipped with a notice |
| `addChat(id, 'user', text)` | — | Fills in the input box |
| `addChat(id, 'char', text)` / `removeChat(id, i)` | — | Before the first turn only |
| **Story and player** | | |
| `getPersonaName(id)` / `getPersonaDescription(id)` / `getName(id)` | string | Player character name / description / story name |
| `getLoreBooks(id, title)` | `{comment, content, key}`[] | Exact match on title; content is empty when `entry_visibility = 0` |
| **UI** | | |
| `alertNormal(id, text)` / `alertError(id, text)` | — | Notice |
| `alertInput(id, prompt):await()` | string | ≤ 200 characters; if cancelled, this call fails |
| `alertSelect(id, {'A','B'}):await()` | string | Index of the selected item (from 0), `"-1"` if closed; at most 20 items |
| `alertConfirm(id, text):await()` | boolean | |
| `reloadDisplay(id)` | — | Re-renders |
| **Model** | | |
| `LLM(id, msgs)` / `axLLM(id, msgs)` / `simpleLLM(id, text)` | `{success, result}` | See 5.7 |
| **Utilities** | | |
| `cbs(text)` | string | Evaluates display macros (`mechanics.md` section 5), e.g. `{{raw::key}}` to get an image URL |
| `sleep(id, ms):await()` | — | ≤ 3,000 ms |
| `getTokens(id, text):await()` / `hash(id, text):await()` | number / string | Token estimate / SHA-256 |
| `json.encode(v)` / `json.decode(s)` | | An empty table encodes as `"{}"`; `json.decode('null')` is nil |
| `log(v)` | — | Browser console |
| `async(fn)` | function | See section 4, rule 2 |

Entry points: `listenEdit('editInput'|'editRequest'|'editOutput'|'editDisplay', fn)`, `onInput`, `onStart`, `onOutput`, `onButtonClick(id, key)`, `onFormSubmit(id, key, meta)`, `onDrop(id, from, to)`, any global function (`risu-trigger="fn"`).

## 7. Local testing

```bash
python3 scripts/pack.py <project> --check    # fields, types, templates, Lua syntax
node scripts/check.mjs <project>             # runs the Lua and the display regexes (run npm install in scripts/ the first time)
```

check.mjs does four things: compiles the display regexes; loads the Lua; renders every opening and every `samples/*.txt` as a narration and reports protocol text left visible on screen; runs `tests/*.json`.

It is a stand-in written from this document, not the site itself: it does not sanitize HTML, apply CSS, time calls or call the model (model calls return the text given in the test). What it catches: syntax and runtime errors, a missing `id`, a missing `async` wrapper, an `onOutput` that is not re-entrant (it deliberately calls it twice every turn), markers with no consumer, references to image keys that do not exist.

`tests/*.json` are interaction tests, one run per file:

```json
{
  "opening": 0,
  "steps": [
    {"expect": {"page": "Clue board \\(0\\)"}},
    {"send": "I go downstairs to find Old Wei.", "narration": "Old Wei tells the truth.\n\n[CLUE|Pea coat|A man came at half past twelve and told the porter to keep him out of the log]",
     "expect": {"state": {"clues": [{"name": "Pea coat", "note": "A man came at half past twelve and told the porter to keep him out of the log"}]}, "suggestions": 1}},
    {"button": "deduce", "expect": {"notices": "Too few clues"}},
    {"send": "I check the codebook.", "narration": "Half of it is gone.\n\n[CLUE|Fresh tear|The back half of the codebook was torn out not long ago]",
     "expect": {"state": {"clues": [{"name": "Pea coat", "note": "A man came at half past twelve and told the porter to keep him out of the log"}, {"name": "Fresh tear", "note": "The back half of the codebook was torn out not long ago"}]}}},
    {"button": "deduce", "llm": "Whoever sent the telegram knows the old codebook.", "expect": {"vars": {"deduction": "Whoever sent the telegram knows the old codebook."}}},
    {"button": "report", "expect": {"fill": "knock on the duty chief's door"}},
    {"send": "@fill", "narration": "Zhou Lan opens the door.", "expect": {"request": "current theory"}}
  ]
}
```

| Step key | What it does |
|-|-|
| `send` + `narration` | One complete turn: editInput → onInput → onStart → editRequest → uses `narration` as the narration → editOutput/onOutput → draws the new page. `"@fill"` sends the text last filled in by `addChat(id,'user',…)`. `"stopped": true` means onInput/onStart is expected to cancel this turn |
| `button` / `form` + `data` / `trigger` / `drop: [from, to]` | A player interaction; the newest page is redrawn afterwards |
| `llm` | The text that later model calls return. `false` makes them fail (`success = false`) |
| `answer` | The value that later dialogs return: the text for `alertInput`, the index for `alertSelect` (default `"0"`); for `alertConfirm`, write `"false"` to cancel |
| `expect.vars` | Values of card variables (strings) |
| `expect.state` | Values from `getState` (JSON, key order does not matter) |
| `expect.page` / `notPage` | A regex the newest page (HTML + text) matches / does not match |
| `expect.request` / `notRequest` | The messages editRequest added in the last turn |
| `expect.fill` | The text filled into the input box |
| `expect.suggestions` | The number of suggestions the card offers |
| `expect.notices` | A regex the notices (alertNormal / alertError) match |

Offline tests prove the script logic is right. **Whether the model writes the markers in the right format** can only be confirmed by test play on the site (at least 5 turns per opening; for a card with Lua state, also play one long run and watch whether the variables keep growing).

## 8. Common errors

| Symptom | Cause | Fix |
|-|-|-|
| `invalid access id` | The first argument `id` is missing | Add it |
| `attempt to yield across a C-call boundary` | An entry point that opens a dialog / calls the model is not wrapped in `async` | `onButtonClick = async(function(id, key) … end)` |
| The panel appears on every page | editDisplay does not check for the newest page | Return the text unchanged when `meta.index ~= getChatLength(id) - 1` |
| The panel on the old page does not go away after a new turn | editDisplay results are cached by variable version | Same as above; or wrap the panel HTML in `{{#if {{equal::{{chat_index}}::{{lastmessageid}}}}}}…{{/if}}` |
| Records are duplicated, or dropped records come back, after a page refresh | onOutput is not re-entrant | Handle each narration once (section 4 rule 4, 5.1) |
| `[CLUE|…]` shows on the page | The marker has no consumer, or full-width punctuation (e.g. ［ ｜ ］) was used | Add a display regex; use ASCII separators |
| A half-written marker shows during streaming | The marker is consumed only by editDisplay, or the regex does not start with a fixed literal | Use a display regex that starts with `\[CLUE\|` |
| An entry is injected every turn | The switch variable has no default | Write `"0"` in `default_vars` |
| `getLoreBooks` content is empty | `entry_visibility` is 0 | Change it to 1, or put the data in Lua |
| Multi-byte text (Chinese, Japanese, Korean, emoji) is cut into garbage | `string.sub` counts bytes | Use `utf8.offset` |
| Turns cannot be sent in a long run | Card variables exceed 1 MB | Put a cap on records |
| The whole script suddenly stops working | Turned off after 3 consecutive failures | Check the card script errors in the browser console |
| A button does nothing | The `risu-btn` value contains a colon | Use `-` instead |
