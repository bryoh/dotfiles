#!/usr/bin/env python3
"""Exercise real sidebar key input with an attached Neovim UI.

Run from the dotfiles root: python3 nvim/.config/nvim/tests/search_replace_keys.py
Requires the system python3-msgpack package and installed Neovim UI dependencies.
"""
from __future__ import annotations

import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time

import msgpack


class Nvim:
    def __init__(self, cwd: Path):
        self.stderr = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            [os.environ.get("NVIM_BIN") or shutil.which("nvim") or str(Path.home() / ".local/bin/nvim"),
             "--embed", "--headless", "-u", "NONE", "-i", "NONE"],
            cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr,
            env={**os.environ, "NVIM_LOG_FILE": "/tmp/search-replace-keys.log"},
        )
        self.sequence = 0
        self.unpacker = msgpack.Unpacker(raw=False, strict_map_key=False)
        self.grids = {}
        self.request("nvim_ui_attach", 140, 50, {"rgb": True, "ext_linegrid": True})

    def request(self, method, *args):
        self.sequence += 1
        sequence = self.sequence
        self.process.stdin.write(msgpack.packb([0, sequence, method, list(args)], use_bin_type=True))
        self.process.stdin.flush()
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            for message in self.unpacker:
                if message[0] == 2 and message[1] == "redraw":
                    self.redraw(message[2])
                elif message[0] == 1 and message[1] == sequence:
                    if message[2]:
                        raise AssertionError(f"{method}: {message[2]}")
                    return message[3]
            if self.process.poll() is not None:
                self.stderr.seek(0)
                raise AssertionError(f"Neovim exited {self.process.returncode}: "
                                     + self.stderr.read().decode(errors="replace"))
            if select.select([self.process.stdout], [], [], 0.05)[0]:
                self.unpacker.feed(os.read(self.process.stdout.fileno(), 65536))
        screen = "\n".join("".join(row) for row in self.grids.get(1, []))
        raise AssertionError(f"Timed out waiting for {method}\n{screen}")

    def redraw(self, events):
        for event in events:
            for args in event[1:]:
                if event[0] == "grid_resize":
                    grid, width, height = args
                    self.grids[grid] = [[" "] * width for _ in range(height)]
                elif event[0] == "grid_clear" and args[0] in self.grids:
                    for row in self.grids[args[0]]:
                        row[:] = [" "] * len(row)
                elif event[0] == "grid_line":
                    grid, row, col, cells = args[:4]
                    for cell in cells:
                        for _ in range(cell[2] if len(cell) > 2 else 1):
                            self.grids[grid][row][col] = cell[0]
                            col += 1

    def lua(self, code, *args):
        return self.request("nvim_exec_lua", code, list(args))

    def keys(self, keys):
        self.request("nvim_input", keys)
        time.sleep(0.03)

    def wait(self, expression, description):
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            if self.lua("return " + expression):
                return
            time.sleep(0.02)
        screen = "\n".join("".join(row) for row in self.grids.get(1, []))
        raise AssertionError(f"{description}\n{screen}")

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        self.stderr.close()


def main():
    config = Path(__file__).resolve().parents[1]
    root = config.parents[2]
    with tempfile.TemporaryDirectory(prefix="search-replace-keys-") as directory:
        fixture = Path(directory).resolve()
        (fixture / "a.txt").write_text("needle one\nneedle two\n")
        (fixture / "b.txt").write_text("needle three\n")
        (fixture / "original.txt").write_text("first\noriginal cursor\nlast\n")
        nvim = Nvim(root)
        try:
            nvim.lua("""
              local config, root = ...
              local lazy = vim.fn.expand("~/.local/share/dotfiles/current/nvim/")
              if vim.fn.isdirectory(lazy) == 0 then lazy = vim.fn.stdpath("data") .. "/lazy/" end
              for _, path in ipairs({config, lazy .. "plenary.nvim", lazy .. "nvim-spectre",
                  lazy .. "nui.nvim", lazy .. "nui-components.nvim"}) do vim.opt.rtp:append(path) end
              vim.o.swapfile, vim.o.shadafile, vim.o.hidden, vim.o.showmode = false, "NONE", true, false
              dofile(config .. "/lua/config/options.lua")
              _G.review_root = root
              _G.buf = function(name) return vim.fn.bufnr("search-replace://" .. name) end
              _G.lines = function(name)
                local b = buf(name)
                return b >= 0 and table.concat(vim.api.nvim_buf_get_lines(b,0,-1,false),"\\n") or ""
              end
              _G.visible = function(name) return vim.fn.bufwinid(buf(name)) > 0 end
              vim.cmd("edit " .. vim.fn.fnameescape(root .. "/original.txt"))
              vim.api.nvim_win_set_cursor(0, {2, 1})
              _G.original_win = vim.api.nvim_get_current_win()
              require("search_replace").open({cwd=root, search="not-present"})
            """, str(config), str(fixture))
            nvim.wait('visible("results")', "initial results")
            nvim.wait('vim.fn.mode() == "i" and vim.api.nvim_get_current_buf() == buf("search")', "search starts in insert mode")

            nvim.lua('vim.fn.setreg("a", "needle")')
            nvim.keys("<C-u><C-r>a")
            nvim.wait('lines("search") == "needle"', "Ctrl-r inserts a register")
            nvim.wait('lines("results"):find("b.txt",1,true) ~= nil', "results after register paste")
            print("PASS native insert-mode register paste")

            nvim.wait('lines("action"):find("Delete matches in 3 lines",1,true) ~= nil', "replacement preview after register paste")
            for forward, backward in (("<C-j>", "<C-k>"), ("<C-n>", "<C-p>"), ("<Down>", "<Up>")):
                row = nvim.lua('return vim.api.nvim_win_get_cursor(vim.fn.bufwinid(buf("results")))[1]')
                nvim.keys(forward)
                nvim.wait(f'vim.api.nvim_win_get_cursor(vim.fn.bufwinid(buf("results")))[1] ~= {row}', forward + " moves results")
                assert nvim.lua('return vim.fn.mode() == "i" and vim.api.nvim_get_current_buf() == buf("search")')
                nvim.keys(backward)
                nvim.wait(f'vim.api.nvim_win_get_cursor(vim.fn.bufwinid(buf("results")))[1] == {row}', backward + " moves back")
            print("PASS picker navigation retains input focus and mode")

            nvim.keys("<Esc>")
            nvim.wait('vim.fn.mode() == "n" and visible("results")', "Esc leaves insert mode")
            nvim.keys("?")
            nvim.wait('visible("help")', "normal-mode help")
            nvim.keys("q")
            nvim.wait('not visible("help") and vim.fn.mode() == "n"', "help closes independently")
            print("PASS native Escape and help lifecycle")

            for _ in range(14):
                if nvim.lua('return vim.api.nvim_get_current_buf() == buf("replace")'):
                    break
                previous = nvim.lua('return vim.api.nvim_get_current_buf()')
                nvim.keys("<Tab>")
                nvim.wait(f'vim.api.nvim_get_current_buf() ~= {previous}', "Tab advances focus")
            nvim.wait('vim.fn.mode() == "i" and vim.api.nvim_get_current_buf() == buf("replace")', "Tab enters replacement input")
            nvim.keys("<C-u>done<Esc>")
            nvim.wait('lines("action"):find("Replace 3 lines / 2 files",1,true) ~= nil', "ready replacement action")

            nvim.lua("""
              _G.prompts = {}
              vim.ui.select = function(_, opts, cb) table.insert(prompts, opts.prompt); cb("Cancel") end
            """)
            leader = nvim.lua('return vim.g.maplocalleader')
            nvim.keys(leader + "sa")
            nvim.wait('#prompts == 1', "local-leader applies in normal mode")
            assert "3 lines in 2 files" in nvim.lua("return prompts[1]")
            assert (fixture / "a.txt").read_text() == "needle one\nneedle two\n"
            print("PASS local-leader apply and scoped confirmation")

            nvim.keys("<A-l>")
            nvim.wait('vim.api.nvim_get_current_win() == vim.fn.bufwinid(buf("results"))', "focus results")
            nvim.keys("ggj<Space>")
            nvim.wait('lines("action"):find("Replace 2 lines / 2 files",1,true) ~= nil', "exclude one matching line")
            nvim.keys("<A-p>")
            nvim.wait('lines("action"):find("Replace 2 lines / 2 files",1,true) ~= nil', "preserve-case retains exclusions")
            assert "☐ 1:" in nvim.lua('return lines("results")')
            nvim.keys("ggjh")
            nvim.wait('lines("results"):find("needle one",1,true) == nil', "collapse parent from child")
            assert nvim.lua('return vim.api.nvim_win_get_cursor(vim.fn.bufwinid(buf("results")))[1]') == 1, "Collapse must retain the parent file"
            nvim.keys("l")
            nvim.wait('lines("results"):find("needle one",1,true) ~= nil', "re-expand the same parent")
            nvim.keys("<A-f>")
            nvim.wait('vim.fn.mode() == "i" and vim.api.nvim_get_current_buf() == buf("search")', "focus search")
            nvim.keys("<Esc>")
            print("PASS selection and preserve-case with real key input")

            nvim.keys("<A-g>")
            nvim.wait('visible("include")', "filters expand")
            nvim.keys("<A-g>")
            nvim.wait('not visible("include")', "filters collapse")
            nvim.keys("q")
            nvim.wait('not visible("results")', "normal-mode q closes sidebar")
            assert nvim.lua('return vim.api.nvim_buf_get_name(0)') == str(fixture / "original.txt")
            assert nvim.lua('return vim.api.nvim_win_get_cursor(0)') == [2, 1]
            assert nvim.lua('return vim.fn.maparg("<localleader>sa","n")') == ""
            print("PASS filters, editor restoration, and mapping isolation")

            for width, height in ((80, 24), (70, 24), (120, 40)):
                nvim.request("nvim_ui_try_resize", width, height)
                nvim.lua('require("search_replace").open({cwd=review_root, search="needle"})')
                nvim.wait('visible("results") and lines("results"):find("b.txt",1,true) ~= nil', "resized sidebar")
                result_height = nvim.lua('return vim.api.nvim_win_get_height(vim.fn.bufwinid(buf("results")))')
                assert result_height >= 3, f"Only {result_height} result rows at {width}x{height}"
                if width == 70:
                    nvim.keys("<A-g>")
                    nvim.wait('visible("include")', "compact filters expand")
                    compact_height = nvim.lua('return vim.api.nvim_win_get_height(vim.fn.bufwinid(buf("results")))')
                    assert compact_height >= 3, f"Expanded filters leave only {compact_height} result rows"
                    nvim.keys("<A-g>")
                    nvim.wait('not visible("include")', "compact filters collapse")
                # Results can appear while the preview is still running.
                nvim.wait(
                    'vim.fn.mode() == "i" and vim.api.nvim_get_current_buf() == buf("search") '
                    'and vim.fn.maparg("<C-c>", "i") ~= "" '
                    'and lines("action"):find("Replace 3 lines / 2 files", 1, true) ~= nil',
                    "resized search input and preview are ready",
                )
                # Raw nvim_input can deliver Ctrl-C as an asynchronous interrupt.
                # Feed it as typed, remappable input to exercise the buffer map.
                nvim.lua('vim.api.nvim_feedkeys(vim.keycode("<C-c>"), "mt", false)')
                nvim.wait('not visible("results")', "Ctrl-c closes from insert mode")
                assert nvim.lua('return vim.api.nvim_buf_get_name(0)') == str(fixture / "original.txt")
                print(f"PASS attached UI at {width}x{height}, {result_height} result rows")

            nvim.lua('require("search_replace").open({cwd=review_root,search="needle"})')
            nvim.wait('visible("results") and lines("results"):find("a.txt",1,true) ~= nil', "explicit open results")
            nvim.keys("<CR>")
            nvim.wait('vim.api.nvim_get_current_buf() ~= buf("search") and vim.fn.mode() == "n"', "Enter opens a result")
            chosen = nvim.lua('return vim.api.nvim_buf_get_name(0)')
            nvim.lua('require("search_replace").close()')
            assert nvim.lua('return vim.api.nvim_buf_get_name(0)') == chosen
            print("PASS explicit result opening retains the chosen file")
            assert nvim.lua('return vim.v.errmsg') == ""
            print("All attached-UI keyboard checks passed")
        finally:
            nvim.close()


if __name__ == "__main__":
    main()
