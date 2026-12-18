return {
  "neovim/nvim-lspconfig",
  event = { "BufReadPre", "BufNewFile" },
  dependencies = { "saghen/blink.cmp" },
  config = function()
    local capabilities = require("blink.cmp").get_lsp_capabilities()
    local function setup_lsp(name, opts)
      local defaults = vim.lsp.config[name]
      local cmd = opts and opts.cmd or (defaults and defaults.cmd)
      if type(cmd) ~= "table" or vim.fn.executable(cmd[1]) ~= 1 then return end
      vim.lsp.config(name, vim.tbl_deep_extend("force", {capabilities = capabilities}, opts or {}))
      vim.lsp.enable(name)
    end
    -- Key mappings for LSP-related actions, integrated with Telescope and additional keybindings
    local on_attach = function(client, bufnr)
      local opts = { noremap = true, silent = true, buffer = bufnr }

      -- Enable inlay hints if the LSP supports it
      if client.server_capabilities.inlayHintProvider then
        vim.lsp.inlay_hint.enable(true, { bufnr = bufnr })
      end
      -- LSP navigation with Telescope
      vim.keymap.set("n", "gd", "<cmd>Telescope lsp_definitions<CR>", opts) -- Go to definition
      vim.keymap.set("n", "gD", vim.lsp.buf.declaration, opts) -- Go to declaration
      vim.keymap.set("n", "gi", "<cmd>Telescope lsp_implementations<CR>", opts) -- Go to implementation
      vim.keymap.set("n", "gr", "<cmd>Telescope lsp_references<CR>", opts) -- Go to references

      -- Show hover documentation
      opts.desc = "Show documentation for what is under cursor"
      vim.keymap.set("n", "K", vim.lsp.buf.hover, opts)

      opts.desc = "See available code actions"
      vim.keymap.set({ "n", "v" }, "<leader>ca", vim.lsp.buf.code_action, opts)

      -- Smart rename
      opts.desc = "Smart rename"
      vim.keymap.set("n", "<leader>rn", vim.lsp.buf.rename, opts)

      -- Go to previous diagnostic
      opts.desc = "Go to previous diagnostic"
      vim.keymap.set("n", "[d", vim.diagnostic.goto_prev, opts)

      -- Go to next diagnostic
      opts.desc = "Go to next diagnostic"
      vim.keymap.set("n", "]d", vim.diagnostic.goto_next, opts)

      -- Restart LSP
      opts.desc = "Restart LSP"
      vim.keymap.set("n", "<leader>rs", ":LspRestart<CR>", opts)

      -- Diagnostics with Telescope
      vim.keymap.set("n", "<leader>ds", "<cmd>Telescope diagnostics<CR>", opts)
    end

    vim.api.nvim_create_autocmd("LspAttach", { callback = function(ev)
      local client = vim.lsp.get_client_by_id(ev.data.client_id)
      if client then on_attach(client, ev.buf) end
    end })

    -- Set up clangd for C++ development
    setup_lsp("clangd", {
      cmd = {
        "clangd",
        "--background-index",
        "--clang-tidy",
        "--completion-style=detailed",
        "--header-insertion=iwyu",
        "--suggest-missing-includes",
        "--query-driver=" .. (vim.fn.exepath("g++") ~= "" and vim.fn.exepath("g++") or "g++"),
      },
      capabilities = capabilities,
      filetypes = { "c", "cpp", "objc", "objcpp" },
    })

    -- Set up rust_analyzer for Rust development with inlay hints
    setup_lsp("rust_analyzer", {
      settings = {
        ["rust-analyzer"] = {
          cargo = {
            allFeatures = true,
          },
          checkOnSave = {
            command = "clippy",
          },
          inlayHints = {
            lifetimeElisionHints = {
              enable = true,
              useParameterNames = true,
            },
            bindingModeHints = { enable = true },
            closureReturnTypeHints = { enable = true },
          },
        },
      },
      capabilities = capabilities,
    })

    -- Setup CMake for C++ projects
    setup_lsp("cmake", {
      capabilities = capabilities,
    })

    setup_lsp("pyright")
    setup_lsp("ts_ls")
    setup_lsp("gopls")
    setup_lsp("jdtls")
    setup_lsp("html")
    setup_lsp("cssls")
    setup_lsp("tailwindcss")
    setup_lsp("svelte")
    setup_lsp("lua_ls", {
      settings = {
        Lua = {
          diagnostics = {
            globals = { "vim" }, -- Recognize 'vim' as a global for Neovim
          },
          completion = {
            callSnippet = "Replace",
          },
        },
      },
    })
    setup_lsp("graphql")
    setup_lsp("emmet_ls", {
      filetypes = { "html", "typescriptreact", "javascriptreact", "css", "sass", "scss", "less", "svelte" },
    })
    setup_lsp("prismals")
    setup_lsp("phpactor")
    setup_lsp("bashls")
    setup_lsp("dockerls")
    setup_lsp("yamlls")
    setup_lsp("jsonls")
    setup_lsp("vue_ls")
    setup_lsp("dartls")

    -- Diagnostic configurations
    vim.diagnostic.config({
      virtual_text = true,
      signs = true,
      update_in_insert = true,
      severity_sort = true,
    })
  end,
}
