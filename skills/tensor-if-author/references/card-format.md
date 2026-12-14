# Card field reference

Every field of `card.json`: type, whether it is required, where it goes, and its limits. Write cards in the **platform format** (`data.extensions.personax.format = 1`); every new card uses it.

- Validation: `python3 scripts/pack.py <project directory> --check`. Fields marked ⚠ below are the ones that "raise no error when written wrong and fail silently"; pack.py checks all of them.

## 1. Files and the project directory

A charx is a zip. A path inside the zip = the asset uri without `embeded://`. The project directory of this skill lays files out the same way, and pack.py packs them as they are:

```text
my-story/
  card.json                     required, chara_card_v3
  main.lua                      Lua source; the template says "file": "main.lua", and it is inlined into html when packing
  assets/icon/image/cover.webp  image; the uri is embeded://assets/icon/image/cover.webp
  assets/other/image/lin_default.webp
  assets/other/audio/rain.m4a   music (always bgm after import)
  samples/*.txt                 optional: simulated narration, used by check.mjs to check the display layer
  tests/*.json                  optional: Lua interaction tests, see lua-guide.md section 7
```

- The uri is spelled `embeded://` (the historical spelling of the card format); `embedded://` is also accepted. Images and music are both embedded in the charx; no external links are needed.
- Recommended for images: longest side ≤ 1280 px, webp.
- Asset keys and file names use lowercase English letters, digits and underscores. Give them neutral, descriptive names. Images go through moderation review; rejected ones are listed under `rejected_assets` in the import report.

## 2. Top level of `card.json`

```json
{"spec": "chara_card_v3", "spec_version": "3.0", "data": { … }}
```

| Field | Type | Required | Notes |
|-|-|-|-|
| `spec` | string | Yes | Always `chara_card_v3` |
| `spec_version` | string | No | `3.0` |
| `data` | object | Yes | See section 3 |

## 3. `data.*` standard fields

"Sent to the model" = the narrator model sees it every turn.

| Field | Type | Required | Purpose | Notes |
|-|-|-|-|-|
| `name` | string | Yes | Title; macro `{{char}}`, Lua `getName` | ≤ 30 characters |
| `description` | string | Yes | Story setting, sent to the model | The world, the situation, who `{{user}}` is. Supports server-side macros |
| `scenario` | string | No | Opening scene, sent to the model | The time, place and situation where the story starts |
| `personality` | string | No | Personality, sent to the model | In a multi-character story, write it in each character's entry and leave this empty |
| `first_mes` | string | Yes | Opening text of the 1st opening | The first screen the player reads. It sets the language and style of the narration. 300–800 characters |
| `alternate_greetings` | string[] | No | The 2nd opening onward | At most 24 openings in total; the rest are dropped |
| `mes_example` | string | No | — | ⚠ **Ignored** in the platform format. Put example dialogue in `story.lore_settings.examples` |
| `system_prompt` | string | No | Narrator instructions | ⚠ **When non-empty, it replaces the platform's default narration rules entirely**. To keep the default rules, write `{{original}}` and then append. Usually left empty |
| `post_history_instructions` | string | No | Post-history instructions, sent to the model | The story instructions with the highest priority: protocol format description, manner of speaking, hard constraints |
| `creator_notes` | string | No | Synopsis on the story page | Shown to players, supports Markdown, **not sent to the model** |
| `tags` | string[] | Yes | Category and tags | Must contain one of `Role Play` (fixed characters, fixed storyline) or `Simulator` (open world, multiple characters, with rules and numeric values), spelled exactly; other tags ≤ 10 |
| `creator` | string | No | Author credit | May be omitted |
| `character_book` | object | No | Lorebook | See section 5 |
| `assets` | object[] | No | Images, music | `{"type", "uri", "name", "ext"}`. `type` is `icon` (cover and other interface images) or `x-risu-asset` (everything else). The platform only looks at `key` and `kind` in `extensions.personax.assets`; the `name` here has no effect |
| `extensions.personax` | object | Yes | Platform data | See section 4 |
| `nickname` `group_only_greetings` `character_version` `source` and other extensions | — | No | Ignored | Put default variables in `story.default_vars` |

## 4. `data.extensions.personax`

⚠ **Types must match strictly**. If any type anywhere in the block is wrong (a `default_vars` value written as a number, a template `id` written as a string, `enabled` written as 1), the whole block is treated as absent, the card is imported in the standard format, and the templates, rules and Lua are all gone, **with no error**. After importing, first check that the report has `personax: true`.

```json
{
  "format": 1,
  "story": { },
  "openings": [ ],
  "assets": {"embeded://assets/icon/image/cover.webp": {"key": "cover", "kind": "cover"}},
  "cover": "cover",
  "bindings": [ ],
  "links": [ ],
  "templates": [ ]
}
```

| Field | Type | Required | Notes |
|-|-|-|-|
| `format` | int | Yes | Always the number `1` |
| `story` | object | Yes | 4.1 |
| `openings` | object[] | Yes | 4.2, matched by index to `first_mes`, `alternate_greetings[0]`… |
| `assets` | {uri: object} | No | 4.3, key = `data.assets[].uri` |
| `cover` | string | No | Asset key of the cover image |
| `bindings` | object[] | No | 4.4 images bound to entries |
| `links` | object[] | No | 4.4 relations between entries |
| `templates` | object[] | No | Section 6 |

### 4.1 `story`

| Field | Type | Default | Notes |
|-|-|-|-|
| `languages` | string[] | — | **Required**. BCP-47. The platform's language tags are `zh-CN`, `zh-TW`, `en`, `ja`, `ko`; write one, e.g. `["en"]`. The platform format does not auto-detect it, and it cannot be changed after import |
| `kind` | int | Regular story | Only `3` is recognized: visual novel (section 9). Cannot be changed after import |
| `entry_visibility` | int 0 / 1 | 0 | How much of each entry the player can see: 0 title and aliases only, 1 full text. ⚠ At 0, the content Lua `getLoreBooks` reads is an empty string |
| `is_nsfw` | bool | false | Must be `true` when the story contains adult content between adult characters |
| `lore_settings` | object | See below | Lorebook settings and style options |
| `state_schema` | object | Platform default | Section 7. When present, it **replaces** the default schema **entirely** |
| `rules` | object | None | Rules layer, section 8. A JSON object, not a string |
| `default_vars` | {string: string} | `{}` | Initial values of card variables. ⚠ **Values must be strings**: write `"0"`, not `0` |

`lore_settings`:

| Field | Type | Default | Notes |
|-|-|-|-|
| `scan_depth` | int | 0 | How many of the most recent history messages are scanned for keywords; 0 = the whole history window the platform keeps |
| `token_budget` | int | 6000 | Lorebook injection budget. Values ≤ 0 are treated as 6000 |
| `recursive` | bool | false | The content of selected entries is scanned one more round |
| `full_word_match` | bool | false | Whole-word matching; only takes effect for pure-ASCII keywords |
| `style` | object | None | Style options; each one maps to one fixed narration instruction. `difficulty`: `easy` `normal` `hard` `extreme`; `pace`: `slow` `natural` `fast`; `pov`: `second` `first` `third`; `length`: `short` `medium` `long`; `dialogue`: `less` `balanced` `more`; `tone`: free text ≤ 40 characters. `normal`, `natural` and `balanced` are the same as omitting the option: no instruction is added. An unrecognized value is rejected. Which fields the status bar shows is decided by `state_schema` (section 7), not here |
| `examples` | string | None | Example dialogue; the model imitates only the voice. The platform format reads only this field; `data.mes_example` is not read |

### 4.2 `openings[]`

| Field | Type | Notes |
|-|-|-|
| `title` | string | Opening title, shown when the player picks an opening |
| `image_asset_key` | string | Asset key of the opening image. The image's kind is `opening` or `icon` |
| `initial_state` | object | Initial state values. Keys must conform to `state_schema`, e.g. `{"location": "Common room", "time_of_day": "night"}`. With bgm, `{"bgm": "track key"}` sets the first track |

The number of items should equal `1 + len(alternate_greetings)`. An opening left out here takes the first line of its opening text as its title.

### 4.3 `assets["<uri>"]`

| Field | Type | Notes |
|-|-|-|
| `key` | string | Resource name, unique within the story. `<img="key">` in narration and the macro `{{raw::key}}` both use it. Lowercase English letters, digits, underscores |
| `kind` | string | See the table below; any other value is treated as `other` |
| `variant` | string | Variant name: `default` `smile` `angry`…; in a visual novel it is the expression name |

| kind | In the "available images" list | Purpose |
|-|-|-|
| `cover` `icon` | No | Cover, interface-only images (any image that Lua / regex references with `{{raw::key}}` must be `icon`, otherwise the model inserts it again and again) |
| `portrait` | Yes (grouped by character when bound to a character) | Portrait |
| `background` | Yes | Scene |
| `item` `cg` `opening` | Yes | Item, CG, opening image |
| `other` | Yes | Other |
| `bgm` | No | Audio files are always bgm on import |

The list holds at most 150 images. The narrator model inserts at most 2 images per turn.

### 4.4 `bindings[]` and `links[]`

| Field | Type | Notes |
|-|-|-|
| `bindings[].asset` | string | asset key |
| `bindings[].entry` | string | The entry's `extensions.personax.ref` |
| `bindings[].default` | bool | Main image (used for the entry card and the avatar) |
| `links[].from` / `to` | string | Entry ref |
| `links[].relation` | string | ≤ 64 characters, e.g. "knows the truth"; empty = a mention only |

Items that point to a key / ref that does not exist are skipped with no error (pack.py reports them). Each character entry has at most 5 images; the first is the avatar.

## 5. Lorebook `data.character_book`

| Field | Type | Notes |
|-|-|-|
| `scan_depth` `token_budget` `recursive_scanning` | | In the platform format, `story.lore_settings` takes precedence |
| `entries[]` | object[] | Entries |

Entry:

| Field | Type | Notes |
|-|-|-|
| `name` | string | Entry title (when empty, `comment` is used). A title that appears in narration is linked automatically; Lua `getLoreBooks` looks entries up by **exact** title match |
| `content` | string | Content, supports server-side macros. An entry whose content evaluates to empty is not injected (use `{{#if {{getvar::x}}}}…{{/if}}` to switch it by a variable). Works best at 500 characters or fewer per entry |
| `keys` | string[] | Keywords, substring match, ≤ 64 |
| `secondary_keys` + `selective` | string[] + bool | With `selective: true`, any one secondary keyword must also match; with no secondary keywords the entry never matches |
| `constant` | bool | Always-on: injected every turn. The always-on total must be smaller than the budget |
| `enabled` | bool | Disabled entries are not injected |
| `insertion_order` | int | Within a group, loaded into the budget in ascending order |
| `use_regex` / `case_sensitive` | bool | Keywords as regex (RE2 syntax, ≤ 1024 characters) / case-sensitive |
| `extensions.personax.ref` | string | Unique within the card; bindings / links use it |
| `extensions.personax.kind` | int | 0 other, 1 character, 2 location, 3 item, 4 event, 5 faction, 6 rule, 7 culture, 8 race, 9 preset identity |
| `extensions.personax.aliases` | string[] | Aliases, ≤ 64. For kind 9, `aliases[0]` is the fixed name |
| `id` `position` `priority` `probability`, sticky, cooldown, `@@` decorators | — | Not read; dropped |

**Preset identity (kind 9)**: an identity the player can take on at the opening, at most 5. `name` is the option label (required), `aliases[0]` is the fixed name (`aliases: []` = use the player's own name), `content` is the identity description (handed to the narrator model only when selected; `{{user}}` inside it is replaced with the player's name). The entry needs `enabled: true`. It does not go into the lorebook; `keys` and `constant` have no effect on it. One `icon` image can be bound to it as the avatar. With no preset identity, the player enters the story as themselves.

## 6. Templates `templates[]`

```json
{"id": 0, "slot": "regex", "name": "Letter", "enabled": true, "html": "…", "css": "", "pattern": "…", "flags": "g", "sort": 10}
```

| Field | Type | Notes |
|-|-|-|
| `id` | int | ⚠ Write the number `0` |
| `slot` | string | See the table below. Any other value makes the import fail (`unknown slot`) |
| `name` | string | ≤ 255 characters |
| `enabled` | bool | ⚠ Must be written explicitly as `true`; when omitted, the template is disabled |
| `html` | string | The HTML of `hud`/`panel`; the replacement string of a regex; Lua source. In the project directory, Lua can be written as `"file": "main.lua"` instead |
| `css` | string | Styles of `hud`/`panel`/`style` |
| `pattern` | string | Regex, 1–8192 bytes |
| `flags` | string | `gimsuy` plus at most 8 `<…>` markers; defaults to `g` when omitted |
| `sort` | int | Executed in ascending order within the same slot |

| slot | Runs in | What it does |
|-|-|-|
| `hud` `panel` | Server | Rules layer interface; a Mustache subset references `{{vars.x}}` |
| `regex` | Browser | Display regex: draws protocol text in the narration as components |
| `regex_prompt` | Server | Rewrites narration messages before the history is sent to the model. RE2 syntax: ⚠ no lookaround / backreferences, no `{{…}}`, no `<…>` markers, otherwise it is skipped silently |
| `style` | Browser | CSS shared by all components. ⚠ Every `url()` is removed; for a background image, write `url({{raw::key}})` in the `style` of an element output by a regex or by Lua |
| `lua` | Browser sandbox | Card script, see `lua-guide.md`. Multiple lua templates are concatenated into one chunk in sort order |

There are only these six slots. A card has at most 200 templates.

## 7. `story.state_schema`

The platform extracts the state from the narration every turn; do not have the model output a state block in the text. When writing a custom schema, start from the default fields and remove or change them as needed:

```json
{"type": "object", "properties": {
  "date": {"type": "string", "description": "Which night it is, e.g. \"Night 1\""},
  "time_of_day": {"type": "string", "enum": ["dawn", "morning", "day", "evening", "golden", "night"]},
  "weather": {"type": "string", "enum": ["clear", "cloudy", "rain", "snow", "fog"]},
  "location": {"type": "string"},
  "present_cast": {"type": "array", "items": {"type": "string"}, "description": "NPCs present, by the full name in the entry title"},
  "notes": {"type": "string"}
}}
```

| Field | Shown |
|-|-|
| `date` `time_of_day` `weather` `location` `present_cast` | The player's page |
| `inventory` (`{owner, items[]}`[]) | The player's page; added automatically when the story material mentions an inventory (the word "inventory", 物品栏 / 背包, 持ち物 / 所持品, 소지품 / 인벤토리). To be sure, declare it in your own schema |
| `bgm` | Added automatically when the story has bgm assets; write the scenes each track suits in `properties.bgm.description` |
| `suggestions` | Action suggestions, maintained by the platform. A Lua card can supply its own (`lua-guide.md` 5.8) |
| `notes` and other custom fields | Seen only by the narrator model; the player cannot see them. For numeric values the player should see, use the rules layer |

Supports `type` `enum` `properties` `items` `additionalProperties` `description`. Undeclared keys are dropped. A value of the wrong type keeps the previous turn's value. If the merged state exceeds 16 KB, the whole turn keeps the previous turn's state.

## 8. `story.rules` (rules layer)

Runs on the server. The model judges "what happened"; the rules compute "what the result is". ⚠ When the rules contain an error, the import of the whole card fails; pack.py checks the structure, while expression syntax itself is checked only at import.

| Key | Fields |
|-|-|
| `vars[]` | `key` (`^[a-z][a-z0-9_]{0,39}$`, cannot be `turn arg args true false nil in not and or matches contains let if else`), `type` (`int` `enum` `string` `bool` `list` `computed`), `label`, `min`/`max` (int, within ±1 billion), `values` (required for enum), `default`, `show` (a subset of `["ui","prompt"]`; omitted = shown in both, `[]` = hidden), `bar` (int with min/max), `expr` (required for computed), `from: "state_model"` (graded field, rated by the platform every turn from the narration: an int with max-min ≤ 20, or an enum; `desc` and `default` are required), `desc` |
| `rules[]` | `{"on": "start"\|"before_turn"\|"after_turn"\|"action:<name>", "if": expression, "do": [operations]}`. Each operation is exactly one kind: `{"set": k, "to": expression}`, `{"add": k, "by": expression}` (int), `{"push"\|"remove": k, "value": expression}` (list), `{"roll": "3d6+2", "into": k}` (1–100 dice, 2–1000 sides; into an int stores the total, into a list stores each die), `{"pick": table name, "into": k, "exclude_recent": 0..50}` |
| `tables` | `{"table name": ["item", {"value": "item", "weight": 2}]}` |
| `actions[]` | `{"name", "mode": "state"\|"turn", "text"}`. `state` only changes variables; it sends no turn and is not billed. `turn` first runs the `action:<name>` rules, then sends one turn with `text` (may contain `{{expression}}`, `{{arg}}`) as the player's input |
| `prompts[]` | `{"if", "at": "system_end"\|"before_user", "once", "text"}`. `once` requires `if`; the text is injected only on the turn where the condition changes from false to true |
| `extract[]` | `{"pattern": regex (RE2 syntax), "set": {"k": "$1"}, "strip": true}`. Extracted from the text after narration; with several matches, the last one is taken |

- Expressions: `== != < <= > >=`, `&& || !`, `+ - * / %`, unary minus, parentheses, ternary `a ? b : c`, `true` / `false`, strings in single quotes. They can read all variables, `turn`, `arg`, `args`; functions `clamp` `rand` `date_add` `weekday`. A `computed` can evaluate to any type.
- `turn`: 0 in `start` rules; 1 in the `before_turn` / `after_turn` of the first turn; in action rules, the number of the turn about to be sent.
- A write to an int variable is clamped to `min`–`max` automatically, with no error. When an enum is written with a value not in `values`, that operation is skipped.
- Rules with the same `on` each run once, in the order written; a later rule (and its `if`) sees the writes of earlier ones. An operation that fails skips only itself.
- Actions with `mode: "turn"`: `text` is filled in **before** the action rules run, so do not reference in `text` a value this action has just computed (such as dice just rolled); tell the model those values through `prompts`. When the `if` of an action rule does not hold, the turn is sent all the same.
- Openings cannot give rules layer variables different initial values: there are only `default` and `on: start` rules, and `start` rules do not know which opening the player picked.
- ⚠ Strings need quotes: `"to": "'search'"`. Written as `"search"`, it is a variable name.
- To use a computed as a condition, write `check_ok == true ? 'a' : 'b'`.
- Limits: JSON 256 KB, 200 variables, 300 nodes per expression, strings 2000 characters, lists 200 items.
- Interface: in `hud` / `panel` templates, `<button data-px-action="name" data-px-arg="…">` and `<form data-px-action="…">` (field names are writable variables). The `px_` prefix is reserved for the platform. The `css` of all `hud` / `panel` templates is merged and mutually visible, but it and the `style` templates, and it and the components in the narration, do not affect each other.
- **Rules layer variables and card variables (Lua, the macro getvar) are two separate namespaces with no connection between them.** A feature lives either entirely in the rules layer or entirely in Lua. The only bridge is the narration itself: the rules layer uses `prompts` to have the model write a marker, and Lua reads it in `onOutput`; there is no path in the other direction.

## 9. Visual novel (`story.kind = 3`)

The narrator model writes one item per line, and the player app draws the latest page as a stage. The format is injected by the platform; **do not write a format description, display regex or Lua in the card**.

| Line | Syntax |
|-|-|
| Scene change | `[BG|background key]` |
| Dialogue line | `[SAY|name|expression|line]` |
| Narration | A plain paragraph |

- Characters: kind 1 entries; `name` (or an alias) is the name in `[SAY|name|…]`.
- Portraits: `kind: "portrait"`, with `variant` as the expression name (one set for the whole card); every one is bound through `bindings` to the character entry, and `default: true` sets the main image.
- Backgrounds: `kind: "background"`; the key is the name in `[BG|key]`, and it can be bound to a location entry.
- The opening text is written with the same three kinds of line.

## 10. What the platform does after import

- The import runs in the background and takes a few minutes. When it finishes, the story is a draft, visible only to you.
- Import report (viewable on the authoring page): `personax: true` means the extension block took effect; `rejected_assets` is the rejected images; `ignored` is the dropped fields.
- Stories have no versions: after publishing, saved changes take effect for readers immediately, including runs in progress. Scripts can only be imported with the card and cannot be edited in the authoring interface: after a change, pack and import again.
- Each author has at most 50 stories, and one import task at a time.
