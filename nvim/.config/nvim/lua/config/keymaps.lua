-- Keymaps are automatically loaded on the VeryLazy event
-- Default keymaps that are always set: https://github.com/LazyVim/LazyVim/blob/main/lua/lazyvim/config/keymaps.lua
-- Add any additional keymaps here

local map = vim.keymap.set

-- General
--==============================================================================

map("n", "<localleader>e", function() Snacks.explorer.open() end, { desc = "Explorer" })
map("n", "<localleader>z", function() Snacks.toggle.zoom():toggle() end, { desc = "Zoom Window" })
map("n", "<localleader>,", function() Snacks.picker.buffers() end, { desc = "Buffers" })
map("n", "<localleader>ft", function() Snacks.terminal() end, { desc = "Terminal (cwd)" })

-- The pinned Snacks snapshot predates the terminal.focus API used by LazyVim.
if not Snacks.terminal.focus then
  local function focus_terminal()
    local current = vim.b.snacks_terminal
    local term, created = Snacks.terminal.get(nil, { cwd = current and current.cwd or LazyVim.root() })
    if not term or created then
      return
    end
    if term.buf == vim.api.nvim_get_current_buf() then
      term:hide()
    else
      term:show():focus()
    end
  end

  map({ "n", "t" }, "<C-/>", focus_terminal, { desc = "Terminal (Root Dir)" })
  map({ "n", "t" }, "<C-_>", focus_terminal, { desc = "which_key_ignore" })
end

--==============================================================================
-- Git
--==============================================================================

map("n", "<localleader>g", "", { desc = "Git" })
map("n", "<localleader>gh", "<cmd>Gdiffsplit<cr>", { desc = "Git horizontal diff split" })
map("n", "<localleader>gc", "<cmd>Git commit<cr>", { desc = "Git commit" })
map("n", "<localleader>gv", "<cmd>Gvdiffsplit<cr>", { desc = "Git vertical diff split" })
map("n", "<localleader>gb", function() Snacks.picker.git_branches() end, { desc = "Git branches" })
map("n", "<localleader>gd", function() Snacks.picker.git_diff() end, { desc = "Git diff (hunks)" })
map("n", "<localleader>gl", function() Snacks.picker.git_log() end, { desc = "Git log" })
map("n", "<localleader>gL", function() Snacks.picker.git_log_file() end, { desc = "Git log file" })
map("n", "<localleader>gp", "<cmd>Git pull<cr>", { desc = "Git pull" })
map("n", "<localleader>gP", "<cmd>Git push<cr>", { desc = "Git push" })
map("n", "<localleader>gs", "<cmd>G<cr>", { desc = "Git status" })
map("n", "<localleader>gS", function() Snacks.picker.git_stash() end, { desc = "Git stash" })

--==============================================================================
-- Fuzzy Finding
--==============================================================================

map("n", "<localleader>f", "", { desc = "Fuzzy Find" })
map("n", "<localleader>fe", function() Snacks.explorer.open() end, { desc = "Explorer" })
map("n", "<localleader>ff", function() Snacks.picker.files() end, { desc = "Find files" })
map("n", "<localleader>fr", function() Snacks.picker.recent() end, { desc = "Recent files" })
map("n", "<localleader>fs", function() Snacks.picker.grep() end, { desc = "Find string" })
map("v", "<localleader>fs", function() Snacks.picker.grep_word() end, { desc = "Find selection" })
map("n", "<localleader>f/", function() Snacks.picker.search_history() end, { desc = "Search history" })
map("n", "<localleader>fT", "<cmd>TodoTelescope<cr>", { desc = "Find todos" })

--==============================================================================
-- Help and Info
--==============================================================================

map("n", "<localleader>h", "", { desc = "Help and Info" })
map("n", "<localleader>hh", function() Snacks.picker.help() end, { desc = "Help Pages" })
map("n", "<localleader>hH", function() Snacks.picker.highlights() end, { desc = "Highlights" })
map("n", "<localleader>hi", function() Snacks.picker.icons() end, { desc = "Icons" })
map("n", "<localleader>hj", function() Snacks.picker.jumps() end, { desc = "Jumps" })
map("n", "<localleader>hk", function() Snacks.picker.keymaps() end, { desc = "Keymaps" })
map("n", "<localleader>hl", function() Snacks.picker.loclist() end, { desc = "Location List" })
map("n", "<localleader>hm", function() Snacks.picker.marks() end, { desc = "Marks" })
map("n", "<localleader>hM", function() Snacks.picker.man() end, { desc = "Man Pages" })
map("n", "<localleader>hp", function() Snacks.picker.lazy() end, { desc = "Search for Plugin Spec" })
map("n", "<localleader>hq", function() Snacks.picker.qflist() end, { desc = "Quickfix List" })
map("n", "<localleader>hR", function() Snacks.picker.resume() end, { desc = "Resume" })
map("n", "<localleader>hu", function() Snacks.picker.undo() end, { desc = "Undo History" })

--==============================================================================
-- Search and Replace (Spectre)
--==============================================================================

map("n", "<localleader>s", "", { desc = "Search and Replace" })
map("n", "<localleader>sc", function() Snacks.picker.commands() end, { desc = "Commands" })
map("n", "<localleader>ss", function() Snacks.picker.search_history() end, { desc = "Search history" })
map("n", "<localleader>sr", function() require("search_replace").toggle() end, { desc = "Search and replace sidebar" })
map("n", "<localleader>sw", function() require("search_replace").open({ word = true }) end, { desc = "Search current word" })
map("x", "<localleader>sw", "<Esc><cmd>SearchReplace selection<cr>", { desc = "Search selection" })
map("n", "<localleader>sf", function() require("search_replace").open({ file = true }) end, { desc = "Search current file" })
map("n", "<localleader>sR", function() require("spectre").toggle() end, { desc = "Original Spectre panel" })

-- Add a localleader keymap to remove empty lines with confirmation on the visually selected files
map("v", "<localleader>r", function() vim.cmd("'<,'>s/^\\s*$\\n//gc") end, { desc = "Remove empty lines (selection)" })

--==============================================================================
if vim.fn.isdirectory(vim.g.obsidian_vault) == 1 then
-- Obsidian
--==============================================================================

map("n", "<localleader>mn", "<cmd>ObsidianNew<cr>", { desc = "Create new Obsidian note" })
map("n", "<localleader>ms", "<cmd>ObsidianSearch<cr>", { desc = "Search in Obsidian" })
map("n", "<localleader>mt", "<cmd>ObsidianToday<cr>", { desc = "Open today's note in Obsidian" })
map("n", "<localleader>mg", "<cmd>ObsidianTags<cr>", { desc = "Show tags in Obsidian" })
map("n", "<localleader>mo", "<cmd>ObsidianOpen<cr>", { desc = "Open Obsidian vault" })
map("n", "<localleader>ml", "<cmd>ObsidianLink<cr>", { desc = "Create a link in Obsidian" })
map("n", "<localleader>mb", "<cmd>ObsidianBacklinks<cr>", { desc = "Show backlinks in Obsidian" })
map("n", "<localleader>mr", "<cmd>ObsidianRename<cr>", { desc = "Rename current note in Obsidian" })
map("n", "<localleader>mc", "<cmd>ObsidianCheck<cr>", { desc = "Run checks in Obsidian" })
map("n", "<localleader>mf", "<cmd>ObsidianFollow<cr>", { desc = "Follow link under cursor in Obsidian" })
map("n", "<localleader>mi", "<cmd>e 00\\ Inbox/<cr>", { desc = "Open Obsidian Inbox" })

-- PARA Project Searchers (using Snacks.picker for stability on NVIM dev)
local vault_path = vim.g.obsidian_vault
local projects = { "CRA", "Galileo", "Metrics", "Prompts", "Learning", "Visionaries" }
map("n", "<localleader>mjc", function() Snacks.picker.files({ cwd = vault_path .. "/20 Projects/CRA" }) end, { desc = "Search CRA Notes" })
map("n", "<localleader>mjg", function() Snacks.picker.files({ cwd = vault_path .. "/20 Projects/Galileo" }) end, { desc = "Search Galileo Notes" })
map("n", "<localleader>mjm", function() Snacks.picker.files({ cwd = vault_path .. "/20 Projects/Metrics" }) end, { desc = "Search Metrics Notes" })
map("n", "<localleader>mjp", function() Snacks.picker.files({ cwd = vault_path .. "/20 Projects/Prompts" }) end, { desc = "Search AI Prompts" })
map("n", "<localleader>mjl", function() Snacks.picker.files({ cwd = vault_path .. "/20 Projects/Learning" }) end, { desc = "Search Learning Notes" })
map("n", "<localleader>mjv", function() Snacks.picker.files({ cwd = vault_path .. "/20 Projects/Visionaries" }) end, { desc = "Search Visionaries Notes" })

-- PARA Project Note Creation
map("n", "<localleader>mcc", ":ObsidianNew 20\\ Projects/CRA/", { desc = "Create note in CRA" })
map("n", "<localleader>mcg", ":ObsidianNew 20\\ Projects/Galileo/", { desc = "Create note in Galileo" })
map("n", "<localleader>mcm", ":ObsidianNew 20\\ Projects/Metrics/", { desc = "Create note in Metrics" })
map("n", "<localleader>mcp", ":ObsidianNew 20\\ Projects/Prompts/", { desc = "Create note in Prompts" })
map("n", "<localleader>mcl", ":ObsidianNew 20\\ Projects/Learning/", { desc = "Create note in Learning" })
map("n", "<localleader>mcv", ":ObsidianNew 20\\ Projects/Visionaries/", { desc = "Create note in Visionaries" })

-- Move note to project
vim.api.nvim_create_user_command("ObsidianMove", function(opts)
  local target = opts.args
  local current_file = vim.api.nvim_buf_get_name(0)
  local filename = vim.fn.fnamemodify(current_file, ":t")
  local new_path = vault_path .. "/20 Projects/" .. target .. "/" .. filename

  if vim.bo.modified or not vim.tbl_contains(projects, target)
    or filename == "" or vim.uv.fs_stat(new_path) or not vim.startswith(current_file, vault_path .. "/") then
    vim.notify("Save the note first and check that the destination is free.", vim.log.levels.WARN)
    return
  end
  local ok, err = vim.uv.fs_rename(current_file, new_path)
  if not ok then return vim.notify(err, vim.log.levels.ERROR) end
  vim.api.nvim_buf_set_name(0, new_path)
end, {
  nargs = 1,
  complete = function() return projects end
})
map("n", "<localleader>mv", ":ObsidianMove ", { desc = "Move note to Project" })

--==============================================================================
end
-- Code Actions and Diagnostics
--==============================================================================

map("n", "<localleader>c", "", { desc = "Code actions" })
map("n", "<localleader>cd", "", { desc = "diagnostics" })

local virtual_text_enabled = true
local function toggle_virtual_text()
  virtual_text_enabled = not virtual_text_enabled
  vim.diagnostic.config({
    virtual_text = virtual_text_enabled,
  })
  if virtual_text_enabled then
    print("Virtual Text: Enabled")
  else
    print("Virtual Text: Disabled")
  end
end

map("n", "<leader>uv", toggle_virtual_text, { desc = "Toggle virtual text" })
map("n", "<localleader>co", "<cmd>Telescope lsp_definitions<CR>", { desc = "Definitions" })
map("n", "<localleader>cv", "<cmd>vsplit | Telescope lsp_definitions<CR>", { desc = "Definitions in vertical split" })
map("n", "<localleader>ch", "<cmd>split | Telescope lsp_definitions<CR>", { desc = "Definitions in horizontal split" })

--==============================================================================
-- GitHub Copilot
--==============================================================================

-- Toggle only inline completions. Chat and the authentication client stay available.
local function copilot_suggestions(enabled)
  local opts = require("copilot.config").suggestion
  if opts.enabled == enabled then return end

  local suggestion = require("copilot.suggestion")
  local client = require("copilot.client").get()
  local function update_keys(action)
    for buf in pairs(client and client.attached_buffers or {}) do
      action(buf)
    end
  end

  -- Copilot only tears down its autocmds and mappings while enabled.
  if not enabled then
    suggestion.dismiss()
    suggestion.teardown()
    update_keys(suggestion.unset_keymap)
  end
  opts.enabled = enabled
  opts.auto_trigger = enabled
  if enabled then
    suggestion.setup()
    update_keys(suggestion.set_keymap)
  end
end

map("n", "<localleader>a", "", { desc = "GitHub Copilot" })
map("n", "<localleader>ad", function() copilot_suggestions(false) end, { desc = "Copilot: disable inline suggestions" })
map("n", "<localleader>ae", function() copilot_suggestions(true) end, { desc = "Copilot: enable inline suggestions" })
