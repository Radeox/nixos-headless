-- Native Neovim 0.12 LSP configuration
local capabilities = require("blink.cmp").get_lsp_capabilities()

vim.lsp.config("*", {
  capabilities = capabilities,
})

vim.lsp.config("lua_ls", {
  settings = {
    Lua = {
      diagnostics = {
        globals = { "vim", "Snacks" },
      },
      workspace = {
        checkThirdParty = false,
      },
      telemetry = {
        enable = false,
      },
    },
  },
})

vim.lsp.enable({
  "pyright",
  "ruff",
  "phpactor",
  "denols",
  "nil_ls",
  "lua_ls",
})

-- Buffer-local LSP keymaps on attach
vim.api.nvim_create_autocmd("LspAttach", {
  group = vim.api.nvim_create_augroup("UserLspConfig", { clear = true }),
  callback = function(ev)
    local function lmap(mode, lhs, rhs, desc)
      vim.keymap.set(mode, lhs, rhs, { buffer = ev.buf, desc = desc })
    end

    lmap("n", "gd", vim.lsp.buf.definition, "Go to definition")
    lmap("n", "gD", vim.lsp.buf.declaration, "Go to declaration")
    lmap("n", "gr", vim.lsp.buf.references, "References")
    lmap("n", "gi", vim.lsp.buf.implementation, "Go to implementation")
    lmap("n", "K", vim.lsp.buf.hover, "Hover documentation")
    lmap({ "n", "v" }, "<Leader>la", vim.lsp.buf.code_action, "Code action")
    lmap("n", "<Leader>lr", vim.lsp.buf.rename, "Rename symbol")
    lmap("n", "<Leader>ld", vim.diagnostic.open_float, "Line diagnostics")
    lmap("n", "[d", function()
      vim.diagnostic.jump({ count = -1, float = true })
    end, "Previous diagnostic")
    lmap("n", "]d", function()
      vim.diagnostic.jump({ count = 1, float = true })
    end, "Next diagnostic")
  end,
})
