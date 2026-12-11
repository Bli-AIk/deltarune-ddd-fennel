(local imgui (require :lib.cimgui))

(fn love.mousemoved [x y]
  (imgui.love.MouseMoved x y))

(fn love.mousepressed [_ _ button]
  (imgui.love.MousePressed button))

(fn love.mousereleased [_ _ button]
  (imgui.love.MouseReleased button))

(fn love.wheelmoved [x y]
  (imgui.love.WheelMoved x y))

(fn love.keypressed [key]
  (imgui.love.KeyPressed key))

(fn love.keyreleased [key]
  (imgui.love.KeyReleased key))

(fn love.textinput [t]
  (imgui.love.TextInput t))

(fn love.focus [f]
  (imgui.love.Focus f))

(fn load []
  (imgui.love.Init))

(fn update [dt]
  (imgui.love.Update dt)
  (imgui.NewFrame))

(fn draw [bgm]
  (imgui.Begin "BGM")
  (local playing? (bgm.source:isPlaying))
  (when (imgui.Button (if playing? "Pause" "Play"))
    (if playing? (bgm.source:pause) (bgm.source:play)))
  (imgui.End)
  ;
  (imgui.Render)
  (imgui.love.RenderDrawLists))

(fn quit []
  (imgui.love.Shutdown))

{:load load :update update :draw draw :quit quit}
