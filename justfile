set shell := ["bash", "-euo", "pipefail", "-c"]

# Show available recipes
default:
    @just --list

# Enter Zellij dev workspace (optional: pass custom session name)
start session="":
    ./scripts/start.sh {{session}}

# Turn current Hyprland workspace into dev workspace (closes launcher terminal, enables auto-restore)
hypr ws="":
    ./scripts/hypr-start.sh {{ws}}

# Re-align Hyprland workspace panes around the game window resolution (conf.lua)
hypr-layout ws="":
    python3 ./scripts/hypr-layout.py layout {{ws}}

# Stop auto-restore watchdog for the current (or specified) Hyprland workspace
hypr-stop ws="":
    python3 ./scripts/hypr-layout.py stop {{ws}}

# Run the Love2D game directly
run:
    love .

# Run Love2D with interactive rlwrap + FIFO Fennel REPL
repl:
    ./scripts/repl.sh

# Build release package (target: linux | win | all; defaults to host OS)
build target="":
    ./scripts/build.sh {{target}}

# Build Linux package explicitly
build-linux:
    ./scripts/build.sh linux

# Build Windows (win64) package explicitly
build-win:
    ./scripts/build.sh win

# Lint Fennel source files with fennel-ls
lint:
    fennel-ls --lint game.fnl lib/stdio.fnl

# Clean build outputs and temporary REPL FIFO
clean:
    rm -rf dist .repl.fifo
