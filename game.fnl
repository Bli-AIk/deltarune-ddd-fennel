(local repl (require :lib.stdio))

;; Keep game state in a global table so `,reload game` preserves it
(global state (or _G.state {:x 50 :y 100 :speed 300 :text "Hello Fennel + Love2D!"}))

(fn love.load []
  (repl.start))

(fn love.update [dt]
  (let [is-down love.keyboard.isDown
        delta (* state.speed dt)]
    (when (is-down :right)
      (set state.x (+ state.x delta)))
    (when (is-down :left)
      (set state.x (- state.x delta)))
    (when (is-down :up)
      (set state.y (- state.y delta)))
    (when (is-down :down)
      (set state.y (+ state.y delta)))))

(fn love.draw []
  (love.graphics.print state.text state.x state.y))

;; Ensure blocking stdio/FIFO REPL threads do not keep the love process alive on quit
(fn love.quit []
  (os.exit 0))
