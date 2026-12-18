-- Run from the repository root:
-- nvim --headless -u NONE -i NONE -c 'luafile nvim/.config/nvim/tests/search_replace.lua'
local repo = vim.fn.getcwd()
local lazy = vim.fn.expand("~/.local/share/dotfiles/current/nvim/")
if vim.fn.isdirectory(lazy) == 0 then lazy = vim.fn.stdpath("data") .. "/lazy/" end
for _, path in ipairs({
  repo .. "/nvim/.config/nvim",
  lazy .. "plenary.nvim",
  lazy .. "nvim-spectre",
  lazy .. "nui.nvim",
  vim.env.NUI_COMPONENTS_PATH or lazy .. "nui-components.nvim",
}) do
  vim.opt.runtimepath:append(path)
end
vim.o.columns, vim.o.lines, vim.o.hidden = 140, 50, true
vim.o.swapfile, vim.o.shadafile = false, "NONE"
vim.o.showmode = false
local Adapter = require("search_replace.spectre")
local failures, total = {}, 0
local resources = {}

local function write(path, contents)
  vim.fn.mkdir(vim.fs.dirname(path), "p")
  local file = assert(io.open(path, "wb"))
  file:write(contents)
  file:close()
end

local function read(path)
  local file = assert(io.open(path, "rb"))
  local contents = file:read("*a")
  file:close()
  return contents
end

local function eq(expected, actual)
  assert(vim.deep_equal(expected, actual), "expected " .. vim.inspect(expected) .. ", got " .. vim.inspect(actual))
end

local function await(start)
  local done, result, err = false, nil, nil
  start(function(value, error)
    result, err, done = value, error, true
  end)
  assert(
    vim.wait(5000, function()
      return done
    end, 10),
    "operation timed out"
  )
  return result, err
end

local function fixture(files)
  local dir = vim.fn.tempname()
  vim.fn.mkdir(dir, "p")
  -- Neovim stores resolved buffer paths. On macOS /var links to /private/var.
  dir = assert(vim.uv.fs_realpath(dir))
  for path, contents in pairs(files) do
    write(dir .. "/" .. path, contents)
  end
  local engine = Adapter.new()
  resources[#resources + 1] = function()
    engine:cancel()
    require("search_replace").close()
    for _, buf in ipairs(vim.api.nvim_list_bufs()) do
      if vim.api.nvim_buf_get_name(buf):sub(1, #dir) == dir then
        vim.api.nvim_buf_delete(buf, { force = true })
      end
    end
    vim.fn.delete(dir, "rf")
  end
  return dir, engine
end

local function query(dir, overrides)
  return vim.tbl_extend("force", {
    cwd = dir,
    search = "needle",
    replace = "replacement",
    case = false,
    word = false,
    regex = false,
    hidden = false,
    include = "",
    exclude = "",
  }, overrides or {})
end

local function plan(engine, q)
  local result, err = await(function(cb)
    engine:search(q, cb)
  end)
  assert(result, err)
  local preview, preview_err = await(function(cb)
    engine:preview(q, result.entries, cb)
  end)
  assert(preview, preview_err)
  return preview
end

local function select_all(preview)
  local selected = {}
  for _, entry in ipairs(preview.entries) do
    selected[entry.key] = true
  end
  return selected
end

local function test(name, fn)
  if vim.env.SEARCH_REPLACE_TEST and not name:find(vim.env.SEARCH_REPLACE_TEST, 1, true) then
    return
  end
  total = total + 1
  vim.v.errmsg = ""
  local ok, err = xpcall(fn, debug.traceback)
  for _, cleanup in ipairs(resources) do
    pcall(cleanup)
  end
  resources = {}
  vim.wait(100)
  if ok and vim.v.errmsg ~= "" then
    ok, err = false, vim.v.errmsg
  end
  if ok then
    print("PASS " .. name)
  else
    failures[#failures + 1] = name .. "\n" .. err
    print("FAIL " .. name .. "\n" .. err)
  end
end

test("literal search and replacement preserve metacharacters", function()
  local dir, engine = fixture({ ["sample.txt"] = "a.b ab a.b\n" })
  local p = plan(engine, query(dir, { search = "a.b", replace = "& / \\ $1" }))
  eq(1, #p.entries)
  eq("& / \\ $1 ab & / \\ $1", p.entries[1].preview)
  local result, err = engine:apply(p, select_all(p))
  assert(result, err)
  eq("& / \\ $1 ab & / \\ $1\n", read(dir .. "/sample.txt"))
end)

test("filenames with spaces, apostrophes, and colons", function()
  local path = "a folder/owner's:file.txt"
  local dir, engine = fixture({ [path] = "needle\n" })
  local p = plan(engine, query(dir))
  eq(dir .. "/" .. path, p.entries[1].path)
  assert(engine:apply(p, select_all(p)))
  eq("replacement\n", read(dir .. "/" .. path))
end)

test("case and whole-word controls agree between search and replacement", function()
  local dir, engine = fixture({ ["sample.txt"] = "Cat scatter cat CAT\ncatalog cat\n" })
  local p = plan(engine, query(dir, { search = "cat", replace = "dog", word = true }))
  assert(engine:apply(p, select_all(p)))
  eq("dog scatter dog dog\ncatalog dog\n", read(dir .. "/sample.txt"))
  local p2 = plan(engine, query(dir, { search = "DOG", case = true }))
  eq(0, #p2.entries)
end)

test("regex capture references and whole-word capture offsets", function()
  local dir, engine = fixture({ ["sample.txt"] = "foo12 foo3 xfoo9\n" })
  local p = plan(
    engine,
    query(dir, {
      search = "(foo)([0-9]+)",
      replace = "$2-$1",
      regex = true,
      word = true,
    })
  )
  eq("12-foo 3-foo xfoo9", p.entries[1].preview)
  assert(engine:apply(p, select_all(p)))
  eq("12-foo 3-foo xfoo9\n", read(dir .. "/sample.txt"))
end)

test("preserve case applies separately to matches on the same line", function()
  local dir, engine = fixture({ ["sample.txt"] = "foo FOO Foo fOo\n" })
  local p = plan(engine, query(dir, { search = "foo", replace = "bar", preserve = true }))
  eq("bar BAR Bar bar", p.entries[1].preview)
  assert(engine:apply(p, select_all(p)))
  eq("bar BAR Bar bar\n", read(dir .. "/sample.txt"))
end)

test("include/exclude filters, hidden toggle, and file scope", function()
  local dir, engine = fixture({
    ["src/a.lua"] = "needle\n",
    ["src/b.txt"] = "needle\n",
    ["vendor/a.lua"] = "needle\n",
    [".hidden.lua"] = "needle\n",
    [".git/objects/file"] = "needle\n",
  })
  local p = plan(engine, query(dir, { include = "*.lua", exclude = "vendor/**" }))
  eq(1, #p.entries)
  local p2 = plan(engine, query(dir, { include = "*.lua", exclude = "vendor/**", hidden = true }))
  eq(2, #p2.entries)
  local p3 = plan(engine, query(dir, { paths = { dir .. "/src/b.txt" } }))
  eq(1, #p3.entries)
  eq(dir .. "/src/b.txt", p3.entries[1].path)
end)

test("selection changes only the chosen lines", function()
  local dir, engine = fixture({ ["a.txt"] = "needle\nneedle\n", ["b.txt"] = "needle\n" })
  local p = plan(engine, query(dir))
  local result = assert(engine:apply(p, { [p.entries[2].key] = true }))
  eq(1, result.lines)
  eq({ { filename = dir .. "/a.txt", lnum = 2, col = 1, text = "replacement" } }, result.locations)
  eq("needle\nreplacement\n", read(dir .. "/a.txt"))
  eq("needle\n", read(dir .. "/b.txt"))
end)

test("unchanged replacements return no changed locations", function()
  local dir, engine = fixture({ ["sample.txt"] = "needle\n" })
  local p = plan(engine, query(dir, { replace = "needle" }))
  local result = assert(engine:apply(p, select_all(p)))
  eq({ files = 0, lines = 0, locations = {} }, result)
end)

test("empty replacement deletes matches and undo restores the buffer", function()
  local dir, engine = fixture({ ["sample.txt"] = "a needle b\n" })
  local p = plan(engine, query(dir, { replace = "" }))
  eq("a  b", p.entries[1].preview)
  assert(engine:apply(p, select_all(p)))
  eq("a  b\n", read(dir .. "/sample.txt"))
  local buf = vim.fn.bufnr(dir .. "/sample.txt")
  vim.api.nvim_buf_call(buf, function()
    vim.cmd("silent undo")
  end)
  eq({ "a needle b" }, vim.api.nvim_buf_get_lines(buf, 0, -1, false))
end)

test("stale files are rejected before any selected file is written", function()
  local dir, engine = fixture({ ["a.txt"] = "needle\n", ["b.txt"] = "needle\n" })
  local p = plan(engine, query(dir))
  write(dir .. "/b.txt", "changed outside Neovim\n")
  local result, err = engine:apply(p, select_all(p))
  assert(not result and err:find("File changed", 1, true))
  eq("needle\n", read(dir .. "/a.txt"))
end)

test("unsaved edits block replacement", function()
  local dir, engine = fixture({ ["sample.txt"] = "needle\n" })
  local p = plan(engine, query(dir))
  local buf = vim.fn.bufadd(dir .. "/sample.txt")
  vim.fn.bufload(buf)
  vim.api.nvim_buf_set_lines(buf, 0, -1, false, { "my unsaved changes" })
  local result, err = engine:apply(p, select_all(p))
  assert(not result and err:find("unsaved edits", 1, true))
  eq("needle\n", read(dir .. "/sample.txt"))
end)

test("CRLF and absent final newline survive replacement", function()
  local dir, engine = fixture({ ["dos.txt"] = "needle\r\nlast\r\n", ["unix.txt"] = "needle\nlast" })
  local p = plan(engine, query(dir))
  assert(engine:apply(p, select_all(p)))
  eq("replacement\r\nlast\r\n", read(dir .. "/dos.txt"))
  eq("replacement\nlast", read(dir .. "/unix.txt"))
end)

test("UTF-8 BOM and non-ASCII text survive replacement", function()
  local dir, engine = fixture({ ["sample.txt"] = "\239\187\191needle café\n" })
  local p = plan(engine, query(dir, { search = "^needle", regex = true, replace = "naïve" }))
  assert(engine:apply(p, select_all(p)))
  eq("\239\187\191naïve café\n", read(dir .. "/sample.txt"))
end)

test("read-only buffers block all writes", function()
  local dir, engine = fixture({ ["a.txt"] = "needle\n", ["b.txt"] = "needle\n" })
  local p = plan(engine, query(dir))
  local buf = vim.fn.bufadd(dir .. "/b.txt")
  vim.fn.bufload(buf)
  vim.bo[buf].readonly = true
  local result, err = engine:apply(p, select_all(p))
  assert(not result and err:find("read-only", 1, true))
  eq("needle\n", read(dir .. "/a.txt"))
end)

test("write hooks cannot add changes outside the preview", function()
  local dir, engine = fixture({ ["sample.txt"] = "needle\n" })
  local p = plan(engine, query(dir))
  local triggered = false
  local group = vim.api.nvim_create_augroup("SearchReplaceTestWrite", { clear = true })
  resources[#resources + 1] = function()
    vim.api.nvim_del_augroup_by_id(group)
  end
  vim.api.nvim_create_autocmd("BufWritePre", {
    group = group,
    pattern = dir .. "/*",
    callback = function()
      triggered = true
    end,
  })
  assert(engine:apply(p, select_all(p)))
  eq(false, triggered)
  eq("replacement\n", read(dir .. "/sample.txt"))
end)

test("invalid regex reports an error and cancellation drops old results", function()
  local dir, engine = fixture({ ["sample.txt"] = "needle\n" })
  local result, err = await(function(cb)
    engine:search(query(dir, { search = "(", regex = true }), cb)
  end)
  assert(not result and err ~= "")
  local old_callback = false
  engine:search(query(dir), function()
    old_callback = true
  end)
  local latest = await(function(cb)
    engine:search(query(dir, { search = "absent" }), cb)
  end)
  eq(0, #latest.entries)
  eq(false, old_callback)
end)

test("long lines are preserved and preview alone never writes", function()
  local original = ("a"):rep(500) .. "needle" .. ("b"):rep(500) .. "\n"
  local dir, engine = fixture({ ["sample.txt"] = original })
  local p = plan(engine, query(dir))
  eq(1006, #p.entries[1].text)
  eq(original, read(dir .. "/sample.txt"))
end)

local function ui_buf(name)
  return vim.fn.bufnr("search-replace://" .. name)
end

local function displayed(text)
  local buf = ui_buf("results")
  if buf < 0 then
    return false
  end
  return table.concat(vim.api.nvim_buf_get_lines(buf, 0, -1, false), "\n"):find(text, 1, true) ~= nil
end

local function preview_lines(buf)
  local result = {}
  for _, mark in ipairs(vim.api.nvim_buf_get_extmarks(buf, -1, 0, -1, { details = true })) do
    for _, line in ipairs(mark[4].virt_lines or {}) do
      local chunks = {}
      for _, chunk in ipairs(line) do
        chunks[#chunks + 1] = chunk[1]
      end
      result[#result + 1] = table.concat(chunks)
    end
  end
  return result
end

test("typing refreshes source previews for every selected line without writing", function()
  local dir = fixture({ ["sample.txt"] = "needle one\nneedle two\n" })
  local editor = vim.api.nvim_get_current_win()
  local ui = require("search_replace")
  ui.open({ cwd = dir, search = "needle" })
  assert(vim.wait(5000, function()
    return displayed("sample.txt")
  end, 10))
  eq(dir .. "/sample.txt", vim.api.nvim_buf_get_name(vim.api.nvim_win_get_buf(editor)))
  local replace_buf = ui_buf("replace")
  vim.api.nvim_set_current_win(vim.fn.bufwinid(replace_buf))
  vim.api.nvim_buf_set_lines(replace_buf, 0, -1, false, { "updated" })
  local source = vim.fn.bufnr(dir .. "/sample.txt")
  assert(
    vim.wait(5000, function()
      return vim.deep_equal({ "+ updated one", "+ updated two" }, preview_lines(source))
    end, 10),
    "Source preview did not follow the replacement field"
  )
  eq(replace_buf, vim.api.nvim_get_current_buf())
  eq(false, vim.bo[source].modified)
  eq("needle one\nneedle two\n", read(dir .. "/sample.txt"))
  local results = ui_buf("results")
  vim.api.nvim_set_current_win(vim.fn.bufwinid(results))
  for row, line in ipairs(vim.api.nvim_buf_get_lines(results, 0, -1, false)) do
    if line:find("1: ", 1, true) then
      vim.api.nvim_win_set_cursor(0, { row, 0 })
      vim.fn.maparg("<Space>", "n", false, true).callback()
      break
    end
  end
  eq({ "+ updated two" }, preview_lines(source))
  vim.api.nvim_set_current_win(vim.fn.bufwinid(replace_buf))
  vim.api.nvim_buf_set_lines(replace_buf, 0, -1, false, { "newer" })
  assert(
    vim.wait(5000, function()
      return vim.deep_equal({ "+ newer two" }, preview_lines(source))
    end, 10),
    "Excluded lines reappeared in the live preview"
  )
  vim.api.nvim_buf_set_lines(ui_buf("search"), 0, -1, false, { "" })
  assert(vim.wait(1000, function()
    return #preview_lines(source) == 0
  end, 10))
  ui.close()
  vim.wait(100)
end)

test("native result cursor movement previews files and retains the chosen file while typing", function()
  local dir = fixture({ ["a.txt"] = "needle\n", ["b.txt"] = "needle\n" })
  local editor = vim.api.nvim_get_current_win()
  local ui = require("search_replace")
  ui.open({ cwd = dir, search = "needle" })
  assert(vim.wait(5000, function()
    return displayed("b.txt")
  end, 10))
  local buf = ui_buf("results")
  local win = vim.fn.bufwinid(buf)
  vim.api.nvim_set_current_win(win)
  for row, line in ipairs(vim.api.nvim_buf_get_lines(buf, 0, -1, false)) do
    if line:find("b.txt", 1, true) then
      vim.api.nvim_win_set_cursor(win, { row, 0 })
      break
    end
  end
  vim.api.nvim_exec_autocmds("CursorMoved", { buffer = buf })
  eq(dir .. "/b.txt", vim.api.nvim_buf_get_name(vim.api.nvim_win_get_buf(editor)))
  eq(win, vim.api.nvim_get_current_win())
  vim.api.nvim_set_current_win(vim.fn.bufwinid(ui_buf("replace")))
  vim.api.nvim_buf_set_lines(ui_buf("replace"), 0, -1, false, { "latest" })
  local source = vim.fn.bufnr(dir .. "/b.txt")
  assert(vim.wait(5000, function()
    return vim.deep_equal({ "+ latest" }, preview_lines(source))
  end, 10))
  eq(dir .. "/b.txt", vim.api.nvim_buf_get_name(vim.api.nvim_win_get_buf(editor)))
  eq({}, preview_lines(vim.fn.bufnr(dir .. "/a.txt")))
  ui.close()
  vim.wait(100)
end)

test("replacement opens changed files and quickfix excludes skipped matches", function()
  local dir = fixture({ ["a.txt"] = "needle\n", ["b.txt"] = "needle\n", ["c.txt"] = "needle\n" })
  local editor = vim.api.nvim_get_current_win()
  local ui = require("search_replace")
  ui.open({ cwd = dir, search = "needle" })
  assert(vim.wait(5000, function()
    return displayed("c.txt")
  end, 10))
  vim.api.nvim_buf_set_lines(ui_buf("replace"), 0, -1, false, { "done" })
  assert(vim.wait(5000, function()
    return displayed("done")
  end, 10))
  local results = ui_buf("results")
  vim.api.nvim_set_current_win(vim.fn.bufwinid(results))
  for row, line in ipairs(vim.api.nvim_buf_get_lines(results, 0, -1, false)) do
    if line:find("c.txt", 1, true) then
      vim.api.nvim_win_set_cursor(0, { row, 0 })
      vim.fn.maparg("<Space>", "n", false, true).callback()
      break
    end
  end
  vim.api.nvim_set_current_win(vim.fn.bufwinid(ui_buf("replace")))
  local apply = vim.fn.maparg("<localleader>sa", "n", false, true).callback
  local original_select = vim.ui.select
  resources[#resources + 1] = function()
    vim.ui.select = original_select
  end
  vim.fn.setqflist({}, " ", { title = "Previous list", items = {} })
  vim.ui.select = function(_, _, done)
    done("Cancel")
  end
  apply()
  eq("Previous list", vim.fn.getqflist({ title = 0 }).title)
  eq("needle\n", read(dir .. "/a.txt"))
  vim.ui.select = function(items, _, done)
    done(items[1])
  end
  apply()
  vim.ui.select = original_select
  eq("done\n", read(dir .. "/a.txt"))
  eq("done\n", read(dir .. "/b.txt"))
  eq("needle\n", read(dir .. "/c.txt"))
  eq(editor, vim.api.nvim_get_current_win())
  eq(dir .. "/a.txt", vim.api.nvim_buf_get_name(0))
  local locations = vim.fn.getqflist()
  eq(2, #locations)
  eq("SearchReplace: needle", vim.fn.getqflist({ title = 0 }).title)
  eq(dir .. "/a.txt", vim.api.nvim_buf_get_name(locations[1].bufnr))
  eq(dir .. "/b.txt", vim.api.nvim_buf_get_name(locations[2].bufnr))
  eq("done", locations[1].text)
  assert(vim.wait(5000, function()
    return displayed("c.txt") and not displayed("a.txt")
  end, 10))
  eq(dir .. "/a.txt", vim.api.nvim_buf_get_name(vim.api.nvim_win_get_buf(editor)))
  vim.cmd("cnext")
  eq(dir .. "/b.txt", vim.api.nvim_buf_get_name(0))
  ui.close()
  vim.wait(100)
end)

test("sidebar docks, searches as fields change, resizes, and closes cleanly", function()
  local dir = fixture({ ["sample.txt"] = "needle\n" })
  local ui = require("search_replace")
  local windows_before = #vim.api.nvim_list_wins()
  ui.open({ cwd = dir, search = "needle" })
  assert(
    vim.wait(5000, function()
      return displayed("sample.txt")
    end, 10),
    "UI search did not render"
  )
  local host = vim.fn.bufwinid(ui_buf("sidebar"))
  eq("", vim.api.nvim_win_get_config(host).relative)
  eq(0, vim.api.nvim_win_get_position(host)[2])
  local replace_buf = ui_buf("replace")
  vim.api.nvim_buf_set_lines(replace_buf, 0, -1, false, { "new-value" })
  assert(
    vim.wait(5000, function()
      return displayed("new-value")
    end, 10),
    "UI preview did not update"
  )
  eq("needle\n", read(dir .. "/sample.txt"))
  vim.api.nvim_win_set_width(host, 50)
  vim.api.nvim_exec_autocmds("WinResized", {})
  vim.wait(150)
  ui.close()
  vim.wait(100)
  eq(windows_before, #vim.api.nvim_list_wins())
  ui.open({ cwd = dir })
  assert(vim.wait(3000, function()
    return ui_buf("replace") >= 0
  end, 10))
  vim.wait(100)
  eq({ "new-value" }, vim.api.nvim_buf_get_lines(ui_buf("replace"), 0, -1, false))
  ui.close()
  vim.wait(100)
end)

test("sidebar replacement requires confirmation", function()
  local dir = fixture({ ["sample.txt"] = "needle\n" })
  local ui = require("search_replace")
  ui.open({ cwd = dir, search = "needle" })
  assert(vim.wait(5000, function()
    return displayed("sample.txt")
  end, 10))
  vim.api.nvim_buf_set_lines(ui_buf("replace"), 0, -1, false, { "confirmed" })
  assert(vim.wait(5000, function()
    return displayed("confirmed")
  end, 10))
  local select = vim.ui.select
  local callback
  vim.api.nvim_buf_call(ui_buf("replace"), function()
    callback = vim.fn.maparg("<localleader>sa", "n", false, true).callback
  end)
  assert(type(callback) == "function", "Replace key is missing")
  vim.ui.select = function(_, _, done)
    done("Cancel")
  end
  callback()
  eq("needle\n", read(dir .. "/sample.txt"))
  vim.ui.select = function(items, _, done)
    done(items[1])
  end
  callback()
  vim.ui.select = select
  eq("confirmed\n", read(dir .. "/sample.txt"))
  ui.close()
  vim.wait(100)
end)

test("closing before the initial render leaves no orphan windows", function()
  local dir = fixture({ ["sample.txt"] = "needle\n" })
  local ui = require("search_replace")
  local before = #vim.api.nvim_list_wins()
  local buffers = #vim.api.nvim_list_bufs()
  ui.open({ cwd = dir, search = "needle" })
  ui.close()
  vim.wait(300)
  eq(before, #vim.api.nvim_list_wins())
  eq(buffers, #vim.api.nvim_list_bufs())
end)

test("a queued layout update is harmless after the sidebar closes", function()
  local dir = fixture({ ["sample.txt"] = "needle\n" })
  local ui, n = require("search_replace"), require("nui-components")
  local create, renderer = n.create_renderer, nil
  resources[#resources + 1] = function() n.create_renderer = create end
  n.create_renderer = function(opts)
    renderer = create(opts)
    return renderer
  end
  ui.open({ cwd = dir, search = "needle" })
  n.create_renderer = create
  assert(vim.wait(5000, function() return displayed("sample.txt") end, 10))
  -- Deliver the pending redraw deterministically, after its host window is gone.
  local layout, options = renderer.layout, renderer:get_layout_options()
  ui.close()
  local before = vim.api.nvim_list_wins()
  layout:update(options)
  eq(before, vim.api.nvim_list_wins())
end)

test("Tab navigation reaches fields and file scope uses the editor buffer", function()
  local dir = fixture({ ["one.txt"] = "needle\n", ["two.txt"] = "needle\n" })
  vim.cmd("edit " .. vim.fn.fnameescape(dir .. "/one.txt"))
  local ui = require("search_replace")
  ui.open({ cwd = dir, search = "needle" })
  assert(vim.wait(5000, function()
    return displayed("two.txt")
  end, 10))
  local visited = {}
  for _ = 1, 12 do
    local buf = vim.api.nvim_get_current_buf()
    visited[vim.api.nvim_buf_get_name(buf)] = true
    local callback = vim.fn.maparg("<Tab>", "n", false, true).callback
    assert(type(callback) == "function", "A sidebar widget has no Tab mapping")
    callback()
    vim.wait(20)
  end
  assert(visited["search-replace://search"] and visited["search-replace://replace"])
  local callback = vim.fn.maparg("<Tab>", "n", false, true).callback
  callback()
  ui.open({ file = true, cwd = dir })
  assert(vim.wait(5000, function()
    return displayed("one.txt")
  end, 10))
  eq(false, displayed("two.txt"))
  ui.close()
  vim.wait(100)
end)

test("closing the editor first still allows the sidebar to close", function()
  local dir = fixture({ ["sample.txt"] = "needle\n" })
  local ui = require("search_replace")
  local editor = vim.api.nvim_get_current_win()
  ui.open({ cwd = dir, search = "needle" })
  assert(vim.wait(5000, function()
    return displayed("sample.txt")
  end, 10))
  vim.api.nvim_win_close(editor, true)
  ui.close()
  vim.wait(100)
  eq(1, #vim.api.nvim_list_wins())
end)

test("closing during mount cancels pending field writes", function()
  local dir = fixture({ ["sample.txt"] = "needle\n" })
  local ui = require("search_replace")
  local windows, buffers = #vim.api.nvim_list_wins(), #vim.api.nvim_list_bufs()
  ui.open({ cwd = dir, search = "needle" })
  vim.schedule(ui.close)
  vim.wait(300)
  eq(windows, #vim.api.nvim_list_wins())
  eq(buffers, #vim.api.nvim_list_bufs())
end)

local function sidebar_text()
  local text = {}
  for _, win in ipairs(vim.api.nvim_list_wins()) do
    local buf = vim.api.nvim_win_get_buf(win)
    if vim.api.nvim_buf_get_name(buf):sub(1, 17) == "search-replace://" then
      vim.list_extend(text, vim.api.nvim_buf_get_lines(buf, 0, -1, false))
    end
  end
  return table.concat(text, "\n")
end

local function wait_for(fn, message)
  assert(vim.wait(5000, fn, 10), message or "sidebar did not reach the expected state")
end

local function press(key, mode, name)
  local mapping
  vim.api.nvim_buf_call(ui_buf(name or "search"), function()
    mapping = vim.fn.maparg(key, mode or "n", false, true)
  end)
  assert(type(mapping.callback) == "function", "Missing sidebar mapping: " .. key)
  mapping.callback()
end

test("UX keeps register insertion native and exposes local-leader apply", function()
  local dir = fixture({ ["sample.txt"] = "needle\n" })
  require("search_replace").open({ cwd = dir, search = "needle" })
  wait_for(function()
    return displayed("sample.txt")
  end)
  vim.api.nvim_buf_call(ui_buf("search"), function()
    for _, mode in ipairs({ "i", "n" }) do
      local mapping = vim.fn.maparg("<C-r>", mode, false, true)
      assert(mapping.buffer ~= 1, "Ctrl-r must retain its native behavior")
    end
    local mapping = vim.fn.maparg("<localleader>sa", "n", false, true)
    assert(mapping.buffer == 1 and mapping.desc, "Apply must be discoverable and buffer-local")
  end)
end)

test("UX shows retained file scope and actual path after reopening", function()
  local dir = fixture({ ["one.txt"] = "needle\n", ["two.txt"] = "needle\n" })
  local old_root = _G.LazyVim
  _G.LazyVim = {
    root = function()
      return dir
    end,
  }
  resources[#resources + 1] = function()
    _G.LazyVim = old_root
  end
  vim.cmd("edit " .. vim.fn.fnameescape(dir .. "/one.txt"))
  local ui = require("search_replace")
  ui.open({ file = true, search = "needle" })
  wait_for(function()
    return displayed("one.txt")
  end)
  assert(sidebar_text():find("File: " .. dir .. "/one.txt", 1, true), "Active scope must name the file")
  ui.close()
  vim.wait(100)
  ui.toggle()
  wait_for(function()
    return displayed("one.txt")
  end)
  assert(sidebar_text():find("File: " .. dir .. "/one.txt", 1, true), "Restored scope must retain its label")
  eq(false, displayed("two.txt"))
end)

test("UX preserves excluded rows when preserve-case changes", function()
  local dir = fixture({ ["sample.txt"] = "needle one\nneedle two\n" })
  require("search_replace").open({ cwd = dir, search = "needle" })
  wait_for(function()
    return displayed("sample.txt")
  end)
  vim.api.nvim_buf_set_lines(ui_buf("replace"), 0, -1, false, { "updated" })
  wait_for(function()
    return displayed("updated")
  end)
  local results = ui_buf("results")
  vim.api.nvim_set_current_win(vim.fn.bufwinid(results))
  for row, line in ipairs(vim.api.nvim_buf_get_lines(results, 0, -1, false)) do
    if line:find("1: ", 1, true) then
      vim.api.nvim_win_set_cursor(0, { row, 0 })
      press("<Space>", "n", "results")
      break
    end
  end
  local source = vim.fn.bufnr(dir .. "/sample.txt")
  eq({ "+ updated two" }, preview_lines(source))
  press("<A-p>")
  wait_for(function()
    return #preview_lines(source) > 0
  end)
  eq({ "+ updated two" }, preview_lines(source))
end)

test("UX describes deletion and confirms selected changed lines", function()
  local dir = fixture({ ["sample.txt"] = "needle\nneedle\n" })
  require("search_replace").open({ cwd = dir, search = "needle" })
  wait_for(function()
    return sidebar_text():find("Delete matches in 2 lines", 1, true)
  end, "An empty replacement must advertise deletion")
  local select = vim.ui.select
  resources[#resources + 1] = function()
    vim.ui.select = select
  end
  local prompt
  vim.ui.select = function(_, options, callback)
    prompt = options.prompt
    callback("Cancel")
  end
  press("<localleader>sa")
  assert(prompt:find("2 lines", 1, true) and prompt:find("1 file", 1, true), "Confirmation must name its scope")
  assert(prompt:find("Delete", 1, true), "Confirmation must identify deletion")
  prompt = nil
  vim.api.nvim_buf_set_lines(ui_buf("replace"), 0, -1, false, { "needle" })
  press("<localleader>sa")
  eq(nil, prompt)
  wait_for(function()
    return sidebar_text():find("No changes to apply", 1, true)
  end)
  press("<localleader>sa")
  eq(nil, prompt)
  eq("needle\nneedle\n", read(dir .. "/sample.txt"))
end)

test("UX collapses filters and exposes discoverable help", function()
  local dir = fixture({ ["sample.txt"] = "needle\n" })
  require("search_replace").open({ cwd = dir, search = "needle" })
  wait_for(function()
    return displayed("sample.txt")
  end)
  eq(-1, vim.fn.bufwinid(ui_buf("include")))
  press("<A-g>")
  wait_for(function()
    return vim.fn.bufwinid(ui_buf("include")) > 0
  end)
  vim.api.nvim_buf_set_lines(ui_buf("include"), 0, -1, false, { "*.txt" })
  press("<A-g>")
  wait_for(function()
    return vim.fn.bufwinid(ui_buf("include")) == -1
  end)
  press("<A-g>")
  wait_for(function()
    return vim.fn.bufwinid(ui_buf("include")) > 0
  end)
  eq({ "*.txt" }, vim.api.nvim_buf_get_lines(ui_buf("include"), 0, -1, false))
  press("?")
  wait_for(function()
    return vim.fn.bufwinid(ui_buf("help")) > 0
  end)
  local help = table.concat(vim.api.nvim_buf_get_lines(ui_buf("help"), 0, -1, false), "\n")
  assert(help:find("register", 1, true) and help:find("Ctrl-j", 1, true), "Help must explain editing and navigation")
end)

test("UX dismissing automatic preview restores the editor position", function()
  local dir = fixture({ ["original.txt"] = "first\nsecond\nthird\n", ["match.txt"] = "needle\n" })
  vim.cmd("edit " .. vim.fn.fnameescape(dir .. "/original.txt"))
  local editor, original = vim.api.nvim_get_current_win(), vim.api.nvim_get_current_buf()
  vim.api.nvim_win_set_cursor(editor, { 2, 1 })
  local ui = require("search_replace")
  ui.open({ cwd = dir, search = "needle" })
  wait_for(function()
    return displayed("match.txt")
  end)
  eq(dir .. "/match.txt", vim.api.nvim_buf_get_name(vim.api.nvim_win_get_buf(editor)))
  ui.close()
  vim.wait(100)
  eq(original, vim.api.nvim_win_get_buf(editor))
  eq({ 2, 1 }, vim.api.nvim_win_get_cursor(editor))
end)

test("UX restores cursor in an originally modified preview buffer", function()
  local contents = { "needle" }
  for index = 2, 100 do
    contents[index] = "line " .. index
  end
  local dir = fixture({ ["sample.txt"] = table.concat(contents, "\n") .. "\n" })
  vim.cmd("edit " .. vim.fn.fnameescape(dir .. "/sample.txt"))
  local original = vim.api.nvim_get_current_buf()
  vim.api.nvim_buf_set_lines(original, 99, 100, false, { "my unsaved edit" })
  vim.api.nvim_win_set_cursor(0, { 80, 1 })
  local ui = require("search_replace")
  ui.open({ cwd = dir, file = true, search = "needle" })
  wait_for(function()
    return displayed("sample.txt")
  end)
  eq({ 1, 0 }, vim.api.nvim_win_get_cursor(vim.fn.bufwinid(original)))
  ui.close()
  vim.wait(100)
  eq(original, vim.api.nvim_get_current_buf())
  eq({ 80, 1 }, vim.api.nvim_win_get_cursor(0))
  eq(true, vim.bo[original].modified)
  eq({ "my unsaved edit" }, vim.api.nvim_buf_get_lines(original, 99, 100, false))
end)

if #failures > 0 then
  io.stderr:write(string.format("%d/%d tests failed\n", #failures, total))
  vim.cmd("cquit 1")
end
print(string.format("All %d search/replace tests passed", total))
vim.cmd("qa!")
