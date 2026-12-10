(require :love.event)
(local {: view} (require :lib.fennel))

;; Non-blocking stdio + optional FIFO REPL for Love2D + Fennel.
;; - Thread 1 (:stdin): interactive terminal REPL (works with `rlwrap love .`).
;; - Thread 2 (:fifo):  optional named-pipe listener enabled by LOVE_REPL_FIFO,
;;   allowing external editors (e.g. evil-helix) to eval selections or `,reload`
;;   without hijacking stdin.

(local (mode event channel fifo-path) ...)

(fn print-output [output]
  (if (and (. output 2) (= :Error: (. output 2)))
      (print (view output))
      (each [_ ret (ipairs output)]
        (print ret)))
  (io.flush))

(fn drain-channel [ch]
  (var next-line? false)
  (var done? false)
  (while (not done?)
    (let [msg (ch:demand)]
      (if (= (. msg 1) :__done__)
          (set done? true)
          (and (. msg 2) (= :next-line (. msg 2)))
          (set next-line? true)
          (print-output msg))))
  next-line?)

(fn prompt [next-line?]
  (io.write (if next-line? ".. " ">> "))
  (io.flush)
  (let [line (io.read)]
    (when line
      (.. line "\n"))))

(when (= mode :stdin)
  ((fn looper [input]
     (when input
       (love.event.push event input channel)
       (let [next-line? (drain-channel channel)]
         (looper (prompt next-line?)))))
   (prompt false)))

(when (= mode :fifo)
  ((fn fifo-loop []
     (let [f (io.open fifo-path :r)]
       (when f
         (let [content (f:read :*a)]
           (f:close)
           (when (and content (> (length content) 0))
             (let [chunk (if (= (string.sub content -1) "\n")
                             content
                             (.. content "\n"))]
               (io.write (.. "\n[eval] " chunk))
               (io.flush)
               (love.event.push event chunk channel)
               (drain-channel channel)
               (io.write ">> ")
               (io.flush))))
         (fifo-loop))))))

{:start (fn []
          (let [code (love.filesystem.read :lib/stdio.fnl)
                luac (if code
                         (love.filesystem.newFileData (fennel.compileString code)
                                                      :io)
                         (love.filesystem.read :lib/stdio.lua))
                stdin-thread (love.thread.newThread luac)
                stdin-channel (love.thread.newChannel)
                fifo-path (os.getenv :LOVE_REPL_FIFO)
                coro (coroutine.create fennel.repl)]
            (var active-channel stdin-channel)
            (let [out (fn [val]
                        (active-channel:push val))
                  options {:readChunk (fn [parser-state]
                                        (when (> parser-state.stack-size 0)
                                          (active-channel:push [:next-line
                                                                :next-line]))
                                        (coroutine.yield))
                           :onValues out
                           :onError (fn [kind ...]
                                      (out [kind :Error: ...]))
                           :pp view
                           :moduleName :lib.fennel}]
              (coroutine.resume coro options)
              (stdin-thread:start :stdin :eval stdin-channel)
              (when (and fifo-path (> (length fifo-path) 0))
                (let [fifo-thread (love.thread.newThread luac)
                      fifo-channel (love.thread.newChannel)]
                  (fifo-thread:start :fifo :eval fifo-channel fifo-path)))
              (tset (. love :handlers) :eval
                    (fn [input reply-channel]
                      (set active-channel (or reply-channel stdin-channel))
                      (coroutine.resume coro input)
                      (active-channel:push [:__done__])
                      (when (= (coroutine.status coro) :dead)
                        (love.event.quit)))))))}
