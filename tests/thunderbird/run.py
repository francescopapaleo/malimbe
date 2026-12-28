#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Uses the add-on and the theme in a real Thunderbird, with real clicks and key presses.

  tests/thunderbird/run.py [/path/to/thunderbird]

Thunderbird runs without a window, in a throwaway profile and home folder, with invented mail: your own Thunderbird
isn't touched, and nothing is sent. After a failure, dist/test-failure/ has a screenshot and Thunderbird's log.
GitHub runs this with the oldest and the latest supported Thunderbird. Not part of scripts/check.sh, which doesn't
need Thunderbird.
"""
import json, os, shutil, socket, subprocess, sys, tempfile, time, zipfile

sys.dont_write_bytecode = True
from marionette import Failure, Marionette

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(ROOT, "dist", "test-failure")
TOOLS = os.path.join(ROOT, "plugin", "skills", "thunderbird-mail")
MAC = "/Applications/Thunderbird.app/Contents/MacOS/thunderbird"
HOST = "mail.invalid"
UNDO = "Meta" if sys.platform == "darwin" else "Control"
PREFS = {
    "extensions.autoDisableScopes": 0, "browser.dom.window.dump.enabled": True, "app.update.enabled": False,
    "datareporting.policy.dataSubmissionEnabled": False, "mail.provider.suppress_dialog_on_startup": True,
    "mail.shell.checkDefaultClient": False, "mail.rights.version": 1, "mailnews.start_page.enabled": False,
    "widget.macos.native-context-menus": False,  # so that the tests can see the menus
    "ldap_2.servers.osx.dirType": -1,  # leaves the contacts of the Mac alone
    # No network: a proxy that doesn't exist.
    "network.proxy.type": 1, "network.proxy.http": "127.0.0.1", "network.proxy.http_port": 9,
    "network.proxy.ssl": "127.0.0.1", "network.proxy.ssl_port": 9,
    "mail.accountmanager.accounts": "account1", "mail.accountmanager.defaultaccount": "account1",
    "mail.account.account1.server": "server1", "mail.account.account1.identities": "id1",
    "mail.server.server1.type": "pop3", "mail.server.server1.hostname": HOST, "mail.server.server1.userName": "me",
    "mail.server.server1.name": "Test", "mail.server.server1.directory-rel": f"[ProfD]Mail/{HOST}",
    "mail.server.server1.login_at_startup": False, "mail.server.server1.check_new_mail": False,
    "mail.identity.id1.useremail": "me@example.com", "mail.identity.id1.fullName": "Me", "mail.identity.id1.valid": True,
    "mail.identity.id1.fcc_folder": f"mailbox://me@{HOST}/Sent",
}


# ---- the throwaway profile ------------------------------------------------------

def package(folder, path):
    with zipfile.ZipFile(path, "w") as z:
        for parent, _, files in os.walk(folder):
            for name in files:
                if not name.startswith("."):
                    full = os.path.join(parent, name)
                    z.write(full, os.path.relpath(full, folder))


def prepare(home, port, env):
    """Runs the installer in a new home folder, then swaps in a copy of the add-on that also runs seed.js."""
    profile = os.path.join(home, "profile")
    mail = os.path.join(profile, "Mail", HOST)
    os.makedirs(mail)
    for name in ("Inbox", "Sent", "Trash"):
        open(os.path.join(mail, name), "w").close()
    with open(os.path.join(profile, "user.js"), "w") as f:
        f.writelines(f"user_pref({json.dumps(k)}, {json.dumps(v)});\n" for k, v in {**PREFS, "marionette.port": port}.items())
    subprocess.run([os.path.join(ROOT, "install.sh"), "--no-plugin-steps", "--profile", profile], check=True, text=True,
                   env={**env, "NO_CHAT": "1"}, stdin=subprocess.DEVNULL, capture_output=True)
    copy = os.path.join(home, "addon")
    shutil.copytree(os.path.join(ROOT, "addon"), copy)
    shutil.copy(os.path.join(HERE, "seed.js"), os.path.join(copy, "background"))
    with open(os.path.join(copy, "background", "background.html"), "a") as f:
        f.write('<script type="module" src="seed.js"></script>\n')
    with open(os.path.join(copy, "manifest.json")) as f:
        manifest = json.load(f)
    manifest["permissions"].append("messagesImport")  # to put the test messages in the folders
    with open(os.path.join(copy, "manifest.json"), "w") as f:
        json.dump(manifest, f)
    os.makedirs(os.path.join(profile, "extensions"), exist_ok=True)  # missing if your own Thunderbird is open
    package(copy, os.path.join(profile, "extensions", "main@malimbe.xpi"))
    package(os.path.join(ROOT, "theme"), os.path.join(profile, "extensions", "theme@malimbe.xpi"))
    return profile


# ---- what the tests do in Thunderbird ----------------------------------------------

ABOUT = "const tabmail = document.getElementById('tabmail'); const pane = tabmail.currentAbout3Pane;"
FOLDER = """const { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
  const folder = (name) => MailServices.accounts.accounts[0].incomingServer.rootFolder.getChildNamed(name);"""


class Person:
    """Someone in front of Thunderbird."""

    def __init__(self, tb, env):
        self.tb, self.env = tb, env

    def messages(self, name):
        return self.tb.js(FOLDER + """const box = folder(args[0]);
          return box ? [...box.messages].map((m) => m.messageId.split("@")[0]).sort() : null;""", name)

    def expect(self, name, *ids):
        """Waits until a folder has exactly these messages."""
        end = time.time() + 10
        while (now := self.messages(name)) != sorted(ids):
            if time.time() > end:
                raise Failure(f"{name}: expected {sorted(ids)}, got {now}")
            time.sleep(0.05)

    def open_folder(self, name):
        self.tb.window("mail:3pane")
        self.tb.js("document.getElementById('tabmail').switchToTab(0);")
        self.tb.until("the folder pane", ABOUT + "return !!pane?.folderPane && !!pane.threadTree;")
        self.tb.js(ABOUT + FOLDER + "pane.displayFolder(folder(args[0]).URI);", name)
        self.tb.until(name, ABOUT + FOLDER + """return pane.gFolder === folder(args[0]) &&
          pane.gDBView?.rowCount === folder(args[0]).getTotalMessages(false);""", name)

    def click_message(self, message_id, button=0):
        row = ABOUT + """
          const view = pane.gDBView;
          for (let i = 0; i < view.rowCount; i++) {
            if (view.getMsgHdrAt(i).messageId.startsWith(args[0] + "@")) {
              pane.threadTree.scrollToIndex(i, true);
              return pane.threadTree.getRowAtIndex(i);
            }
          }"""
        self.tb.until(message_id, row.replace("return pane.threadTree.getRowAtIndex(i)", "return !!pane.threadTree.getRowAtIndex(i)"),
                      message_id)
        self.tb.click(row, message_id, button=button)

    def choose(self, *path):
        """Opens the menus of the message list one after the other, and picks the last item."""
        self.tb.until("the menu", ABOUT + "return pane.document.getElementById('mailContext').state === 'open';")
        return self.tb.js(ABOUT + """
          let menu = pane.document.getElementById("mailContext");
          for (const [i, label] of args[0].entries()) {
            const item = [...menu.children].find((x) => !x.hidden && x.label === label);
            if (!item) throw new Error(`No "${label}" in: ${[...menu.children].map((x) => x.label).join(", ")}`);
            if (i === args[0].length - 1) return void menu.activateItem(item);
            const shown = new Promise((r) => item.menupopup.addEventListener("popupshown", r, { once: true }));
            item.openMenu(true);
            await shown;
            menu = item.menupopup;
          }""", list(path))

    def open_tab(self, title):
        self.tb.window("mail:3pane")
        self.tb.until(title, """const tabmail = document.getElementById("tabmail");
          const tab = tabmail.tabInfo.find((t) => t.title === args[0]);
          if (tab) tabmail.switchToTab(tab);
          return !!tab && tabmail.selectedTab === tab;""", title)

    def page(self, code):
        """Runs code in the add-on's page in the current tab, and returns its result."""
        script = "sendAsyncMessage('malimbe-test', (() => { const document = content.document; " + code + " })());"
        return self.tb.js("""const { messageManager } = document.getElementById("tabmail").selectedTab.browser;
          return new Promise((resolve, reject) => {
            const answer = ({ data }) => { messageManager.removeMessageListener("malimbe-test", answer); resolve(data); };
            messageManager.addMessageListener("malimbe-test", answer);
            messageManager.loadFrameScript("data:," + encodeURIComponent(args[0]), false);
            setTimeout(() => reject(new Error("the page doesn't answer")), 3000);
          });""", script)

    def page_until(self, what, code):
        end, last = time.time() + 10, None
        while time.time() < end:
            try:
                last = self.page(code)
                if last:
                    return last
            except Failure as e:
                last = e
            time.sleep(0.05)
        raise Failure(f"Waited too long: {what} ({last})")

    def page_click(self, selector):
        find = f"const el = document.querySelector({json.dumps(selector)});"
        x, y = self.page_until(selector, find + """if (!el || el.disabled) return null;
          const b = el.getBoundingClientRect(); if (!b.width) return null;
          if (b.top >= 0 && b.bottom <= content.innerHeight) return [b.x + b.width / 2, b.y + b.height / 2];
          el.scrollIntoView({ block: "center" }); return null;""")  # scrolled: look again, once it has settled
        left, top = self.tb.js("""const b = document.getElementById("tabmail").selectedTab.browser.getBoundingClientRect();
          return [b.x, b.y];""")
        self.tb.click_at(left + x, top + y)

    def allow(self):
        """Accepts Thunderbird's own permission prompt."""
        button = "document.querySelector('#notification-popup popupnotification .popup-notification-primary-button')"
        self.tb.until("the permission prompt", f"return document.getElementById('notification-popup')?.state === 'open' && !!{button} && !{button}.disabled;")
        time.sleep(0.6)  # Thunderbird ignores clicks on a prompt that has only just appeared
        self.tb.js(f"{button}.click();")

    def permissions(self):
        return self.tb.js("""const { ExtensionPermissions } = ChromeUtils.importESModule("resource://gre/modules/ExtensionPermissions.sys.mjs");
          return (await ExtensionPermissions.get("main@malimbe")).permissions.sort();""")

    def tool(self, name, *args):
        run = subprocess.run([sys.executable, "-B", os.path.join(TOOLS, name), *args], env=self.env, capture_output=True,
                             text=True, timeout=30)
        if run.returncode:
            raise Failure(f"{name}: {run.stderr.strip()}")
        return json.loads(run.stdout)

    def close_draft(self):
        """Closes the message window without saving."""
        self.tb.window("mail:3pane")
        self.tb.js("const w = Services.wm.getMostRecentWindow('msgcompose'); w.gContentChanged = false; w.close();")
        self.tb.until("the draft to close", "return !Services.wm.getMostRecentWindow('msgcompose');")


def equal(actual, expected, what):
    if actual != expected:
        raise Failure(f"{what}: expected {expected!r}, got {actual!r}")


# ---- the tests, in this order ------------------------------------------------------

def move_conversation_from_the_menu_and_undo(me):
    me.open_folder("Inbox")
    me.click_message("quote-1", button=2)
    me.choose("Move Conversation To", "Test", "Acme")
    me.expect("Acme", "quote-1", "quote-3")
    me.expect("Inbox", "other", "fair", "html", "jira", "jira-text")
    me.expect("Sent", "quote-2")
    me.tb.js("goDoCommand('cmd_undo');")
    me.expect("Acme")
    me.expect("Inbox", "quote-1", "quote-3", "other", "fair", "html", "jira", "jira-text")


def move_to_a_recent_folder(me):
    time.sleep(1)  # the menu is updated a moment after a move
    me.open_folder("Inbox")
    me.click_message("quote-3", button=2)
    me.choose("Move Conversation To", "Acme")  # right under the menu, because it was used before
    me.expect("Acme", "quote-1", "quote-3")
    me.expect("Sent", "quote-2")


def mention_someone_by_typing(me):
    tb = me.tb
    me.open_folder("Inbox")
    tb.click(ABOUT + "return pane.document.getElementById('folderPaneWriteMessage');")
    tb.until("a message window", "return !!Services.wm.getMostRecentWindow('msgcompose');")
    if not tb.window("msgcompose"):
        raise Failure("no message window")
    body = "const doc = document.getElementById('messageEditor').contentDocument;"
    cc = "[...document.querySelectorAll('#ccAddrContainer mail-address-pill')].map((p) => p.emailAddress).join()"
    tb.until("the editor", body + "return window.gEditingDraft !== undefined && doc.designMode === 'on' || doc.body?.isContentEditable;")
    time.sleep(0.5)
    tb.click(body + "return doc.body;")
    suggestion = "doc.querySelector('#tbm-mention-popup .tbm-email')?.textContent"

    tb.type("Hello @jos")
    tb.until("the suggestion", body + f"return {suggestion} === 'jose@acme.example';")
    tb.press("Escape")
    equal(tb.js(body + f"return {suggestion} ?? null;"), None, "Escape closes the list")
    tb.type("e")
    tb.until("the suggestion again", body + f"return {suggestion} === 'jose@acme.example';")
    tb.press("Enter")
    tb.press(UNDO, "z")  # at once: the person must not stay in Cc
    tb.until("the mention to go", body + "return !doc.querySelector('a.tbm-mention');")
    time.sleep(1)
    equal(tb.js(f"return {cc};"), "", "Cc after Undo")

    tb.press(UNDO, "Shift", "z")
    tb.until("Cc after Redo", f"return {cc} === 'jose@acme.example';")
    tb.type("thanks")
    equal(tb.js(body + "return doc.body.textContent.replace(/\\s+/g, ' ').trim();"), "Hello @José Pérez thanks", "the text")
    equal(tb.js(body + "return doc.querySelector('a.tbm-mention').textContent;"), "@José Pérez", "the mention")
    me.close_draft()


def readable_emails_and_turning_them_off(me):
    font = ABOUT + """const doc = tabmail.currentAboutMessage?.getMessagePaneBrowser()?.contentDocument;
      const text = doc?.getElementById("text"); return !!text && doc.defaultView.getComputedStyle(text).fontSize === args[0];"""
    me.open_folder("Inbox")
    me.click_message("html")
    me.tb.until("one font size, by default", font, "14px")
    me.open_tab("Malimbe Settings")
    equal(me.page_until("the settings", "return document.getElementById('mentions').checked && [document.getElementById('reading').checked];"),
          [True], "ticked by default")
    # The open email changes at once, without opening it again.
    for what, size in (("the email's own font size", "31px"), ("one font size again", "14px")):
        me.open_tab("Malimbe Settings")
        me.page_click("#reading")
        me.tb.js("document.getElementById('tabmail').switchToTab(0);")
        me.tb.until(what, font, size)
    me.open_folder("Inbox")
    me.click_message("fair")
    me.click_message("html")
    me.tb.until("one font size in an email opened later", font, "14px")


def jira_links(me):
    doc = ABOUT + "const doc = tabmail.currentAboutMessage?.getMessagePaneBrowser()?.contentDocument;"
    links = doc + "return [...(doc?.querySelectorAll('a.malimbe-jira') || [])].map((a) => a.href).join(' ') === args[0];"
    text = doc + "return doc.body.textContent;"

    def fill(address, projects):
        me.open_tab("Malimbe Settings")
        me.page_until("the settings", "return document.getElementById('mentions').checked;")
        for name, value in (("address", address), ("projects", projects)):
            me.page(f"""const x = document.getElementById("jira-{name}"); x.value = {json.dumps(value)};
              x.dispatchEvent(new content.Event("change"));""")

    def saved(address, projects):
        me.page_until("the saved values", f"""return document.getElementById("jira-address").value === {json.dumps(address)} &&
          document.getElementById("jira-projects").value === {json.dumps(projects)};""")

    def back():
        me.tb.js("document.getElementById('tabmail').switchToTab(0);")

    me.open_folder("Inbox")
    me.click_message("jira")
    me.tb.until("the email", doc + "return !!doc?.getElementById('yes');")
    before = me.tb.js(text)
    time.sleep(0.5)
    equal(me.tb.js(links, ""), True, "no links before the settings are filled in")

    fill("https://acme.atlassian.net/jira/projects", "web, ops")
    saved("https://acme.atlassian.net", "WEB, OPS")
    back()
    site = "https://acme.atlassian.net/browse/"
    expected = " ".join(site + key for key in ("WEB-12", "OPS-3", "WEB-7", "WEB-8", "WEB-10"))
    me.tb.until("links in the open email", links, expected)
    equal(me.tb.js(text), before, "the text")
    equal(me.tb.js(doc + "return doc.getElementById('own').href;"), "https://acme.example/", "the sender's own link")

    # A real click. A stand-in takes the place of what opens the browser.
    me.tb.js("""const id = Components.ID("{5f6a3c52-7a0e-4a54-9d7a-2f1c3b0f6e11}");
      window.opened = [];
      const service = { QueryInterface: ChromeUtils.generateQI(["nsIExternalProtocolService"]),
        isExposedProtocol: () => true, loadURI: (uri) => void window.opened.push(uri.spec) };
      Components.manager.QueryInterface(Ci.nsIComponentRegistrar).registerFactory(id, "test",
        "@mozilla.org/uriloader/external-protocol-service;1", { createInstance: (iid) => service.QueryInterface(iid) });""")
    me.tb.click(doc + "return doc.querySelector('a.malimbe-jira');")
    me.tb.until("the browser to open", "return window.opened.join() === args[0];", site + "WEB-12")

    me.click_message("jira-text")
    me.tb.until("links in a plain email opened later", links, f"{site}WEB-21 {site}OPS-4")

    fill("http://acme.example", "OPS")
    me.page_until("the error", "return document.getElementById('jira-status').textContent.includes('https');")
    back()
    equal(me.tb.js(links, f"{site}WEB-21 {site}OPS-4"), True, "a wrong address changes nothing")
    fill("jira.acme.example", "OPS")
    back()
    me.tb.until("the new address", links, "https://jira.acme.example/browse/OPS-4")
    fill("", "")
    back()
    me.tb.until("no links once emptied", links, "")
    me.click_message("jira")
    me.tb.until("the email again", doc + "return !!doc?.getElementById('yes');")
    time.sleep(0.5)
    equal(me.tb.js(links, ""), True, "no links in emails opened later")
    equal(me.tb.js(text), before, "the text at the end")


def connect_calendars_and_contacts(me):
    shown = "return document.getElementById('address').value;"
    me.open_tab("Malimbe Settings")
    me.page_click("#accounts")
    me.open_tab("Calendars and Contacts")
    me.page_click("input[value=infomaniak]")
    equal(me.page_until("the address", shown), "https://sync.infomaniak.com", "Infomaniak")
    equal(me.page("return document.getElementById('email-line').hidden;"), True, "no email for Infomaniak")
    me.page_click("[data-copy=address]")
    me.page_until("Copied", "return document.getElementById('copied').textContent === 'Copied.';")
    equal(me.tb.js("return navigator.clipboard.readText();"), "https://sync.infomaniak.com", "the clipboard")

    me.page_click("input[value=ionos]")
    me.page_until("IONOS", "return document.getElementById('address').value === 'https://dav.mailbusiness.ionos.com';")
    equal(me.page("return document.getElementById('email').value;"), "me@example.com", "the username")
    me.page("""const c = document.getElementById("country"); c.value = "https://dav.mailbusiness.ionos.fr";
      c.dispatchEvent(new content.Event("change"));""")
    equal(me.page(shown), "https://dav.mailbusiness.ionos.fr", "IONOS France")

    for space, tab in (("calendar", "calendar"), ("addressbook", "addressBookTab")):
        me.open_tab("Calendars and Contacts")
        me.page_click(f"[data-space={space}]")
        me.tb.until(space, "return document.getElementById('tabmail').selectedTab.mode.name === args[0];", tab)
        # The page names these buttons: they must exist under those names.
        if space == "calendar":
            me.tb.until("Add Calendar…", "return document.getElementById('newCalendarSidebarButton')?.textContent.trim() === 'Add Calendar…';")
    me.tb.until("the address book", """const doc = document.getElementById("tabmail").selectedTab.browser?.contentDocument;
      const button = doc?.getElementById("booksPaneCreateBook");
      if (doc?.readyState !== "complete" || button?.title !== "Add address book") return false;  // it works once loaded
      button.click();
      return true;""")
    me.tb.until("Add remote Address Book", """const texts = (root) => [...root.querySelectorAll("*")].flatMap((x) =>
        [x.checkVisibility() ? x.textContent.trim() : "", ...(x.shadowRoot ? texts(x.shadowRoot) : [])]);
      return texts(document).some((t) => t === "Add remote Address Book");""")
    me.tb.press("Escape")


def assistant_needs_consent(me):
    me.open_tab("Malimbe Settings")
    equal(me.page("return document.getElementById('assistant').checked;"), False, "off by default")
    me.page_click("#assistant")
    me.page_until("the consent", "return !document.getElementById('consent').hidden;")
    equal(me.page("return document.getElementById('assistant').checked;"), False, "still off before the consent")
    me.page_click("#cancel")
    me.page_until("the consent to close", "return document.getElementById('consent').hidden;")
    equal("nativeMessaging" in me.permissions(), False, "permission after Cancel")
    me.page_click("#assistant")
    me.page_click("#agree")
    me.allow()
    me.page_until("the helper", "return document.getElementById('status').textContent.startsWith('Connected');")
    equal(me.tool("tbdraft.py", "ping")["bridge"], json.load(open(os.path.join(ROOT, "addon", "manifest.json")))["version"], "ping")


def draft_opens_and_is_not_sent(me):
    result = me.tool("tbdraft.py", "new", "--to", "zoe@acme.example", "--subject", "Report", "--body", "Hello Zoe")
    equal(result["saved_to_drafts"], True, "saved")
    if not me.tb.window("msgcompose"):
        raise Failure("no message window")
    equal(me.tb.js("return document.getElementById('msgSubject').value;"), "Report", "the subject")
    me.close_draft()
    equal(me.messages("Sent"), ["quote-2"], "Sent")


def proposal_moves_only_what_is_ticked(me):
    path = os.path.join(me.env["MALIMBE_CACHE"], "moves.json")
    with open(path, "w") as f:
        json.dump({"moves": [{"to": "Fairs", "title": "The fair", "ids": ["<fair@test.example>"]},
                             {"to": "Acme", "title": "The other quote", "ids": ["<other@test.example>"]}]}, f)
    equal(me.tool("tbmove.py", "propose", path)["waiting_for_approval"], True, "waiting")
    me.open_tab("Proposed Moves")
    me.page_until("both rows", "return document.querySelectorAll('.row').length === 2;")
    equal(me.messages("Inbox"), sorted(["fair", "html", "other", "jira", "jira-text"]), "nothing moves before the click")
    me.page_click("input[type=checkbox][aria-label='The other quote']")
    me.page_until("one message", "return document.getElementById('move').textContent === 'Move 1 Message';")
    me.page_click("#move")
    me.expect("Fairs", "fair")
    me.expect("Inbox", "html", "other", "jira", "jira-text")
    me.page_until("the result", "return document.getElementById('status').textContent === '1 message moved.';")
    results = [c["result"] for c in me.tool("tbmove.py", "status")["conversations"]]
    equal(results, ["moved", "waiting"], "the status")


def assistant_can_be_turned_off(me):
    me.open_tab("Malimbe Settings")
    me.page_click("#assistant")
    end = time.time() + 10
    while os.path.exists(os.path.join(me.env["MALIMBE_CACHE"], "bridge.sock")) or "nativeMessaging" in me.permissions():
        if time.time() > end:
            raise Failure("the helper or the permission is still there")
        time.sleep(0.1)


def theme_applies(me):
    me.open_folder("Inbox")
    state = me.tb.js("""const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
      const theme = await AddonManager.getAddonByID("theme@malimbe");
      if (theme.isActive) return "active too early";
      await theme.enable();
      return theme.isActive ? "active" : "refused";""")
    equal(state, "active", "the theme")
    me.tb.until("its stylesheet", "return getComputedStyle(document.documentElement).getPropertyValue('--malimbe-accent') !== '';")


TESTS = [move_conversation_from_the_menu_and_undo, move_to_a_recent_folder, mention_someone_by_typing,
         readable_emails_and_turning_them_off, jira_links, connect_calendars_and_contacts, assistant_needs_consent,
         draft_opens_and_is_not_sent, proposal_moves_only_what_is_ticked, assistant_can_be_turned_off, theme_applies]


# ---- run --------------------------------------------------------------------------

def run_tests(home, program):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "HOME": home, "CFFIXED_USER_HOME": home, "MALIMBE_CACHE": os.path.join(home, "cache"),
           "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"}
    for name in ("XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME"):
        env.pop(name, None)
    profile = prepare(home, port, env)
    log_path = os.path.join(home, "thunderbird.log")
    shutil.rmtree(OUT, ignore_errors=True)

    def log_text():
        with open(log_path, errors="replace") as f:
            return f.read()

    with open(log_path, "w") as log:
        tb = subprocess.Popen([program, "--headless", "--no-remote", "--marionette", "--profile", profile], env=env,
                              stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
    me = None
    try:
        end = time.time() + 60
        while "MALIMBE-TEST ready" not in log_text():
            if "MALIMBE-TEST failed" in log_text() or tb.poll() is not None or time.time() > end:
                raise Failure("the test mail isn't ready")
            time.sleep(0.1)
        me = Person(Marionette(port), env)
        me.tb.window("mail:3pane")
        me.tb.command("WebDriver:SetWindowRect", width=1280, height=900)
        print("Thunderbird", me.tb.js("return Services.appinfo.version;"))
        for test in TESTS:
            name, start = test.__name__.replace("_", " "), time.time()
            try:
                test(me)
            except Failure as e:
                raise Failure(f"{name}: {e}") from None
            print(f"ok {name} ({time.time() - start:.1f}s)", flush=True)
    except (Failure, OSError, subprocess.SubprocessError) as e:
        os.makedirs(OUT)
        shutil.copy(log_path, OUT)
        try:
            if me:
                me.tb.screenshot(os.path.join(OUT, "screenshot.png"))
        except (Failure, OSError):
            pass
        sys.exit(f"FAILED {e}\nSee {OUT}")
    finally:
        tb.terminate()
        try:
            tb.wait(10)
        except subprocess.TimeoutExpired:
            tb.kill()
            tb.wait()
    print("thunderbird: all tests passed")


def main():
    program = sys.argv[1] if len(sys.argv) > 1 else shutil.which("thunderbird") or MAC
    if not os.path.isfile(program):
        sys.exit("Thunderbird not found: give its path.")
    # In /tmp, because the path of the helper's socket has to be short.
    with tempfile.TemporaryDirectory(dir="/tmp", ignore_cleanup_errors=True) as home:
        run_tests(os.path.realpath(home), os.path.abspath(program))


if __name__ == "__main__":
    main()
