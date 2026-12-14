-- Notebook drawer: the player jots down clues, and editRequest hands them to the narrator model every turn. A minimal Lua example.
local MAX_NOTES = 20

local function notes(id)
  local list = getState(id, 'notes')
  return type(list) == 'table' and list or {}
end

local function esc(s)
  return (s:gsub('&', '&amp;'):gsub('<', '&lt;'):gsub('>', '&gt;'):gsub('"', '&quot;'))
end

function onFormSubmit(id, key, meta)
  if key ~= 'note_add' then return end
  local form = json.decode(meta)
  local text = form and form.data and form.data.note or ''
  if text == '' then alertError(id, 'Write something first.') return end
  local list = notes(id)
  list[#list + 1] = text
  while #list > MAX_NOTES do table.remove(list, 1) end -- any list that grows needs a cap
  setState(id, 'notes', list)
end

function onButtonClick(id, key)
  if key == 'note_toggle' then
    setChatVar(id, 'note_open', getChatVar(id, 'note_open') == '1' and '0' or '1')
  elseif key == 'note_clear' then
    setState(id, 'notes', json.decode('[]'))
  end
end

-- Draw the notebook only after the newest message; older pages do not repeat it.
listenEdit('editDisplay', function(id, text, meta)
  if meta.index ~= getChatLength(id) - 1 then return text end
  local out = { text, '\n<section class="inn-notebook"><button class="inn-tab" risu-btn="note_toggle">Notebook (' .. #notes(id) .. ')</button>' }
  if getChatVar(id, 'note_open') == '1' then
    out[#out + 1] = '<ul>'
    for _, n in ipairs(notes(id)) do out[#out + 1] = '<li>' .. esc(n) .. '</li>' end
    out[#out + 1] = '</ul><form risu-form="note_add"><input type="text" name="note" maxlength="120" placeholder="Note a clue" required>'
      .. '<button type="submit">Add</button></form><button class="inn-clear" risu-btn="note_clear">Clear</button>'
  end
  out[#out + 1] = '</section>'
  return table.concat(out)
end)

listenEdit('editRequest', function(id, messages)
  local list = notes(id)
  if #list == 0 then return messages end
  messages[#messages + 1] = { role = 'system', content = 'Notes kept by the player character (written by the player, not necessarily true):\n- ' .. table.concat(list, '\n- ') }
  return messages
end)
