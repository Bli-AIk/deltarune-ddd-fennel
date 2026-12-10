-- bootstrap the Fennel compiler (https://fennel-lang.org/setup#embedding-fennel)
_G.fennel = require("lib.fennel")
table.insert(package.loaders, fennel.make_searcher({
	correlate = true, -- match line numbers for stack traces
}))

-- simple pretty print & REPL exit helpers
_G.pp = function(x)
	print(fennel.view(x))
end
_G.exit = function()
	love.event.quit()
end

package.cpath = package.cpath .. ";./lib/?.so"
require("game")
