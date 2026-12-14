-- The Fog Harbour Telegraph: clue board. Shows the common patterns from lua-guide.md.
--   [CLUE|name|note] lines in the narration -> onOutput files them on the clue board (re-entrant);
--     a display regex draws each one as a small card, and a regex_prompt squeezes it to one phrase in the history
--   The clue board is drawn under the newest page: risu-btn buttons (expand, deduce, report)
--   The card offers its own action suggestions (px_suggestions)
--   editRequest tells the narrator model about the clues and the current theory
--   With 3 clues or more the lorebook entry "The Truth About the Wreck" opens
--     (its content is wrapped in {{#if {{getvar::truth_open}}}})
--   The deduce button calls the model (async + simpleLLM)

local MAX_CLUES = 12
local CLUE_LINE = '%[CLUE|([^|%]\n]+)|([^%]\n]*)%]'

-- Helpers -------------------------------------------------------------

local function esc(s)
  return (tostring(s):gsub('&', '&amp;'):gsub('<', '&lt;'):gsub('>', '&gt;'):gsub('"', '&quot;'))
end

-- Truncate by character (string.sub counts bytes and would split a multi-byte character)
local function cut(s, n)
  if utf8.len(s) == nil or utf8.len(s) <= n then return s end
  return s:sub(1, utf8.offset(s, n + 1) - 1) .. '…'
end

local function clues(id)
  local list = getState(id, 'clues')
  return type(list) == 'table' and list or {}
end

local function has(list, name)
  for _, c in ipairs(list) do if c.name == name then return true end end
  return false
end

-- State ---------------------------------------------------------------

-- Collect clues from one narration. onOutput runs again when the page is refreshed, so each narration
-- is handled only once (remembered as "message count + length"), and names are de-duplicated on top of that.
-- De-duplicating by name alone is not enough: once the list is full, an old clue that was pushed out
-- would be taken for a new one on the re-run and collected again.
local function collect(id, text)
  local list, added = clues(id), false
  if not setChatVarChanged(id, 'clue_seen', getChatLength(id) .. ':' .. #text) then return list end
  for name, note in text:gmatch(CLUE_LINE) do
    name = cut(name, 30) -- limits in characters; the card's regexes allow twice as many
    if not has(list, name) then
      list[#list + 1] = { name = name, note = cut(note, 100) }
      added = true
    end
  end
  while #list > MAX_CLUES do table.remove(list, 1) end -- any record that grows needs a cap
  if added then setState(id, 'clues', list) end
  -- World-book switch: the variable holds "0" / "1"; its default lives in default_vars
  setChatVar(id, 'truth_open', #list >= 3 and '1' or '0')
  return list
end

-- Suggestions: one for each clue not yet examined, 3 at most; with no clues at all, the three opening leads.
local function suggest(id, list)
  local out = {}
  for i = #list, 1, -1 do
    local c = list[i]
    if #out < 3 and getChatVar(id, 'seen_' .. c.name) ~= '1' then
      out[#out + 1] = { title = 'Examine "' .. c.name .. '"', content = 'I take a closer look at "' .. c.name .. '" (' .. c.note .. ').' }
    end
  end
  if #list == 0 then
    out = {
      { title = 'Copy the telegram again', content = 'I copy the telegram out again and check every group against the codebook.' },
      { title = 'Ask the porter', content = 'I go downstairs and ask Old Wei, the porter, who came by tonight.' },
      { title = 'Check the shipping log', content = 'I open the shipping log the Harbour Bureau sent over and look for the Petrel.' },
    }
  end
  setState(id, 'px_suggestions', out)
end

function onOutput(id)
  local list = collect(id, getCharacterLastMessage(id))
  suggest(id, list)
end

-- When the player sends: a clue named in the input counts as examined (and drops out of the suggestions).
function onInput(id)
  local input = getUserLastMessage(id)
  for _, c in ipairs(clues(id)) do
    if input:find(c.name, 1, true) then setChatVar(id, 'seen_' .. c.name, '1') end
  end
end

-- Interaction ---------------------------------------------------------

onButtonClick = async(function(id, key)
  if key == 'board' then
    setChatVar(id, 'board_open', getChatVar(id, 'board_open') == '1' and '0' or '1')
  elseif key == 'report' then
    -- Choice button: put the text in the input box and let the player press send
    addChat(id, 'user', 'I gather up the clues I have sorted and knock on the duty chief\'s door.')
  elseif key == 'deduce' then
    local list = clues(id)
    if #list < 2 then alertError(id, 'Too few clues to deduce anything yet.') return end
    local lines = {}
    for _, c in ipairs(list) do lines[#lines + 1] = c.name .. ': ' .. c.note end
    local r = simpleLLM(id, 'You are a careful detective\'s assistant. From the clues below, state the most likely inference in one sentence (100 characters or fewer). Do not invent any name that is not in the clues.\n' .. table.concat(lines, '\n'))
    if not r.success then alertError(id, 'The deduction came to nothing. Try again in a moment.') return end
    setChatVar(id, 'deduction', cut(r.result, 160))
    alertNormal(id, 'The theory is noted on the clue board.')
  end
end)

-- Display -------------------------------------------------------------

local function board(id)
  local list = clues(id)
  local out = { '<section class="fog-board"><div class="fog-bar">',
    '<button risu-btn="board">Clue board (' .. #list .. ')</button>',
    '<button risu-btn="deduce">Deduce</button><button risu-btn="report">Report in</button></div>' }
  if getChatVar(id, 'board_open') == '1' then
    out[#out + 1] = '<ul>'
    for _, c in ipairs(list) do out[#out + 1] = '<li><b>' .. esc(c.name) .. '</b> ' .. esc(c.note) .. '</li>' end
    if #list == 0 then out[#out + 1] = '<li>No clues yet.</li>' end
    out[#out + 1] = '</ul>'
    local d = getChatVar(id, 'deduction')
    if d ~= 'null' and d ~= '' then out[#out + 1] = '<p class="fog-deduce">Theory: ' .. esc(d) .. '</p>' end
  end
  out[#out + 1] = '</section>'
  return table.concat(out)
end

listenEdit('editDisplay', function(id, text, meta)
  -- Clue lines are drawn as small cards by the display regex "Clue card" (regexes run after editDisplay,
  -- so a half-written tag stays hidden while the reply is streaming)
  -- The clue board is drawn on the newest page only
  if meta.index ~= getChatLength(id) - 1 then return text end
  return text .. '\n' .. board(id)
end)

-- Telling the narrator model ------------------------------------------

listenEdit('editRequest', function(id, messages)
  local list = clues(id)
  if #list == 0 then return messages end
  local names = {}
  for _, c in ipairs(list) do names[#names + 1] = c.name end
  local who = getPersonaName(id)
  local note = 'Clues ' .. who .. ' already holds: ' .. table.concat(names, '; ') .. '. Do not hand out these clues again.'
  local d = getChatVar(id, 'deduction')
  if d ~= 'null' and d ~= '' then note = note .. '\n' .. who .. '\'s current theory (not necessarily right): ' .. d end
  messages[#messages + 1] = { role = 'system', content = note }
  return messages
end)
