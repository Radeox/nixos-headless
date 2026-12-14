local map = vim.keymap.set

-- Save file (normal, insert, visual)
map({ "n", "i", "v" }, "<C-s>", "<cmd>w<cr>", { desc = "Save file" })

-- Clear search highlight
map("n", "<Esc>", "<cmd>noh<cr>", { desc = "Clear search highlight" })

-- Buffer navigation & closing
map("n", "<Tab>", "<cmd>bnext<cr>", { desc = "Next buffer" })
map("n", "<S-Tab>", "<cmd>bprevious<cr>", { desc = "Previous buffer" })
map("n", "<C-q>", function()
  Snacks.bufdelete()
end, { desc = "Close buffer" })
map("n", "<Leader>bd", function()
  Snacks.bufdelete()
end, { desc = "Delete buffer" })
map("n", "<Leader>bo", function()
  Snacks.bufdelete.other()
end, { desc = "Delete other buffers" })

-- Window navigation
map("n", "<A-Up>", "<C-w>k", { desc = "Move to upper window" })
map("n", "<A-Right>", "<C-w>l", { desc = "Move to right window" })
map("n", "<A-Down>", "<C-w>j", { desc = "Move to lower window" })
map("n", "<A-Left>", "<C-w>h", { desc = "Move to left window" })

-- Snacks pickers & explorer
map("n", "<C-Space>", function()
  Snacks.picker.smart()
end, { desc = "Find files (smart)" })
map("n", "<C-S-Space>", function()
  Snacks.picker.recent()
end, { desc = "Recent files" })
map("n", "<C-S-r>", function()
  Snacks.picker.grep()
end, { desc = "Grep files" })
map("n", "<C-b>", function()
  Snacks.explorer()
end, { desc = "Toggle explorer" })

-- Leader find shortcuts
map("n", "<Leader>ff", function()
  Snacks.picker.files()
end, { desc = "Find files" })
map("n", "<Leader>fg", function()
  Snacks.picker.grep()
end, { desc = "Live grep" })
map("n", "<Leader>fb", function()
  Snacks.picker.buffers()
end, { desc = "Buffers" })
map("n", "<Leader>fr", function()
  Snacks.picker.recent()
end, { desc = "Recent files" })
map("n", "<Leader>fh", function()
  Snacks.picker.help()
end, { desc = "Help tags" })

-- Manual format
map({ "n", "v" }, "<Leader>lf", function()
  require("conform").format({ async = true, lsp_format = "fallback" })
end, { desc = "Format buffer" })
