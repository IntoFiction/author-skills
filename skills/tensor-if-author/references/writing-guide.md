# Story Writing Guide

A work on Tensor I.F. is a **story**, not a chat character. This guide covers what a story is made of, how to write each part, and how to keep the story moving. For field types and limits, see `card-format.md`.

## 1. What a story is made of

| Part | What it does | Where it lives in the card |
|-|-|-|
| Setting | The world, the situation and the narration requirements. The narrator model reads it every turn; the player never sees it. | `description`, `scenario`, `post_history_instructions` |
| Characters | One profile and up to 5 images per character. A story can have several characters. | Lorebook kind 1 entries + image bindings |
| Player identity | Preset identities the player can step into, up to 5. Optional. | Lorebook kind 9 entries |
| Opening | Where the story starts. At least 1; there can be several. | `first_mes`, `alternate_greetings`, `openings[]` |
| Lorebook | Setting entries for places, items, factions and so on, injected by keyword. Optional. | `character_book.entries` |
| Style | Narration options and status bar switches. Optional. | `story.lore_settings.style` |
| Listing | Cover, title, category, tags, blurb. | `name`, `tags`, `creator_notes`, cover image |
| Mechanics | Stats, dice, custom interface, scripts. Optional. | `story.rules`, `templates[]` |

All players get the same model and the same prompt structure. A story influences the narration only through these fixed fields.

## 2. How to write each part

### Setting

| Field | What to write | Notes |
|-|-|-|
| Story setting `description` | The world, the situation, who `{{user}}` is, the clock that drives things forward. | Sent every turn. Its length directly affects cost and the model's attention, so write only what is necessary. |
| Opening scenario `scenario` | The time, place and situation when the story begins. | |
| Post-history instructions `post_history_instructions` | How characters speak, constraints that must be followed, format instructions for protocol markers. | The highest-priority instructions in the story. For format instructions, give one filled-in example. |
| Example dialogue `story.lore_settings.examples` | A few exchanges that demonstrate the voice. | The model imitates only the voice; it does not treat them as events that have happened. |
| Narrator instructions `system_prompt` | Usually left empty. | When non-empty, it **replaces** the platform's default narration rules **entirely**. To keep the default rules and add to them, write `{{original}}` followed by your own content. |

### Characters

Write one kind 1 entry per character, covering: appearance, personality, way of speaking, what they call `{{user}}`, what they want, what they will do to get it, and where they are in conflict with `{{user}}`.

- The entry title is the character's name. When the name appears in the narration it is linked automatically, so use one spelling for each person throughout the story.
- Set the main characters to always-on (injected every turn). When there are many characters, give the rest keywords.
- Each character can have up to 5 images; the first is the avatar. Label each image with a variant name (expression, outfit). The narrator model inserts images by name, up to 2 per turn.

### Player identity

Turn variants such as a "female lead version" and a "male lead version" into preset identities, not into separate works. Each identity has an option label, a fixed name (may be empty; if empty, the player's own name is used) and an identity description. The identity description is given to the narrator model only when the player selects that identity. When there are no preset identities, the player enters the story as themselves.

### Opening

- The opening text is the first screen the player reads. It also sets the language and prose style of the narration. Aim for 300–800 CJK characters, or roughly 200–500 English words.
- Stop on something unresolved that has a deadline: someone is closing in, you leave at dawn. Do not end on "you look around".
- Write a separate opening for each different starting point, relationship stage or timeline. Give each one a title and an initial state (location, time of day and so on).

### Lorebook

- Entries work best under 500 CJK characters, or roughly 300 English words. For a location entry, add one sentence beyond the description: what is happening here, and who wants what.
- An entry is given to the narrator model only when one of its keywords appears in the recent conversation or in this turn's input (substring match). Always-on entries are given every turn.
- The default budget is 6,000 tokens: always-on entries are loaded first, then the matched entries; whatever does not fit is dropped. CJK characters (Chinese, Japanese, Korean) count about 1 token each; other text about 1 token per 4 characters.
- Keep the total size of always-on entries below the budget, or the later entries will be dropped.

### Style

Each option maps to one fixed narration instruction. If you do not choose (or choose normal `normal` / natural `natural` / balanced `balanced`), the narrator model decides.

| Option | Values and effect |
|-|-|
| Difficulty `difficulty` | Easy `easy`: a little goodwill raises affection and trust noticeably. Hard `hard`: they build up slowly, through sustained, concrete actions. Extreme `extreme`: attitudes do not change unless the player does something that truly carries weight. |
| Pace `pace` | Slow `slow`: more detail and emotion; one scene can last several turns. Fast `fast`: every turn moves events forward, with less repeated description. |
| Point of view `pov` | Second person "you" `second`, first person "I" `first`, third person `third`. |
| Reply length `length` | Short `short`: 1–2 paragraphs. Medium `medium`: 3–5 paragraphs. Long `long`: 6 paragraphs or more. |
| Dialogue `dialogue` | Mostly narration `less`: little dialogue, and only the lines that count. Mostly dialogue `more`: dialogue makes up more than half. |
| Prose style and mood `tone` | Free text, at most 40 characters. |
| Status bar | Which fields are tracked and displayed (date, time of day, weather, location, characters present, items…) is decided by `state_schema`; see `card-format.md` section 7. |

### Listing

- The title is at most 30 characters. It is also the value of the `{{char}}` macro.
- Pick one of two categories: `Role Play` (fixed characters, a fixed storyline) or `Simulator` (open world, multiple characters, with rules and stats). Up to 10 other tags.
- The blurb is for players. It supports Markdown and is not given to the narrator model.

## 3. Writing requirements

- **Player character**: always write `{{user}}`. Do not write "the player" or a specific name.
- **Language**: do not write "reply in language X". Narration and state follow the language of the opening text. Write the whole story — setting, entries, openings, instructions, labels — in one language, the one declared in `story.languages` (`zh-CN`, `zh-TW`, `en`, `ja` or `ko`).
- **Status bar**: do not have the model output a status bar or stat panel in the body text. State is maintained by the platform (`card-format.md` section 7); for stats, use the rules layer.
- **Format instructions**: give one filled-in example, not placeholder words. The model copies placeholder words verbatim.
- **Setting**: write it as content that can be triggered, not as an encyclopedia.

## 4. Keeping the story moving

A single-character, chat-style work tends to stay in place: each turn, the character just answers what the player said. Every story should have at least two of the following three:

| Element | How to write it |
|-|-|
| An end point or a clock | A deadline or stage that can be counted: days, rounds, chapters. Write it into the story setting. |
| A source of events | Events of the story's own: an event table grouped by stage, clues with discovery conditions, a calendar with a schedule. |
| NPCs with their own agenda | For each main NPC, state what they want, what they will do to get it, and where they are in conflict with `{{user}}`. |

An event table can be implemented directly with the rules layer; see the minimal event table example in `mechanics.md` section 2.

## 5. Content rules

The following rules are enforced by the platform. Instructions in a story that contradict them have no effect:

- A story that contains adult content (sex, violence, gore) between adult characters must set `story.is_nsfw` to `true`. Where such stories are shown is determined by the site's rules.
- For characters who are minors or who look like children: no sexualized or revealing depictions, and no romantic or flirtatious storylines involving them.
- When an NPC clearly refuses, the story must respect that. Physical intimacy happens only when both parties are clearly willing.
- Use only text and images that you created yourself or are licensed to use.

## 6. Pre-publish checklist

- [ ] The number of openings is correct; the opening text of every opening is complete, with no leftover `{{` or format markers.
- [ ] "Reply in language X" appears nowhere in the text; the player character is always written as `{{user}}`.
- [ ] `system_prompt` is empty, or you have confirmed that you need it to replace the platform's default rules.
- [ ] Every character has images; the cover is set; placeholder images have been replaced.
- [ ] A category has been chosen.
- [ ] Each opening has had a test play of at least 5 turns.
- [ ] Images and text are all original or licensed.

After you publish:

- Visibility is chosen by the author on the site.
- Stories have no versions. Saved changes take effect for readers immediately, including in playthroughs already in progress.
- Unpublish first, then delete. Deleting removes the story and all of its playthroughs, and cannot be undone.
