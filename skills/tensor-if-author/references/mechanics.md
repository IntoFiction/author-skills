# Mechanics reference

Tensor I.F. hosts and runs stories on the platform. That makes them differ in three ways from cards that run on the player's own machine:

- **The platform assembles the prompt.** A card cannot control the full request. It can only influence it through fixed fields and injection points.
- **Scripts run on two sides.** The rules layer and prompt regexes run on the server. Display regexes, display macros and Lua run in the player's browser, inside a sandbox.
- **Scripts can only be imported with a card.** The authoring UI cannot edit them. The workflow is: write the card offline, pack it as a charx, upload it, test-play it, then edit and upload again.

For a field-by-field description see `card-format.md`. For Lua see `lua-guide.md`.

## 1. The four layers

Go through them in this order and pick the first one that meets the need:

| Order | Approach | Runs on | Use for |
|-|-|-|-|
| 1 | Platform state and action suggestions | Server | Date, time of day, weather, location, characters present, inventory, choice buttons. No script needed. |
| 2 | Rules layer | Server | Numbers, phases, dice, random event tables, action buttons, conditional prompts, extraction from the narration text. The player cannot tamper with it. |
| 3 | Display regex plus CSS | Browser | Drawing protocol text from the model as components, such as letters or a chat UI. |
| 4 | Lua | Browser | Cases that need client-side logic: forms, drawers, records that build up with the narration, calling a model to make a judgment, the card offering its own choice of actions. |

Rules-layer variables and card variables (Lua, the `getvar` macro) are two separate namespaces that cannot see each other. Put a feature either entirely in the rules layer or entirely in Lua.

## 2. Rules layer

The rules layer lives in `story.rules` and is a JSON object. The model judges "what happened"; the rules compute "what the result is". It is validated on import, and a single error makes the whole card fail to import. For the full fields of each key see `card-format.md` section 8.

| Key | Description |
|-|-|
| `vars` | Variable declarations. `type`: `int` (may set `min`, `max`, `bar`), `enum`, `string`, `bool`, `list`, `computed` (read-only, computed from `expr`). `show` is a subset of `["ui","prompt"]`: omitting it means both the player and the narrator model can see the variable, `[]` means hidden. `from: "state_model"` declares a graded field: the platform grades it every turn from the narration, and `desc` and `default` are required. |
| `rules` | `{"on": trigger, "if": condition, "do": [operations]}`. Triggers: `start`, `before_turn`, `after_turn`, `action:<name>`. Operations: `set`, `add`, `push`, `remove`, `roll` (e.g. `"3d6+2"`), `pick` (draws from a table; `exclude_recent` avoids repeats). |
| `tables` | Random tables. Each item is a string, or `{"value": "item", "weight": 2}`. |
| `actions` | Actions the player can trigger. `mode: "state"` only changes state and sends no turn. `mode: "turn"` runs the rules first, then sends a turn with `text` as the player's input. |
| `prompts` | Conditional prompts: `{"if": condition, "at": "system_end" \| "before_user", "once": true, "text": "…{{expression}}…"}`. With `once`, the prompt is injected only on the turn where the condition changes from false to true. |
| `extract` | Extraction from the narration text: `{"pattern": regex, "set": {"k": "$1"}, "strip": true}`. |

- **Expressions**: `== != < <= > >=`, `&& || !`, `+ - * / %`, unary minus, parentheses, the ternary `a ? b : c`, `true` / `false`, strings in single quotes. They can read every variable, `turn` (the turn number), `arg` and `args`. Functions: `clamp`, `rand`, `date_add`, `weekday`. For details such as execution order, the value of `turn`, and numeric bounds, see `card-format.md` section 8.
- **Quote your strings**: `"to": "'search'"`. Written as `"search"`, it is taken as a variable name.
- **A computed variable as a condition**: write `check_ok == true ? 'a' : 'b'`. Writing `check_ok ? …` directly fails to compile.
- **Limits**: rules JSON 256 KB, 200 variables, strings 2,000 characters, lists 200 items.

**UI**:

- The `hud` and `panel` templates show variables by referencing `{{vars.x}}`. The template syntax is a subset of Mustache: `{{a.b}}`, `{{#a}}`, `{{^a}}`, `{{.}}`. `{{{ }}}` is not supported.
- Allowed tags: `div span p b i em strong ul ol li img br hr small section header footer table button form input select option label details summary meter progress`.
- Buttons: `<button data-px-action="search_room" data-px-arg="201">`. Forms: `<form data-px-action="…">`; each field name must be a writable variable.
- Only the latest page is interactive. `state` actions are rate-limited (a few per second), so do not design rapid-click gameplay.
- The `px_` prefix is reserved for the platform.
- check.mjs does not run the rules layer and does not draw `hud` / `panel`. For this layer there is only the structural check in pack.py; confirm expressions and UI by importing and test-playing.

**Minimal event table**: draw an event every 5–6 turns and inject it into the prompt.

```json
{
  "vars": [{"key": "next_beat", "type": "int", "default": 4, "show": []}, {"key": "beat", "type": "string", "show": []}],
  "tables": {"beats": ["The innkeeper receives an urgent letter. She must reach the back hill before dawn, and asks whether {{user}} will come along.", "The ledger is gone, and a trail of small footprints crosses the snow."]},
  "rules": [
    {"on": "before_turn", "do": [{"set": "beat", "to": "''"}]},
    {"on": "before_turn", "if": "turn >= next_beat", "do": [
      {"pick": "beats", "into": "beat", "exclude_recent": 1}, {"set": "next_beat", "to": "turn + rand(5, 6)"}]}
  ],
  "prompts": [{"if": "beat != ''", "at": "before_user", "text": "This happens this turn (keep its scale in tune with this story's tone; postpone it if a climax is under way): {{beat}}"}]
}
```

For a complete example of numbers, dice checks, a graded field, action buttons and a HUD, see `example/rain-inn/card.json`:

1. The player clicks "Search the room". The rules roll 1d20 into `d20`, change the phase to `search`, and then send a turn with the action's `text`. The `text` is filled in before the rules run, so it does not contain the dice number.
2. `prompts` injects the check result before the player's input. The narrator model only describes success or failure.
3. Every 4 turns, `before_turn` draws an event from `night_events` and injects it into the prompt.
4. Every turn the platform supplies the grade `impact` (-2 to 2). `after_turn` increases trust by `impact * 5`.
5. `after_turn` also puts `phase` back to `arrive`, so the check result is injected for the search turn only, not for every later turn.
6. When trust reaches 60, a one-time prompt is injected: "the innkeeper is willing to reveal one piece of the past".

## 3. Protocol markers and display regexes

To make components such as letters, chat boxes or clue cards appear in the narration: define a marker format in `post_history_instructions`, the model writes in that format, and a display regex draws it as HTML.

### Protocol mode

A story is "a story with a display layer" if it has an enabled `regex` template, or its Lua contains `listenEdit("editDisplay", …)`, or its rules layer has `extract`. For such a story the platform lets the narration output markers in the format the story defines, and keeps them as they are. For a story without a display layer, HTML and marker lines in the narration are removed; only the image directive `<img="name">` is kept.

So every marker you ask the model to output must have a consumer: a display regex, Lua `editDisplay`, or `extract`. A marker without a consumer is shown to the player as raw text.

How to write markers:

- Use a square-bracket line block `[LETTER|sender|content]`, on a line of its own. You can also use a tag without a hyphen (`<letter …>`) or a self-closing tag. **Do not use paired tags with a hyphen** (`<x-a>…</x-a>`); they are removed together with their content.
- Start with a fixed literal of at least 2 characters (`\[LETTER\|`) and do not use the `i` flag. The player app relies on it to hide unfinished blocks during streaming. An optional character cuts the literal short: the literal of `\[ ?LETTER` is only `[`.
- Use ASCII for separators and punctuation.
- Give a filled-in example in the format instruction. The model copies placeholder words verbatim.
- Do not write `<img="…">` in a pattern: image directives are processed before the regexes run.

Example of a format instruction:

```text
Any letter or note found in the inn is written as a single line `[LETTER|sender|content]`, for example `[LETTER|Zhou Yuan|I will wait for you by the well on the back hill.]`. On turns with no letter, output no such line. The content must not contain `|` or `]`.
```

### Display regex (slot `regex`)

```json
{"id": 0, "slot": "regex", "name": "Letter", "enabled": true, "sort": 10, "flags": "g", "css": "",
 "pattern": "\\[LETTER\\|([^\\]|\\n]{1,40})\\|([^\\]|\\n]{1,400})\\]",
 "html": "<figure class=\"inn-letter\"><figcaption>From $1</figcaption><p>$2</p></figure>"}
```

- **Syntax**: JS regex. `pattern` is at most 8 KB. `flags` is drawn from `gimsuy`; when absent, `g` is used.
- **Replacement string**: JS syntax (`$1`, `$&`). `$n` means a line break. Display macros are supported (section 5).
- **Do not write nested quantifiers**: a template in which a group ending in a quantifier is followed by another `+`, `*` or `{m,n}` is skipped. Use a bounded character class instead, such as `[\s\S]{0,3000}?`.
- **Write bounded patterns**: a template that runs too slowly is turned off for the rest of the session.
- Templates in the same slot run in ascending `sort` order. Display regexes run after Lua `editDisplay`.

### Prompt regex (slot `regex_prompt`)

Rewrites narration messages before the history is sent to the model. The typical use is to compress protocol blocks in the history into one sentence, so the model does not imitate them and they do not take up context.

```json
{"id": 0, "slot": "regex_prompt", "name": "Letters in history become one sentence", "enabled": true, "sort": 20, "flags": "g", "css": "",
 "pattern": "\\[LETTER\\|([^\\]|\\n]{1,40})\\|([^\\]|\\n]{1,400})\\]", "html": "(A letter from $1: $2)"}
```

- RE2 syntax: lookaround and backreferences are not supported.
- The pattern and the replacement string must not contain `{{…}}`. Of the flags only `i`, `m` and `s` take effect, and they must not carry `<…>` markers. The replacement string must not start with `@@`.
- A template that breaks any of the rules above is **silently skipped**, with no error. pack.py checks for this.

## 4. HTML and CSS

HTML output by display regexes and Lua `editDisplay` goes through an allowlist sanitizer, and the styles of each component are isolated from the others.

| Category | Contents |
|-|-|
| Allowed tags | `div span p b i em strong small u s br hr img button details summary ul ol li table thead tbody tr td th h1–h6 blockquote code pre sub sup mark ruby rt rp input label form select option optgroup textarea audio aside header footer section article nav main figure figcaption center` |
| Allowed attributes | `class alt title src tabindex open type colspan rowspan id for name checked value style`, `data-*`, `risu-trigger`, `risu-btn`, `risu-id`; for forms, `risu-form placeholder maxlength min max step required selected rows label`; for `<audio>`, `controls loop` |
| Inline SVG | `svg g path circle ellipse rect line polyline polygon text tspan defs linearGradient radialGradient stop clipPath mask` |
| Not allowed | Scripts, embedded pages, links, external resources, event attributes (`on*`), externally hosted images |

- **Components**: a top-level element counts as a component when it is a block-level tag or has a `class`. Adjacent components are merged into one, and `id` and `for` are only valid within the same component. All other inline markup is flattened to plain text.
- **Interaction**: `risu-btn="key"` calls Lua `onButtonClick`; `<form risu-form="key">` calls `onFormSubmit`; `risu-trigger="function name"` calls a Lua global function; dragging `risu-drag="a"` onto `risu-drop="b"` (or clicking one and then the other) calls `onDrop`; checkboxes and radios can act as pure-CSS toggles. The value of `risu-btn` must not contain a colon.
- **Forms**: text, number, date, time, hidden and search inputs, `<select>`, `<textarea>` and submit buttons are available. At most 50 fields, each value at most 2,000 characters. Submitted values are all strings: a `<select>` gives the `value` of the selected option, an unchecked checkbox does not appear, and a field name that occurs more than once gives an array of strings.
- **Images**: only the story's own assets can be referenced. Write `{{raw::key}}` (the URL) or `{{asset::key}}` (an image element).
- **Large UI that should be drawn only once**: the play page is one conversation log, and the components in every message stay on screen. Wrap UI such as a status bar or a terminal in `{{#if {{equal::{{chat_index}}::{{lastmessageid}}}}}}…{{/if}}` so it renders only in the latest message.

CSS (the `css` of slot `style`, shared by all components in the narration; the rules layer's `hud` / `panel` use their own `css`, and the two sides do not affect each other):

- A `style` template must not contain `url()` or `@import`. When you need a background image, write `url({{raw::key}})` in the `style` attribute of an element output by a display regex or Lua.
- There are no font assets; use a system font stack.
- `vh`, `vw` and `@media` are computed against the play area, not the browser window; `position: fixed` is positioned relative to the play area.
- Components do not inherit the page's colors. The site has a dark appearance (base color `#0a0a0c`), so a component must set both `color` and `background`.
- Design components for a minimum width of 320 px and do not set fixed widths. A component appears at three widths: desktop main text, desktop sidebar and mobile.

## 5. Macros

### Server macros

Evaluated in prompt fields, opening text and entry content. Macro names ignore case and underscores.

| Macro | Result |
|-|-|
| `{{user}}`, `{{char}}` | The player character's name, the story title. |
| `{{getvar::x}}` | A card variable (the default value overlaid with the values Lua has written in this run). The variable name must appear in the story's text for a Lua-written value to be read. |
| `{{equal::a::b}}`, `{{not_equal::a::b}}`, `{{not::x}}`, `{{and::…}}`, `{{or::…}}` | `1` or `0`. |
| `{{#if …}}…{{:else}}…{{/if}}` | Conditional block. |
| `{{#when::a::is::b}}…{{/when}}` | Conditional block. Operators: `is` `isnot` `and` `or` `>` `<` `>=` `<=`. |
| `{{original}}` | Only valid in `system_prompt`: replaced with the platform's default narration rules. |

- There are no usable random or dice macros: use the rules layer for dice and random events.
- Any other macro evaluates to an empty string.

**Toggling an entry with a variable**: make the entry always-on, wrap its content in a server macro, and have Lua write the toggle variable as `0` or `1`.

```text
{{#if {{getvar::ch2_open}}}}The setting for chapter two…{{/if}}
```

An entry that evaluates to empty is not injected and does not use up budget. The toggle variable must have a default value in `story.default_vars`; otherwise the entry is injected every turn.

### Display macros

Evaluated in the replacement strings of display regexes, in message text, and in Lua's `cbs()`.

| Macro | Result |
|-|-|
| `getvar` | A card variable. When unset, it is the string `null`. |
| `equal` `notequal` `greater` `greaterequal` `less` `lessequal` `not` `and` `or` | `1` or `0`. |
| `{{? expression}}` | The four arithmetic operations, `%`, `^`, parentheses, comparisons. |
| `#if`, `#when` | Conditional blocks. A branch that does not hold is not evaluated. |
| `#each array as v` … `{{slot::v}}` … `/each` | Repeats the block body once per element. |
| `user`, `char`, `persona` | The player character's name, the story name, the player's persona. |
| `chat_index`, `lastmessageid`, `isfirstmsg` | The message index (the opening is -1), the index of the latest message, whether this is the opening. |
| `raw::key`, `asset::key` | The asset URL, an image element. |
| `audio::key` | A player with a play button. It plays only when the player clicks. |
| `button::text::function` | A button that calls a Lua function when clicked. |
| `contains` `startswith` `endswith` `lower` `upper` `trim` `length` `replace` | Strings. |
| `array` `split` `join` `arraylength` `arrayelement` `range` | Arrays are JSON strings; indexes start at 0. |
| `min` `max` `sum` `average` `floor` `ceil` `round` `abs` | Numbers. |
| `random` `pick` `roll` `randint` | Randomness for display only: the same position in the same message gives the same result on every render, no variable is written, and the model cannot see it. |

check.mjs evaluates only the most common of these (variables, comparisons, conditional blocks, assets). For the rest it prints a "not evaluated offline" note; confirm them in a test play.

## 6. State, images and music

### State

Every turn the platform extracts state from the narration according to `story.state_schema`. There is no need to make the model output a state block in the narration text.

| Default field | Type | Display |
|-|-|-|
| `date` | string | Shown |
| `time_of_day` | enum: `dawn` `morning` `day` `evening` `golden` `night` | Shown |
| `weather` | enum: `clear` `cloudy` `rain` `snow` `fog` | Shown |
| `location` | string | Shown |
| `present_cast` | string[] | Shown as the characters present |
| `suggestions` | `{title, content}`[], at most 3 | Shown as action suggestions. Maintained by the platform. |
| `inventory` | `{owner, items[]}`[] | Added automatically when the story material mentions an inventory (the word "inventory", 物品栏 / 背包, 持ち物 / 所持品, 소지품 / 인벤토리). To be sure, declare it in your own schema. |
| `bgm` | enum: track asset names | Added automatically when the story has music. |
| `notes` | string | Seen only by the narrator model |

- Writing a `state_schema` replaces the default schema as a whole. It supports `type`, `enum`, `properties`, `items`, `additionalProperties` and `description` (written for the model that extracts the state).
- Custom fields are seen only by the narrator model; the player app does not show them. To show numbers, use the rules layer.
- Undeclared keys are dropped; a value of the wrong type keeps the previous turn's value; the state must not exceed 16 KB in total.

### Images

- In the narration: `<img="key">` on a line of its own, inserted by the narrator model from the "available images" list, at most 2 per turn.
- The "available images" list holds at most 150 images. The `icon` and `cover` types are not put in the list. Mark images used only by the UI as `icon`; otherwise the model inserts them again and again.
- Video assets are handled as `cg` and play muted in a loop.

### Background music

- Audio assets (mp3, m4a, ogg, wav) are always imported as the `bgm` type.
- Every turn the platform picks one of the tracks. The player app loops it and cross-fades when the track changes.
- Describe the scenes each track suits in `state_schema.properties.bgm.description`. Put the first track of an opening in `initial_state.bgm`.

## 7. Limits at a glance

| Item | Limit |
|-|-|
| Openings | 24 |
| Templates | 200; pattern 8 KB; Lua source 1 MB |
| Rules layer | 256 KB; 200 variables; strings 2,000 characters; lists 200 items |
| State | 16 KB |
| Entries | 64 each of keywords, secondary keywords and aliases |
| Preset identities | 5 |
| Character images | 5 per character; available images list 150 |
| Card variables | 2,000, 1 MB in total |
| Player input per turn | 4,000 characters |
| Per author | 50 stories, one import task at a time |

For Lua quotas see `lua-guide.md` sections 4 and 5.

## 8. Common failures

| Symptom | Cause | Fix |
|-|-|-|
| The import succeeds, but the templates, rules and Lua are all gone and default templates have appeared | `format` is not 1, or one value in the extension block has the wrong type | After importing, first check whether the report has `personax: true`; pack.py checks for this |
| The import fails with an error starting with `extensions.personax rules:` | An error in the rules layer, including unrecognized keys | Fix it according to the error message |
| The import fails with `unknown slot` | An unsupported slot was used | Use only the six in `card-format.md` section 6 |
| A template has no effect | `enabled` is not set to `true`; `regex_prompt` uses syntax RE2 does not support | See section 3 |
| A default variable has no effect | It is not in `story.default_vars`, or its value is not a string | Write `"0"`, not `0` |
| `[XXX\|…]` shows on the page | The marker has no consumer, or full-width punctuation (e.g. ［ ｜ ］) was used | See "Protocol mode" |
| Half a marker shows during streaming | The pattern does not start with a fixed literal, or the `i` flag was used | Rewrite the start of the pattern |
| An image is gone | It did not pass moderation review, or an external URL was used | Check the import report; embed the images |
| An entry is injected every turn | The toggle variable has no default value | Write `"0"` in `default_vars` |
