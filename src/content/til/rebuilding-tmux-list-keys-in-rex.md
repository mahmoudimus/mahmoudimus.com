---
Title: Rebuilding tmux's prefix-? key list in Rex with a few lines of Lua
Slug: rebuilding-tmux-list-keys-in-rex
Date: 2026-12-04
Category: tools
Tags: til, rex, tmux, lua, terminal, keybindings
Classification: til
Excerpt: Rex has no "list keys" action, so I wrote one. It took one rex.action, a floating pane and a pager.
---

Today I learned how easy it is to extend [Rex](https://www.superlogical.com/rex). I moved my tmux setup over, and within an hour my fingers reached for `prefix ?`, tmux's `list-keys`. Rex didn't have it. Rex's configuration file is Lua, though, and a custom action works like a built-in one: you can bind it to a key, find it in the command palette and run it from the CLI. So I wrote the missing action.

## The pieces

Three things in Rex make this a short job:

- **`rex keymap`** prints every binding in your `init.lua`, with its action, arguments and source line.
- **`rex.action{ ... }`** defines a named action in `~/.config/rex/init.lua`.
- **`rex.session.new_layer{ ... }`** opens a floating pane over the current tab. Its `layout` can start a terminal running any command. When the command exits, the pane closes, so quitting the pager dismisses the float.

## The action

```lua
local REX = os.getenv("HOME") .. "/Library/Application Support/com.superlogical.rex/"
  .. "RexServer/Versions/Current/Rex Server.app/Contents/MacOS/rex"

rex.action{
  name = "show_keys",
  title = "Show Key Bindings",
  keywords = "keys keymap bindings shortcuts list-keys",
  run = function(ctx, args)
    local prompt = "'Rex key bindings  (q closes, / searches)'"
    -- keep the header line, sort the bindings, leave the mode table after them
    local sort = [[awk 'NR==1{print;next} !d && /^$/{d=1; close("sort")} !d{print | "sort"; next} {print}']]
    local script = "'" .. REX .. "' keymap | " .. sort
      .. " | less -S -Ps" .. prompt .. " -Pm" .. prompt .. " -PM" .. prompt
    local _, err = rex.session.new_layer{
      bounds = { 0.1, 0.08, 0.8, 0.84 },  -- x, y, w, h as fractions of the window
      focus = true,
      layout = rex.layout.block{
        flavor = "com.superlogical.terminal.shell",
        options = { command = { "/bin/sh", "-c", script } },
      },
    }
    if err ~= nil then error(err, 0) end
  end,
}

rex.bind("ctrl+a>shift+/", "show_keys")
```

Run `rex config reload` and press `ctrl+a ?`. My prefix is `ctrl+a`; if yours is tmux's default, write `ctrl+b>shift+/`. A floating pane opens over the tab with every binding sorted by key. `/` searches, and `q` closes it. "Show Key Bindings" is also in the command palette, and `rex do show_keys` runs it from a shell.

I point at the `rex` binary by its full path so the command doesn't depend on what `PATH` the pane starts with.

## Things that tripped me up

**Keys are written unshifted.** Rex spells keys the way a US key cap reads, so `?` is `shift+/`. A sequence joins keys with `>`, so `ctrl+a>shift+/` means "ctrl+a, then ?".

**`rex config check` before every reload.** My first version passed a Lua list to `keywords`. The check stopped with:

```text
error init.lua:167: rex.action: field "keywords" must be a string, got table
```

That matters more than it looks. Rex's [session restore docs](https://www.superlogical.com/rex/docs/features/session-restore) say it trusts no resume rule until `init.lua` loads in full, so a typo in a keybinding can also stop your programs coming back after a restart. Check first, then reload.

**Try it on a throwaway server.** `rex server run` takes its own socket, state directory and config file, so I tested against a server that wasn't holding my real sessions:

```sh
rex server run --listen unix:///tmp/rex-test.sock --state-dir /tmp/rex-test \
  --config ~/.config/rex/init.lua &
rex -S unix:///tmp/rex-test.sock new scratch
rex -S unix:///tmp/rex-test.sock do -s scratch show_keys
rex -S unix:///tmp/rex-test.sock server stop --discard --state-dir /tmp/rex-test
```

`rex capture` and `rex api call session.view` then let me check that a floating layer appeared, what it showed, and that it went away after `q`.

**`rex keymap` prints your bindings, not Rex's.** It shows the config file's layer. Rex's built-in shortcuts, such as `cmd+t`, are in the command palette next to each action. It also lists bindings in the order Rex tries them, which for me came out newest first, so I sort the rows.

**The pager prompt.** With `-Ps` alone my pager still showed `lines 1-23`, probably because my `LESS` settings pick a longer prompt style. Setting `-Ps`, `-Pm` and `-PM` gave the title I wanted.

## Same trick, other tmux keys

Once this worked, I used the same pattern for tmux's `rotate-window` (`prefix C-o`). Rex has no rotate action either, but `rex.session.view{}` returns each tab's split tree and `rex.session.swap_blocks{}` swaps two panes. Walking the tree in order and swapping the first pane with each of the others rotates every pane one slot. Most of my muscle memory now works in Rex: the keys that have a matching action are plain `rex.bind` lines, and the rest are a short `rex.action` away.
