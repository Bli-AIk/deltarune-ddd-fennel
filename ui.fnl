(local imgui (require :lib.imgui))

(local vector2 imgui.ImVec2_Float)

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

(var panel-h 200)
(fn draw [bgm]
  (local playing? (bgm.source:isPlaying))
  (local (win-w win-h) (love.graphics.getDimensions))
  (local {:y mouse-y} (imgui.GetMousePos))
  ;
  (imgui.SetNextWindowPos (vector2 0 (- win-h panel-h)))
  (imgui.SetNextWindowSize (vector2 win-w panel-h) imgui.ImGuiCond_Always)
  (local bit (require :bit))
  (local flags (bit.bor imgui.ImGuiWindowFlags_NoMove
                        imgui.ImGuiWindowFlags_NoResize
                        imgui.ImGuiWindowFlags_NoCollapse
                        imgui.ImGuiWindowFlags_NoTitleBar))
  (imgui.Begin "BGM" nil flags)
  (imgui.InvisibleButton "##resize" (vector2 win-w 6))
  (when (or (imgui.IsItemHovered) (imgui.IsItemActive))
    (imgui.SetMouseCursor imgui.ImGuiMouseCursor_ResizeNS))
  (when (imgui.IsItemActive) (set panel-h (- win-h mouse-y)))
  (when (imgui.Button (if playing? "Pause" "Play"))
    (if playing? (bgm.source:pause) (bgm.source:play)))
  ;
  (local {:x px :y py} (imgui.GetCursorScreenPos))
  (local {:x bar_w} (imgui.GetContentRegionAvail))
  (local bar_h 50)
  (imgui.InvisibleButton "##bar" (vector2 bar_w bar_h))
  (local draw_list (imgui.GetWindowDrawList))
  (local count 50)
  (local step (/ bar_w count))
  (local gap 10)
  (for [i 0 (- count 1)]
    (local x (+ px (* i step)))
    (draw_list:AddRectFilled (vector2 x py)
                             (vector2 (+ x (- step gap)) (+ py bar_h))
                             0xFF777777))
  ;
  (imgui.End)
  ;
  (imgui.Render)
  (imgui.love.RenderDrawLists))

(fn quit []
  (imgui.love.Shutdown))

{:load load :update update :draw draw :quit quit}
