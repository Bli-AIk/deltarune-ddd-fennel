-- Love2D window configuration.
-- scripts/hypr-layout.py reads t.window.width / t.window.height from this file
-- so the Hyprland workspace automatically adapts all other panes around the game.
function love.conf(t)
	t.identity = "love2d-fennel-helix"
	t.window.title = "love2d-fennel"
	t.window.width = 800
	t.window.height = 600
	-- Keep resizable = true so Hyprland can tile the game window into the bottom-right corner;
	-- scripts/hypr-layout.py locks its tiled size to exact width x height.
	t.window.resizable = true
end
