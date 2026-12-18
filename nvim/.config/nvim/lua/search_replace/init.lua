-- Public interface: open(opts), toggle(opts), close(). UI state and Spectre's
-- engine details stay private; :Spectre still opens the original panel.
local M = {}
local session
local saved
local api = vim.api
local preview_ns = api.nvim_create_namespace("search_replace.preview")

local function root()
  if _G.LazyVim and LazyVim.root then
    return LazyVim.root()
  end
  return vim.fn.getcwd()
end

local function clear_preview(state)
  if state.preview_buf and api.nvim_buf_is_valid(state.preview_buf) then
    api.nvim_buf_clear_namespace(state.preview_buf, preview_ns, 0, -1)
  end
  state.preview_buf = nil
end

function M.close()
  local state = session
  if not state or state.closing then
    return
  end
  state.closing, session = true, nil
  vim.cmd("stopinsert")
  if state.interactions then
    state.interactions:close()
  end
  saved = vim.deepcopy(state.query)
  state.engine:cancel()
  state.timer:stop()
  state.timer:close()
  clear_preview(state)
  pcall(api.nvim_del_augroup_by_id, state.group)
  if state.renderer then
    state.renderer:close()
  end
  -- A renderer closed before its scheduled mount still owns scratch buffers.
  for _, widget in ipairs(state.widgets or {}) do
    if widget.border and widget.border.bufnr and api.nvim_buf_is_valid(widget.border.bufnr) then
      api.nvim_buf_delete(widget.border.bufnr, { force = true })
      widget.border.bufnr = nil
    end
    if widget.bufnr and api.nvim_buf_is_valid(widget.bufnr) then
      widget:unmount()
      if widget.bufnr and api.nvim_buf_is_valid(widget.bufnr) then
        api.nvim_buf_delete(widget.bufnr, { force = true })
        widget.bufnr = nil
      end
    end
  end
  if state.host.winid and api.nvim_win_is_valid(state.host.winid) then
    local editor_exists = false
    for _, win in ipairs(api.nvim_tabpage_list_wins(0)) do
      editor_exists = editor_exists or (win ~= state.host.winid and api.nvim_win_get_config(win).relative == "")
    end
    if not editor_exists then
      api.nvim_set_current_win(state.host.winid)
      vim.cmd("rightbelow vnew")
      state.target = api.nvim_get_current_win()
    end
  end
  state.host:unmount()
  local origin = state.origin
  if
    not state.keep_editor
    and origin
    and api.nvim_win_is_valid(origin.win)
    and api.nvim_buf_is_valid(origin.buf)
    and api.nvim_win_get_buf(origin.win) == state.preview_target_buf
    and (state.preview_target_buf == origin.buf or not vim.bo[state.preview_target_buf].modified)
  then
    if api.nvim_win_get_buf(origin.win) ~= origin.buf then
      api.nvim_win_set_buf(origin.win, origin.buf)
    end
    api.nvim_win_call(origin.win, function()
      vim.fn.winrestview(origin.view)
    end)
  end
  if api.nvim_win_is_valid(state.target) then
    api.nvim_set_current_win(state.target)
  end
end

local function current_node(state)
  local tree = state.results:get_tree()
  if tree and state.results.winid and api.nvim_win_is_valid(state.results.winid) then
    return tree:get_node(api.nvim_win_get_cursor(state.results.winid)[1])
  end
end

local function open_entry(state, entry, focus)
  if not entry then
    return
  end
  if not api.nvim_win_is_valid(state.target) then
    for _, win in ipairs(api.nvim_tabpage_list_wins(0)) do
      if api.nvim_win_get_config(win).relative == "" and win ~= state.host.winid then
        state.target = win
        break
      end
    end
  end
  if not api.nvim_win_is_valid(state.target) then
    return
  end
  -- Opening a match never replaces a buffer with unsaved edits in the editor.
  local old_buf = api.nvim_win_get_buf(state.target)
  if vim.bo[old_buf].modified and not vim.o.hidden then
    state.signal.status = "Save the editor buffer before previewing another file"
    return
  end
  local buf = vim.fn.bufadd(entry.path)
  vim.fn.bufload(buf)
  api.nvim_win_set_buf(state.target, buf)
  state.preview_target_buf = buf
  if focus then
    state.keep_editor = true
  end
  local row = math.min(entry.lnum, api.nvim_buf_line_count(buf))
  pcall(api.nvim_win_set_cursor, state.target, { row, entry.col })
  api.nvim_win_call(state.target, function()
    vim.cmd("normal! zz")
  end)
  if focus then
    api.nvim_set_current_win(state.target)
  end
  return buf
end

local function show_entry(state, entry, focus)
  if not entry then
    return
  end
  clear_preview(state)
  local buf = open_entry(state, entry, focus)
  if not buf then
    return
  end
  state.preview_buf, state.preview_key, state.follow_results = buf, entry.key, true
  for _, match in ipairs(state.entries) do
    if match.path == entry.path and state.selected[match.key] then
      local row = match.lnum - 1
      local text = api.nvim_buf_get_lines(buf, row, row + 1, false)[1]
      -- Disk search results must not paint a stale diff over unsaved edits.
      if text == match.text then
        local changed = state.plan and match.preview and match.preview ~= text
        api.nvim_buf_set_extmark(buf, preview_ns, row, 0, {
          line_hl_group = changed and "DiffDelete" or (match.key == entry.key and "Visual" or nil),
          virt_lines = changed and { { { "+ " .. match.preview, "DiffAdd" } } } or nil,
        })
        for _, span in ipairs(match.matches) do
          if span["end"] > span.start and span["end"] <= #text then
            api.nvim_buf_set_extmark(buf, preview_ns, row, span.start, {
              end_col = span["end"],
              hl_group = "Search",
            })
          end
        end
      end
    end
  end
end

local function refresh_preview(state)
  if not state.follow_results then
    return
  end
  local entry = state.entries[1]
  for _, candidate in ipairs(state.entries) do
    if candidate.key == state.preview_key then
      entry = candidate
      break
    end
  end
  if entry then
    show_entry(state, entry, false)
  else
    clear_preview(state)
  end
end

local function preview_current(state)
  local node = current_node(state)
  if node then
    state.results:set_focused_node(node)
    show_entry(state, node.entry or (node.entries and node.entries[1]), false)
  end
end

local function build_results(state, entries)
  local n = state.n
  local nodes, files = {}, {}
  for _, entry in ipairs(entries) do
    if state.selected[entry.key] == nil then
      state.selected[entry.key] = true
    end
    local node = files[entry.path]
    if not node then
      local relative = entry.path
      if relative:sub(1, #state.query.cwd + 1) == state.query.cwd .. "/" then
        relative = relative:sub(#state.query.cwd + 2)
      end
      node = { id = entry.path, label = relative, entries = {}, children = {} }
      files[entry.path] = node
      nodes[#nodes + 1] = node
    end
    node.entries[#node.entries + 1] = entry
    node.children[#node.children + 1] = n.node({ id = entry.key, entry = entry })
  end
  local result = {}
  for _, file in ipairs(nodes) do
    local node = n.node({ id = file.id, label = file.label, entries = file.entries }, file.children)
    if not state.collapsed[file.id] then
      node:expand()
    end
    result[#result + 1] = node
  end
  state.signal.results = result
  vim.schedule(function()
    if
      session ~= state
      or not state.results
      or not state.results.winid
      or not api.nvim_win_is_valid(state.results.winid)
    then
      return
    end
    local tree = state.results:get_tree()
    local row = api.nvim_win_get_cursor(state.results.winid)[1]
    if tree and not tree:get_node(row) and tree:get_node(1) then
      api.nvim_win_set_cursor(state.results.winid, { 1, 0 })
      state.results:set_focused_node(tree:get_node(1))
    end
  end)
end

local function scope_label(query)
  if query.paths and #query.paths == 1 then
    return "File: " .. vim.fn.fnamemodify(query.paths[1], ":~")
  end
  return "Project: " .. vim.fn.fnamemodify(query.cwd, ":~")
end

local function changed_count(state)
  local count, files = 0, {}
  if state.plan then
    for _, entry in ipairs(state.entries) do
      if state.selected[entry.key] and entry.preview and entry.preview ~= entry.text then
        count = count + 1
        files[entry.path] = true
      end
    end
  end
  return count, vim.tbl_count(files)
end

local function refresh_action(state)
  local count, files = changed_count(state)
  state.signal.ready = state.plan ~= nil and count > 0
  if state.renderer then
    state.renderer:redraw()
  end
  if not state.plan then
    state.signal.action = state.query.search == "" and "Enter a search" or "Waiting for preview…"
  elseif count == 0 then
    state.signal.action = "No changes to apply"
  else
    local verb = state.query.replace == "" and "Delete matches in" or "Replace"
    state.signal.action = string.format(
      "%s %d %s / %d %s",
      verb,
      count,
      count == 1 and "line" or "lines",
      files,
      files == 1 and "file" or "files"
    )
  end
end

local function selected_count(state)
  local count = 0
  for _, entry in ipairs(state.entries) do
    if state.selected[entry.key] then
      count = count + 1
    end
  end
  return count
end

local function refresh_summary(state)
  refresh_action(state)
  state.signal.status = string.format(
    "%d lines · %d files · %d selected%s",
    #state.entries,
    state.plan and #state.plan.files or 0,
    selected_count(state),
    state.truncated and " · limit reached" or ""
  )
end

local function search(state)
  if session ~= state then
    return
  end
  state.revision = state.revision + 1
  local revision = state.revision
  state.plan = nil
  refresh_action(state)
  clear_preview(state)
  state.signal.status = state.query.search == "" and "Type a search to begin" or "Searching…"
  if state.query.search == "" then
    state.engine:cancel()
    state.entries, state.selected = {}, {}
    build_results(state, {})
    return
  end
  local query = vim.deepcopy(state.query)
  state.engine:search(query, function(result, err)
    if session ~= state or revision ~= state.revision then
      return
    end
    if err then
      state.entries = {}
      build_results(state, {})
      state.signal.status = err ~= "" and err or "Search failed"
      return
    end
    state.entries, state.truncated = result.entries, result.truncated
    build_results(state, state.entries)
    refresh_preview(state)
    state.signal.status = "Preparing replacement preview…"
    state.engine:preview(query, state.entries, function(plan, preview_err)
      if session ~= state or revision ~= state.revision then
        return
      end
      if preview_err then
        state.signal.status = preview_err
        return
      end
      state.plan = plan
      build_results(state, state.entries)
      refresh_summary(state)
      refresh_preview(state)
    end)
  end)
end

local function queue_search(state, follow_results)
  -- Invalidate a ready plan immediately, before the debounce expires.
  state.revision = state.revision + 1
  state.plan = nil
  refresh_action(state)
  state.signal.status = state.query.search == "" and "Type a search to begin" or "Searching…"
  if follow_results ~= false then
    state.follow_results = true
  end
  state.engine:cancel()
  clear_preview(state)
  state.timer:stop()
  state.timer:start(
    250,
    0,
    vim.schedule_wrap(function()
      search(state)
    end)
  )
end

local function replace(state)
  if not state.plan then
    state.signal.status = "Wait for a valid preview before replacing"
    return
  end
  local count, files = changed_count(state)
  if count == 0 then
    state.signal.status = selected_count(state) == 0 and "No lines selected" or "No changes to apply"
    return
  end
  local plan, revision, selected = state.plan, state.revision, vim.deepcopy(state.selected)
  local label = state.query.replace == "" and "Delete matches in selected lines" or "Replace selected lines"
  vim.ui.select({ label, "Cancel" }, {
    prompt = string.format(
      "%s %d %s in %d %s?",
      state.query.replace == "" and "Delete matches in" or "Replace",
      count,
      count == 1 and "line" or "lines",
      files,
      files == 1 and "file" or "files"
    ),
  }, function(choice)
    if choice ~= label or session ~= state then
      return
    end
    if state.plan ~= plan or state.revision ~= revision then
      state.signal.status = "Search changed while confirming; review the new preview"
      return
    end
    clear_preview(state)
    local result, err = state.engine:apply(plan, selected)
    if not result then
      state.signal.status = err
      return
    end
    if err then
      vim.notify(err, vim.log.levels.ERROR)
    else
      vim.notify(string.format("Replaced %d lines in %d files", result.lines, result.files), vim.log.levels.INFO)
    end
    if #result.locations > 0 then
      vim.fn.setqflist({}, " ", { title = "SearchReplace: " .. state.query.search, items = result.locations })
      local first = result.locations[1]
      open_entry(state, { path = first.filename, lnum = first.lnum, col = first.col - 1 }, true)
      -- A rescan can find excluded/remaining matches. Keep the changed file
      -- visible until the user navigates results or edits the search fields.
      state.follow_results, state.preview_key = false, nil
    end
    state.selected = {}
    search(state)
  end)
end

local function toggle_selection(state)
  local node = current_node(state)
  if not node then
    return
  end
  if node.entry then
    state.selected[node.entry.key] = not state.selected[node.entry.key]
  elseif node.entries then
    local all = true
    for _, entry in ipairs(node.entries) do
      all = all and state.selected[entry.key]
    end
    for _, entry in ipairs(node.entries) do
      state.selected[entry.key] = not all
    end
  end
  state.results:get_tree():render()
  refresh_summary(state)
  preview_current(state)
end

local function resize(state)
  if session ~= state or not api.nvim_win_is_valid(state.host.winid) then
    return
  end
  if vim.o.columns < 70 or vim.o.lines < 24 then
    M.close()
    return
  end
  state.renderer:set_size({
    width = math.max(20, api.nvim_win_get_width(state.host.winid) - 2),
    height = math.max(18, api.nvim_win_get_height(state.host.winid)),
  })
end

function M.open(opts)
  opts = opts or {}
  -- Trigger lazy.nvim before loading the UI dependencies when called by a map.
  require("spectre")
  if session and next(opts) == nil then
    session.renderer:focus()
    return
  end
  local target = api.nvim_get_current_win()
  if session then
    if target == session.host.winid then
      target = session.target
    end
    for _, widget in ipairs(session.widgets) do
      if widget.winid == target then
        target = session.target
        break
      end
    end
  end
  if not api.nvim_win_is_valid(target) then
    M.close()
    target = api.nvim_get_current_win()
  end
  local initial_search
  if opts.word then
    initial_search = api.nvim_win_call(target, function()
      return vim.fn.expand("<cword>")
    end)
  end
  if opts.selection then
    initial_search = table.concat(
      vim.fn.getregion(vim.fn.getpos("'<"), vim.fn.getpos("'>"), {
        type = vim.fn.visualmode(),
      }),
      "\n"
    )
  end
  if opts.search ~= nil then
    initial_search = opts.search
  end
  local filename = opts.file and api.nvim_buf_get_name(api.nvim_win_get_buf(target)) or nil
  if filename == "" then
    vim.notify("The current buffer has no file", vim.log.levels.WARN)
    return
  end
  local cwd = vim.fs.normalize(vim.fn.fnamemodify(opts.cwd or api.nvim_win_call(target, root), ":p")):gsub("/$", "")
  if cwd == "" then
    cwd = "/"
  end
  if session then
    M.close()
  end
  if vim.o.columns < 70 or vim.o.lines < 24 then
    vim.notify("Search sidebar needs at least 70 columns and 24 lines", vim.log.levels.WARN)
    return
  end
  local n = require("nui-components")
  local query = saved and saved.cwd == cwd and vim.deepcopy(saved)
    or {
      search = "",
      replace = "",
      include = "",
      exclude = "",
      case = false,
      word = false,
      regex = false,
      hidden = false,
      preserve = false,
    }
  query.cwd = cwd
  if filename then
    query.paths = { filename }
  elseif next(opts) ~= nil then
    query.paths = nil
  end
  if initial_search ~= nil then
    query.search = initial_search
  end
  local origin = {
    win = target,
    buf = api.nvim_win_get_buf(target),
    view = api.nvim_win_call(target, vim.fn.winsaveview),
  }
  local filters_hidden = query.include == "" and query.exclude == ""
  local state = {
    origin = origin,
    n = n,
    query = query,
    target = target,
    engine = require("search_replace.spectre").new(),
    entries = {},
    selected = {},
    collapsed = {},
    timer = (vim.uv or vim.loop).new_timer(),
    revision = 0,
    follow_results = true,
    signal = n.create_signal({
      status = "Type a search to begin",
      results = {},
      ready = false,
      action = "Waiting for preview…",
      filters_hidden = filters_hidden,
      filters_label = filters_hidden and "▸ File filters [Alt-g]" or "▾ File filters [Alt-g]",
      hint = "? Help · Tab fields · Enter open",
    }),
    group = api.nvim_create_augroup("SearchReplaceSidebar", { clear = true }),
  }
  session = state
  state.host = require("nui.split")({
    relative = "editor",
    position = "left",
    size = math.min(56, math.max(34, math.floor(vim.o.columns * 0.42))),
    enter = false,
    buf_options = { filetype = "search_replace_sidebar", buftype = "nofile", bufhidden = "wipe", swapfile = false },
    win_options = {
      number = false,
      relativenumber = false,
      winfixwidth = true,
      signcolumn = "no",
      fillchars = "eob: ",
    },
  })
  state.host:mount()
  api.nvim_buf_set_name(state.host.bufnr, "search-replace://sidebar")
  state.renderer = n.create_renderer({
    relative = { type = "win", winid = state.host.winid },
    position = { row = 0, col = 1 },
    width = api.nvim_win_get_width(state.host.winid) - 2,
    height = api.nvim_win_get_height(state.host.winid),
    keymap = { close = "<F24>" },
    on_unmount = function()
      vim.schedule(function()
        if session == state then
          M.close()
        end
      end)
    end,
  })
  local function field(key, label, placeholder)
    local filter = key == "include" or key == "exclude"
    local input = n.text_input({
      id = "search-replace-" .. key,
      size = 1,
      max_lines = 1,
      value = query[key],
      flex = filter and 1 or nil,
      border_label = not filter and label or nil,
      border_style = filter and "none" or "single",
      placeholder = placeholder,
      autofocus = key == "search",
      on_focus = function()
        state.signal.hint = label .. ": " .. placeholder .. " · ? Help"
      end,
      on_mount = function(widget)
        if session ~= state or not widget.bufnr or not api.nvim_buf_is_valid(widget.bufnr) then
          return
        end
        api.nvim_buf_set_name(widget.bufnr, "search-replace://" .. key)
        -- The initial buffer write can move the library's placeholder mark.
        widget:_update_placeholder()
      end,
      on_change = function(value)
        if query[key] ~= value then
          query[key] = value
          if key ~= "replace" then
            state.selected = {}
          end
          queue_search(state)
        end
      end,
    })
    -- Guard the text-input's queued write just like the paragraph writes below.
    input.on_update = function(widget)
      vim.schedule(function()
        if session ~= state or not widget.bufnr or not api.nvim_buf_is_valid(widget.bufnr) then
          return
        end
        local value = widget:get_lines()
        if not vim.deep_equal(value, api.nvim_buf_get_lines(widget.bufnr, 0, -1, false)) then
          api.nvim_buf_set_lines(widget.bufnr, 0, -1, false, value)
        end
        widget:_update_placeholder()
      end)
    end
    if filter then
      return n.columns(
        { size = 1 },
        n.paragraph({ size = 9, lines = key == "include" and "Include:" or "Exclude:", is_focusable = false }),
        input
      )
    end
    return input
  end
  local function toggle(key, label, shortcut)
    return n.checkbox({
      id = "search-replace-" .. key,
      flex = 1,
      label = label,
      value = query[key],
      on_focus = function()
        local hints = {
          case = "Match case",
          word = "Match whole words",
          regex = "Use regular expressions",
          hidden = "Include hidden files",
          preserve = "Preserve each match's case",
        }
        state.signal.hint = hints[key] .. " · " .. shortcut:gsub("<A%-", "Alt-"):gsub(">", "") .. " · ? Help"
      end,
      checked_sign = "●",
      default_sign = "○",
      global_press_key = shortcut,
      on_change = function(value)
        query[key] = value
        if key ~= "preserve" then
          state.selected = {}
        end
        queue_search(state)
      end,
      mappings = function(widget)
        return {
          {
            mode = "n",
            key = "<LeftMouse>",
            handler = function()
              local value = not query[key]
              widget:set_current_value(value)
              widget:get_props().on_change(value)
              widget:redraw()
            end,
          },
        }
      end,
    })
  end
  state.results = n.tree({
    id = "search-replace-results",
    flex = 1,
    data = state.signal.results,
    border_label = "Results",
    border_style = "single",
    on_mount = function(widget)
      if session ~= state or not widget.bufnr or not api.nvim_buf_is_valid(widget.bufnr) then
        return
      end
      api.nvim_buf_set_name(widget.bufnr, "search-replace://results")
      -- NuiComponents installs its default Space/Enter bindings after the
      -- custom mapping props. Override Space once those defaults are mounted.
      widget:map("n", "<Space>", function()
        toggle_selection(state)
      end, { noremap = true, silent = true })
    end,
    prepare_node = function(node, line)
      if node.entry then
        local entry = node.entry
        local active = state.selected[entry.key]
        line:append(active and "  ☑ " or "  ☐ ", active and "String" or "Comment")
        line:append(entry.lnum .. ": ", "LineNr")
        local start = 1
        for _, match in ipairs(entry.matches) do
          line:append(entry.text:sub(start, match.start), active and "Normal" or "Comment")
          line:append(entry.text:sub(match.start + 1, match["end"]), active and "Search" or "Comment")
          start = match["end"] + 1
        end
        line:append(entry.text:sub(start), active and "Normal" or "Comment")
        if entry.preview and entry.preview ~= entry.text then
          line:append(" → " .. vim.trim(entry.preview), "DiffAdd")
        end
      else
        line:append(node:is_expanded() and "▾ " or "▸ ", "Directory")
        line:append(node.label .. " (" .. #node.entries .. ")", "Directory")
      end
      return line
    end,
    on_select = function()
      local node = current_node(state)
      if not node then
        return
      end
      if node.entry then
        show_entry(state, node.entry, true)
      else
        if node:is_expanded() then
          node:collapse()
        else
          node:expand()
        end
        state.collapsed[node.id] = not node:is_expanded()
        state.results:get_tree():render()
      end
    end,
    on_change = function(node)
      if node then
        show_entry(state, node.entry or (node.entries and node.entries[1]), false)
      end
    end,
    mappings = function()
      return {
        { mode = "n", key = "q", handler = M.close },
        {
          mode = "n",
          key = "<LeftMouse>",
          handler = function()
            local mouse = vim.fn.getmousepos()
            if
              mouse.winid == state.results.winid
              and mouse.line >= 1
              and mouse.line <= api.nvim_buf_line_count(state.results.bufnr)
            then
              api.nvim_win_set_cursor(mouse.winid, { mouse.line, 0 })
              local node = current_node(state)
              if node and node.entry then
                show_entry(state, node.entry, false)
              end
              if node and node.entries then
                show_entry(state, node.entries[1], false)
                if node:is_expanded() then
                  node:collapse()
                else
                  node:expand()
                end
                state.collapsed[node.id] = not node:is_expanded()
                state.results:get_tree():render()
              end
            end
          end,
        },
      }
    end,
  }, { win_options = { wrap = false } })
  local function set_expanded(expanded)
    local tree, node = state.results:get_tree(), current_node(state)
    if not node then
      return
    end
    if node.entry then
      node = tree:get_node(node.entry.path)
    end
    if not node then
      return
    end
    if expanded then
      node:expand()
    else
      node:collapse()
    end
    state.collapsed[node.id] = not expanded
    tree:render()
    local _, row = tree:get_node(node.id)
    if row then
      state.results:set_focused_node(node)
      api.nvim_win_set_cursor(state.results.winid, { row, 0 })
      show_entry(state, node.entries[1], false)
    end
  end
  local function toggle_filters()
    local include = state.renderer:get_component_by_id("search-replace-include")
    local exclude = state.renderer:get_component_by_id("search-replace-exclude")
    if not state.signal.filters_hidden:get_value() then
      local current = api.nvim_get_current_win()
      if current == include.winid or current == exclude.winid then
        state.renderer:get_component_by_id("search-replace-search"):focus()
      end
    end
    local hidden = not state.signal.filters_hidden:get_value()
    state.signal.filters_hidden = hidden
    state.signal.filters_label = hidden and "▸ File filters [Alt-g]" or "▾ File filters [Alt-g]"
  end
  state.interactions = require("search_replace.interactions").new({
    active = function()
      return session == state
    end,
    scope = function()
      return scope_label(state.query)
    end,
    close = M.close,
    apply = function()
      replace(state)
    end,
    filters = toggle_filters,
    focus_results = function()
      state.results:focus()
    end,
    focus_search = function()
      state.renderer:get_component_by_id("search-replace-search"):focus()
    end,
    navigate = function(direction)
      local win, tree = state.results.winid, state.results:get_tree()
      if #state.entries == 0 or not tree or not win or not api.nvim_win_is_valid(win) then
        return
      end
      local count = api.nvim_buf_line_count(state.results.bufnr)
      local row = api.nvim_win_get_cursor(win)[1]
      for _ = 1, count do
        row = (row - 1 + (direction == "next" and 1 or -1)) % count + 1
        local node = tree:get_node(row)
        if node and api.nvim_buf_get_lines(state.results.bufnr, row - 1, row, false)[1] ~= "" then
          api.nvim_win_set_cursor(win, { row, 0 })
          state.results:set_focused_node(node)
          show_entry(state, node.entry or (node.entries and node.entries[1]), false)
          break
        end
      end
    end,
    confirm = function(from_input)
      local node = current_node(state)
      if node and (node.entry or from_input) then
        show_entry(state, node.entry or node.entries[1], true)
      elseif node then
        set_expanded(not node:is_expanded())
      end
    end,
    collapse = function()
      set_expanded(false)
    end,
    expand = function()
      local node = current_node(state)
      if node and node.entry then
        show_entry(state, node.entry, true)
      else
        set_expanded(true)
      end
    end,
  })
  state.renderer:render(n.rows(
    { flex = 1 },
    n.paragraph({
      id = "search-replace-scope",
      size = 2,
      max_lines = 2,
      lines = "SEARCH & REPLACE\n" .. scope_label(query),
      is_focusable = false,
    }),
    field("search", "Search", "Text or regex"),
    n.columns(
      { size = 1 },
      toggle("case", "Case", "<A-c>"),
      toggle("word", "Word", "<A-w>"),
      toggle("regex", "Regex", "<A-r>")
    ),
    n.columns({ size = 1 }, toggle("hidden", "Hidden", "<A-h>"), toggle("preserve", "Keep case", "<A-p>")),
    field("replace", "Replace", "Empty deletes matches"),
    n.button({
      id = "search-replace-filter-toggle",
      size = 1,
      label = state.signal.filters_label,
      on_press = toggle_filters,
    }),
    n.rows(
      { size = 2, hidden = state.signal.filters_hidden },
      field("include", "Files to include", "*.lua, src/**"),
      field("exclude", "Files to exclude", "*.lock, vendor/**")
    ),
    n.button({
      id = "search-replace-action",
      size = 1,
      label = state.signal.action,
      is_focusable = state.signal.ready,
      is_active = state.signal.ready,
      window = { highlight = { NuiComponentsButton = "Comment", NuiComponentsButtonActive = "String" } },
      on_press = function()
        if state.signal.ready:get_value() then
          replace(state)
        end
      end,
      mappings = function()
        return {
          {
            mode = "n",
            key = "<LeftMouse>",
            handler = function()
              if state.signal.ready:get_value() then
                replace(state)
              end
            end,
          },
        }
      end,
    }),
    n.paragraph({
      id = "search-replace-status",
      size = 2,
      max_lines = 2,
      lines = state.signal.status,
      is_focusable = false,
    }),
    state.results,
    n.paragraph({ size = 2, max_lines = 2, lines = state.signal.hint, is_focusable = false })
  ))
  -- NuiComponents schedules paragraph writes without checking whether the
  -- window was closed meanwhile. Guard only this sidebar's widget instances.
  state.widgets = {}
  local function guard(widgets)
    for _, widget in ipairs(widgets) do
      state.widgets[#state.widgets + 1] = widget
      local props = widget:get_props()
      local mounted = props.on_mount
      props.on_mount = function(item)
        if session ~= state or not item.bufnr or not api.nvim_buf_is_valid(item.bufnr) then
          return
        end
        local id = item:get_id()
        if id == "search-replace-scope" or id == "search-replace-action" or id == "search-replace-status" then
          api.nvim_buf_set_name(item.bufnr, "search-replace://" .. id:sub(16))
        end
        mounted(item)
        if item:is_focusable() or id == "search-replace-action" then
          state.interactions:attach(item)
        end
      end
      -- Use the normal float layer so newer confirmation dialogs appear above
      -- the sidebar, while its widgets remain above the layout backing window.
      widget.win_config.zindex = 50
      if widget.border and widget.border.win_config then
        widget.border.win_config.zindex = 50
      end
      widget.modify_buffer_content = function(item, modify)
        vim.schedule(function()
          if session ~= state or not item.bufnr or not api.nvim_buf_is_valid(item.bufnr) then
            return
          end
          item:set_buffer_option("modifiable", true)
          modify()
          if item.bufnr and api.nvim_buf_is_valid(item.bufnr) then
            item:set_buffer_option("modifiable", false)
          end
        end)
      end
      guard(widget:get_children() or {})
    end
  end
  guard(state.renderer:get_component_tree())
  -- The initial mount and debounced redraws can outlive the split they use.
  for _, method in ipairs({ "mount", "update" }) do
    local original = state.renderer.layout[method]
    state.renderer.layout[method] = function(layout, ...)
      if session == state and state.host.winid and api.nvim_win_is_valid(state.host.winid) then
        return original(layout, ...)
      end
    end
  end
  api.nvim_create_autocmd({ "CursorMoved", "BufEnter" }, {
    group = state.group,
    buffer = state.results.bufnr,
    callback = function()
      if session == state and api.nvim_get_current_win() == state.results.winid then
        preview_current(state)
      end
    end,
  })
  api.nvim_create_autocmd("BufEnter", {
    group = state.group,
    buffer = state.host.bufnr,
    callback = function()
      vim.schedule(function()
        if session == state then
          state.renderer:focus()
        end
      end)
    end,
  })
  api.nvim_create_autocmd({ "VimResized", "WinResized" }, {
    group = state.group,
    callback = function()
      resize(state)
    end,
  })
  api.nvim_create_autocmd("WinClosed", {
    group = state.group,
    pattern = tostring(state.host.winid),
    callback = vim.schedule_wrap(function()
      if session == state then
        M.close()
      end
    end),
  })
  api.nvim_create_autocmd("TabLeave", { group = state.group, callback = M.close })
  api.nvim_create_autocmd("BufWritePost", {
    group = state.group,
    callback = function(event)
      if session == state and vim.bo[event.buf].buftype == "" then
        queue_search(state, false)
      end
    end,
  })
  queue_search(state)
end

function M.toggle(opts)
  if session then
    M.close()
  else
    M.open(opts)
  end
end

return M
