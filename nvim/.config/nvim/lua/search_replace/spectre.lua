-- This is the only module that knows Spectre's engine interfaces. Searches use
-- its rg finder; previews use its sed configuration without in-place writes.
-- A plan contains the exact input bytes, so applying a stale preview fails.
local M = {}

local function read(path)
  local file, err = io.open(path, "rb")
  if not file then
    return nil, err
  end
  local contents = file:read("*a")
  file:close()
  return contents
end

local function lines(contents)
  local result = vim.split(contents, "\n", { plain = true })
  if contents:sub(-1) == "\n" then
    table.remove(result)
  end
  return result
end

local function globs(value)
  local result = {}
  for glob in (value or ""):gmatch("[^,]+") do
    glob = vim.trim(glob)
    if glob ~= "" then
      result[#result + 1] = glob
    end
  end
  return result
end

local function pattern(query)
  local value = query.search
  if not query.regex then
    value = value:gsub(".", function(char)
      return ("\\.^$*+?()[]{}|"):find(char, 1, true) and "\\" .. char or char
    end)
  end
  if query.word then
    value = "\\<(" .. value .. ")\\>"
  end
  return value:gsub("/", "\\/")
end

local function replacement(query)
  local output, index = {}, 1
  while index <= #query.replace do
    local char = query.replace:sub(index, index)
    local next_char = query.replace:sub(index + 1, index + 1)
    if query.regex and char == "$" and next_char:match("[1-9]") then
      local group = tonumber(next_char) + (query.word and 1 or 0)
      assert(group <= 9, "Whole-word regex supports up to eight capture groups")
      output[#output + 1] = "\\" .. group
      index = index + 2
    elseif query.regex and char == "$" and next_char == "$" then
      output[#output + 1] = "$"
      index = index + 2
    else
      output[#output + 1] = (char == "\\" or char == "&" or char == "/") and "\\" .. char or char
      index = index + 1
    end
  end
  return table.concat(output)
end

local function preserve_prefix(match)
  local text = match.match.text or vim.base64.decode(match.match.bytes)
  local upper, lower = vim.fn.toupper(text), vim.fn.tolower(text)
  if upper == lower then
    return ""
  end
  if text == upper then
    return "\\U"
  end
  if text == lower then
    return "\\L"
  end
  local first = vim.fn.strcharpart(text, 0, 1)
  return first == vim.fn.toupper(first) and "\\u" or ""
end

function M.new()
  local self = { generation = 0, jobs = {} }

  function self:cancel()
    self.generation = self.generation + 1
    if self.finder then
      pcall(self.finder.stop, self.finder)
      self.finder = nil
    end
    for _, job in ipairs(self.jobs) do
      pcall(job.kill, job, 15)
    end
    self.jobs = {}
  end

  -- callback(result, error), where result.entries contains one entry per
  -- matching line. cap is deliberately visible: Replace only uses shown lines.
  function self:search(query, callback)
    self:cancel()
    local generation, entries, errors, finished = self.generation, {}, {}, false
    if query.search == "" then
      callback({ entries = {} })
      return
    end
    if query.search:find("\n", 1, true) then
      callback(nil, "Search supports one line at a time")
      return
    end
    local args = { "--json", "--color=never" }
    args[#args + 1] = query.case and "--case-sensitive" or "--ignore-case"
    if not query.regex then
      args[#args + 1] = "--fixed-strings"
    end
    if query.word then
      args[#args + 1] = "--word-regexp"
    end
    if query.hidden then
      args[#args + 1] = "--hidden"
    end
    for _, glob in ipairs(globs(query.include)) do
      vim.list_extend(args, { "--glob", glob })
    end
    for _, glob in ipairs(globs(query.exclude)) do
      vim.list_extend(args, { "--glob", "!" .. glob })
    end
    -- Positive rg globs also opt hidden files in; the Hidden control must
    -- remain authoritative even when an include filter is present.
    if not query.hidden then
      vim.list_extend(args, { "--glob", "!**/.*" })
    end
    vim.list_extend(args, { "--glob", "!.git/**" })
    local truncated = false
    local function finish(code)
      if generation ~= self.generation or finished then
        return
      end
      finished = true
      if code > 1 and not truncated then
        callback(nil, table.concat(errors, "\n"):gsub("%s+$", ""))
        return
      end
      table.sort(entries, function(a, b)
        return a.path == b.path and a.lnum < b.lnum or a.path < b.path
      end)
      callback({ entries = entries, truncated = truncated })
    end
    local finder = require("spectre.search").get("rg"):new({ args = args }, {
      on_error = function(err)
        if generation == self.generation then
          errors[#errors + 1] = err
        end
      end,
      on_finish = finish,
    })
    -- Spectre's default parser truncates long lines and splits colon-containing
    -- filenames. rg's JSON output preserves both; no global Spectre state needed.
    finder.on_output = function(_, output)
      vim.schedule(function()
        if generation ~= self.generation or finished then
          return
        end
        local ok, event = pcall(vim.json.decode, output)
        if not ok or event.type ~= "match" then
          return
        end
        if #entries >= (query.limit or 1000) then
          truncated = true
          finish(0)
          pcall(finder.stop, finder)
          return
        end
        local data = event.data
        local filename = data.path.text or vim.base64.decode(data.path.bytes)
        local path = vim.fs.normalize(vim.fn.fnamemodify(query.cwd .. "/" .. filename, ":p"))
        if filename:sub(1, 1) == "/" then
          path = vim.fs.normalize(filename)
        end
        entries[#entries + 1] = {
          key = path .. ":" .. data.line_number,
          path = path,
          lnum = data.line_number,
          col = data.submatches[1] and data.submatches[1].start or 0,
          text = (data.lines.text or vim.base64.decode(data.lines.bytes)):gsub("\r?\n$", ""),
          matches = data.submatches,
        }
      end)
    end
    self.finder = finder
    local ok, err = pcall(finder.search, finder, {
      search_text = query.search,
      cwd = query.cwd,
      search_paths = query.paths,
    })
    if not ok then
      finished = true
      callback(nil, tostring(err))
    end
  end

  -- Produce previews by transforming snapshots, never the source files. The
  -- same transformed lines are applied later, including an empty replacement.
  function self:preview(query, entries, callback)
    self:cancel()
    local generation = self.generation
    local ok, search_pattern, replace_text = pcall(function()
      assert(not query.replace:find("\n", 1, true), "Replacement supports one line at a time")
      return pattern(query), replacement(query)
    end)
    if not ok then
      callback(nil, search_pattern)
      return
    end
    -- Homebrew provides GNU sed as gsed. BSD sed treats word boundaries
    -- and the case-conversion escapes in the preview differently.
    local cmd = vim.fn.executable("gsed") == 1 and "gsed" or "sed"
    local config = require("spectre.replace.sed"):init({ cmd = cmd })
    if query.preserve then
      if self.gnu_sed == nil then
        local available, version = pcall(function()
          return vim.system({ config.cmd, "--version" }, { text = true }):wait(2000)
        end)
        self.gnu_sed = available and version.code == 0 and (version.stdout or ""):find("GNU sed", 1, true) ~= nil
      end
      if not self.gnu_sed then
        callback(nil, "Preserve case requires GNU sed")
        return
      end
    end
    local plan, by_path = { files = {}, entries = entries }, {}
    for _, entry in ipairs(entries) do
      local file = by_path[entry.path]
      if not file then
        local original, err = read(entry.path)
        if not original then
          callback(nil, err)
          return
        end
        if #original > 8 * 1024 * 1024 then
          callback(nil, "File exceeds the 8 MiB preview limit: " .. entry.path)
          return
        end
        -- rg strips a UTF-8 BOM before reporting lines. Retain the original
        -- bytes for stale checks, but transform the same text as the finder.
        local input = original:gsub("^\239\187\191", "")
        file = { path = entry.path, original = original, input = input, entries = {}, before = lines(input) }
        by_path[entry.path] = file
        plan.files[#plan.files + 1] = file
      end
      if (file.before[entry.lnum] or ""):gsub("\r$", "") ~= entry.text then
        callback(nil, "File changed during search; search again: " .. entry.path)
        return
      end
      file.entries[#file.entries + 1] = entry
    end
    local next_file, active, completed, failed = 1, 0, 0, false
    local pump
    pump = function()
      if generation ~= self.generation or failed then
        return
      end
      if completed == #plan.files then
        callback(plan)
        return
      end
      while active < 4 and next_file <= #plan.files do
        local file = plan.files[next_file]
        next_file, active = next_file + 1, active + 1
        local argv = { config.cmd, "-E" }
        for _, entry in ipairs(file.entries) do
          if query.preserve then
            -- Work backwards so an earlier match keeps its original ordinal
            -- even when a later replacement itself contains the search term.
            for index = #entry.matches, 1, -1 do
              local template = config.pattern:gsub("g$", "") .. index
              local expression = string.format(
                template,
                entry.lnum,
                entry.lnum,
                search_pattern,
                preserve_prefix(entry.matches[index]) .. replace_text
              )
              vim.list_extend(argv, { "-e", expression .. (query.case and "" or "i") })
            end
          else
            local expression = string.format(config.pattern, entry.lnum, entry.lnum, search_pattern, replace_text)
            vim.list_extend(argv, { "-e", expression .. (query.case and "" or "i") })
          end
        end
        local started, job = pcall(
          vim.system,
          argv,
          { stdin = file.input },
          vim.schedule_wrap(function(result)
            if generation ~= self.generation or failed then
              return
            end
            active, completed = active - 1, completed + 1
            if result.code ~= 0 then
              failed = true
              callback(nil, vim.trim(result.stderr or "Replacement engine failed"))
              return
            end
            file.after = lines(result.stdout)
            if #file.after ~= #file.before then
              failed = true
              callback(nil, "Replacement changed the line count; use the original Spectre panel")
              return
            end
            for _, entry in ipairs(file.entries) do
              entry.preview = (file.after[entry.lnum] or ""):gsub("\r$", "")
            end
            pump()
          end)
        )
        if not started then
          failed = true
          callback(nil, tostring(job))
          return
        end
        self.jobs[#self.jobs + 1] = job
      end
    end
    pump()
  end

  -- All selected files are checked before the first write. Loaded buffers keep
  -- their undo history; CRLF and a missing final newline are preserved.
  -- locations contains only successful, changed lines, including partial writes
  -- when the second return value reports a later write failure.
  function self:apply(plan, selected)
    local pending = {}
    for _, file in ipairs(plan.files) do
      local updated, count = vim.deepcopy(file.before), 0
      for _, entry in ipairs(file.entries) do
        if selected[entry.key] and file.before[entry.lnum] ~= file.after[entry.lnum] then
          updated[entry.lnum], count = file.after[entry.lnum], count + 1
        end
      end
      if count > 0 then
        if read(file.path) ~= file.original then
          return nil, "File changed since preview; search again: " .. file.path
        end
        local buf = vim.fn.bufadd(file.path)
        if vim.bo[buf].modified then
          return nil, "Save or undo unsaved edits first: " .. file.path
        end
        vim.fn.bufload(buf)
        if vim.bo[buf].readonly or not vim.bo[buf].modifiable then
          return nil, "File is read-only: " .. file.path
        end
        if vim.bo[buf].fileencoding ~= "" and vim.bo[buf].fileencoding:lower() ~= "utf-8" then
          return nil, "Only UTF-8 replacement is supported: " .. file.path
        end
        pending[#pending + 1] = { file = file, buf = buf, lines = updated, count = count }
      end
    end
    local result = { files = 0, lines = 0, locations = {} }
    for _, item in ipairs(pending) do
      local file, buf, updated = item.file, item.buf, item.lines
      if vim.bo[buf].fileformat == "dos" then
        for index, line in ipairs(updated) do
          updated[index] = line:gsub("\r$", "")
        end
      end
      if vim.bo[buf].bomb then
        updated[1] = updated[1]:gsub("^\239\187\191", "")
      end
      local fixendofline = vim.bo[buf].fixendofline
      local success, err = pcall(function()
        vim.api.nvim_buf_call(buf, function()
          vim.api.nvim_buf_set_lines(buf, 0, -1, false, updated)
          vim.bo[buf].endofline = file.original:sub(-1) == "\n"
          vim.bo[buf].fixendofline = false
          -- Format-on-save hooks must not add edits outside the preview.
          vim.cmd("silent noautocmd keepalt write")
        end)
      end)
      vim.bo[buf].fixendofline = fixendofline
      if not success then
        return result, string.format("Wrote %d files before an error: %s", result.files, err)
      end
      result.files, result.lines = result.files + 1, result.lines + item.count
      for _, entry in ipairs(file.entries) do
        if selected[entry.key] and file.before[entry.lnum] ~= file.after[entry.lnum] then
          result.locations[#result.locations + 1] = {
            filename = file.path,
            lnum = entry.lnum,
            col = entry.col + 1,
            text = entry.preview,
          }
        end
      end
    end
    return result
  end

  return self
end

return M
