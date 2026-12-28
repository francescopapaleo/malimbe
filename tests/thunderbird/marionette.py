# SPDX-License-Identifier: GPL-3.0-or-later
"""Drives Thunderbird through Marionette, the remote control built into it. Only what the tests need."""
import base64, json, socket, time

KEYS = {"Enter": "\ue007", "Backspace": "\ue003", "Shift": "\ue008", "Control": "\ue009", "Meta": "\ue03d", "Down": "\ue015",
        "Escape": "\ue00c"}


class Failure(Exception):
    pass


class Marionette:
    def __init__(self, port, timeout=30):
        end = time.time() + timeout
        while True:
            try:
                self.socket = socket.create_connection(("127.0.0.1", port), 2)
                break
            except OSError:
                if time.time() > end:
                    raise Failure("Thunderbird doesn't answer") from None
                time.sleep(0.1)
        self.socket.settimeout(timeout)
        self.stream = self.socket.makefile("rb")
        self.count = 0
        self._read()  # the greeting
        self.command("WebDriver:NewSession", capabilities={})
        self.command("Marionette:SetContext", value="chrome")

    def _read(self):
        size = b""
        while (char := self.stream.read(1)) != b":":
            if not char:
                raise Failure("Thunderbird closed the connection")
            size += char
        return json.loads(self.stream.read(int(size)))

    def command(self, name, **params):
        self.count += 1
        data = json.dumps([0, self.count, name, params]).encode()
        self.socket.sendall(b"%d:%s" % (len(data), data))
        _, _, error, result = self._read()
        if error:
            raise Failure(f"{name}: {error['message'][:400]}")
        return result.get("value") if isinstance(result, dict) and "value" in result else result

    def js(self, code, *args):
        """Runs the body of an async function in Thunderbird's window, and returns its result."""
        script = ("const [args, done] = [[...arguments].slice(0, -1), [...arguments].at(-1)];"
                  "(async (...a) => {" + code + "\n})(...args).then((v) => done({ v }), (e) => done({ e: `${e}\\n${e.stack}` }));")
        result = self.command("WebDriver:ExecuteAsyncScript", script=script, args=list(args), newSandbox=False)
        if "e" in result:
            raise Failure(result["e"])
        return result.get("v")

    def until(self, what, code, *args, seconds=10):
        """Waits until the code returns something true, and returns it."""
        end, last = time.time() + seconds, None
        while time.time() < end:
            try:
                if value := self.js(code, *args):
                    return value
            except Failure as e:  # not there yet
                last = e
            time.sleep(0.05)
        raise Failure(f"Waited too long: {what}" + (f" ({last})" if last else ""))

    def click(self, code, *args, button=0):
        """Clicks with the mouse, as a person does. The code returns the element, in any pane of the window."""
        x, y = self.js("""
          const el = await (async (...a) => {""" + code + """\n})(...args);
          el.scrollIntoView({ block: "nearest" });
          await new Promise(requestAnimationFrame);
          let { x, y, width, height } = el.getBoundingClientRect();
          if (!width || !height) throw new Error("nothing to click");
          for (let w = el.ownerDocument.defaultView; w !== window; ) {
            const frame = w.browsingContext.embedderElement;
            const outer = frame.getBoundingClientRect();
            x += outer.x; y += outer.y; w = frame.ownerDocument.defaultView;
          }
          return [x + width / 2, y + height / 2];""", *args)
        self.click_at(x, y, button)

    def click_at(self, x, y, button=0):
        self._act("pointer", [{"type": "pointerMove", "x": round(x), "y": round(y), "origin": "viewport"},
                              {"type": "pointerDown", "button": button}, {"type": "pointerUp", "button": button}])

    def type(self, text):
        self._act("key", [{"type": t, "value": c} for c in text for t in ("keyDown", "keyUp")])

    def press(self, *names):
        """Presses keys together, such as press("Control", "z")."""
        keys = [KEYS.get(n, n) for n in names]
        self._act("key", [{"type": "keyDown", "value": k} for k in keys] +
                  [{"type": "keyUp", "value": k} for k in reversed(keys)])

    def _act(self, kind, actions):
        self.command("WebDriver:PerformActions", actions=[{"type": kind, "id": kind, "actions": actions}])

    def window(self, kind):
        """Makes the window of this kind the current one, and returns whether there is one."""
        for handle in self.command("WebDriver:GetWindowHandles"):
            self.command("WebDriver:SwitchToWindow", handle=handle)
            if self.js("return document.documentElement.getAttribute('windowtype')") == kind:
                return True
        return False

    def screenshot(self, path):
        with open(path, "wb") as f:
            f.write(base64.b64decode(self.command("WebDriver:TakeScreenshot", full=False)))
