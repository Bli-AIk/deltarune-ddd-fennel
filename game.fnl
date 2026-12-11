(local Repl (require :lib.stdio))
(local UI (require :ui))

;; Keep game state in a global table so `,reload game` preserves it
(global state
        (or _G.state {:x 50 :y 100 :speed 300 :text "Hello Fennel + Love2D!"}))

(global bgm (or _G.bgm {:path "assets/bgm/ma/1.ogg"}))

(fn love.load []
  (Repl.start)
  (UI.load)
  ;;
  (set bgm.source (love.audio.newSource bgm.path :stream))
  (bgm.source:setVolume 0.4)
  (bgm.source:play))

(fn love.update [dt]
  (UI.update dt)
  ;;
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
  (love.graphics.print state.text state.x state.y)
  ;;
  (UI.draw bgm))

(fn love.quit []
  (UI.quit)
  (os.exit 0))

;; (set state.speed 500)
