-- Buffer-local picker conventions and the transient help window live here.
-- Call attach(widget) after NUI mounts a widget; close() disposes help without
-- affecting the search session. Actions never depend on a particular engine.
local M = {}
local api = vim.api

function M.new(actions)
  local self = {}

  function self:close_help()
    local help = self.help
    if not help then
      return
    end
    self.help = nil
    help:unmount()
    if actions.active() and api.nvim_win_is_valid(self.help_origin) then
      api.nvim_set_current_win(self.help_origin)
      vim.schedule(function()
        if actions.active() and api.nvim_get_current_win() == self.help_origin then
          vim.cmd("stopinsert")
        end
      end)
    end
  end

  function self:show_help()
    if self.help then
      self:close_help()
      return
    end
    local leader = vim.g.maplocalleader or "\\"
    local lines = {
      actions.scope(),
      "",
      "Ctrl-j / Ctrl-n / Down   Next result",
      "Ctrl-k / Ctrl-p / Up     Previous result",
      "Enter                   Open result / toggle file",
      "h / l in results        Collapse / expand or open",
      "Space in results        Include or exclude matching lines",
      "Tab / Shift-Tab         Next / previous control",
      "Alt-l / Alt-f           Focus results / search",
      leader .. "sa (normal mode)        Apply selected changes",
      "Alt-g                   Show / hide file filters",
      "Alt-c / Alt-w / Alt-r    Match case / whole word / regex",
      "Alt-h / Alt-p           Hidden files / preserve case",
      "? (normal mode)         Show / hide this help",
      "Esc in insert mode      Return to normal mode",
      "Esc / q in normal mode  Close the sidebar",
      "Ctrl-c                  Close from either mode",
      "Ctrl-r in insert mode   Insert a register (native)",
      "",
      "Selections are matching lines, including all matches on each line.",
      "An empty replacement deletes matches; apply always asks first.",
      "Regex captures: $1-$9; $$ inserts a literal dollar sign.",
    }
    self.help_origin = api.nvim_get_current_win()
    vim.cmd("stopinsert")
    self.help = require("nui.popup")({
      enter = true,
      relative = "editor",
      position = "50%",
      size = { width = math.min(78, vim.o.columns - 4), height = math.min(#lines, vim.o.lines - 4) },
      zindex = 80,
      border = { style = "rounded", text = { top = " Search & replace help ", top_align = "center" } },
      buf_options = { buftype = "nofile", bufhidden = "wipe", swapfile = false, filetype = "search_replace_help" },
      win_options = { wrap = false, number = false, relativenumber = false },
    })
    self.help:mount()
    api.nvim_buf_set_name(self.help.bufnr, "search-replace://help")
    api.nvim_buf_set_lines(self.help.bufnr, 0, -1, false, lines)
    vim.bo[self.help.bufnr].modifiable = false
    for _, key in ipairs({ "<Esc>", "q", "?" }) do
      vim.keymap.set("n", key, function()
        self:close_help()
      end, { buffer = self.help.bufnr, silent = true, desc = "Search: close help" })
    end
    vim.keymap.set({ "n", "i" }, "<C-c>", function()
      self:close_help()
    end, { buffer = self.help.bufnr, silent = true, desc = "Search: close help" })
  end

  function self:attach(widget)
    local id = widget:get_id()
    local input = id == "search-replace-search"
      or id == "search-replace-replace"
      or id == "search-replace-include"
      or id == "search-replace-exclude"
    local results = id == "search-replace-results"
    local function map(mode, key, handler, desc)
      vim.keymap.set(mode, key, function()
        if actions.active() then
          handler()
        end
      end, { buffer = widget.bufnr, silent = true, desc = "Search: " .. desc })
    end
    map("n", "<Esc>", actions.close, "close sidebar")
    map("n", "q", actions.close, "close sidebar")
    map({ "n", "i" }, "<C-c>", actions.close, "close sidebar")
    map("n", "<localleader>sa", actions.apply, "apply selected changes")
    map("n", "?", function()
      self:show_help()
    end, "help")
    map({ "n", "i" }, "<A-g>", actions.filters, "toggle file filters")
    map({ "n", "i" }, "<A-l>", actions.focus_results, "focus results")
    map({ "n", "i" }, "<A-f>", actions.focus_search, "focus search")
    for _, key in ipairs({ "<C-j>", "<C-n>", "<Down>" }) do
      map({ "n", "i" }, key, function()
        actions.navigate("next")
      end, "next result")
    end
    for _, key in ipairs({ "<C-k>", "<C-p>", "<Up>" }) do
      map({ "n", "i" }, key, function()
        actions.navigate("prev")
      end, "previous result")
    end
    if input or results then
      map({ "n", "i" }, "<CR>", function()
        actions.confirm(input)
      end, "open result or toggle file")
      map("n", "j", function()
        actions.navigate("next")
      end, "next result")
      map("n", "k", function()
        actions.navigate("prev")
      end, "previous result")
    end
    if results then
      map("n", "h", actions.collapse, "collapse file")
      map("n", "l", actions.expand, "expand file or open result")
    end
  end

  function self:close()
    self:close_help()
  end

  return self
end

return M
