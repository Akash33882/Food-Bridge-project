"""Automated Edge check against a running demo server.

Run from the repository root:
    python tests/end_to_end/browser_smoke.py http://127.0.0.1:8014
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[2]
SERVER = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
EDGE = Path(os.getenv("FB_EDGE", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"))
OUTPUT = ROOT / ".browser-test"

class Browser:
    def __init__(self, socket):
        self.socket = socket
        self.id = 0
        self.errors = []

    def command(self, method, **params):
        self.id += 1
        call = self.id
        self.socket.send(json.dumps({"id":call,"method":method,"params":params}))
        while True:
            message = json.loads(self.socket.recv(timeout=15))
            if message.get("method") == "Runtime.exceptionThrown":
                details = message["params"]["exceptionDetails"]
                self.errors.append(details.get("exception", {}).get("description", details["text"]))
            if message.get("id") == call:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message["result"]

    def evaluate(self, expression):
        response = self.command("Runtime.evaluate",expression=expression,returnByValue=True,awaitPromise=True)
        if "exceptionDetails" in response:
            raise RuntimeError(response["exceptionDetails"]["text"])
        return response["result"].get("value")

    def wait(self, expression, seconds=8):
        deadline = time.monotonic()+seconds
        while time.monotonic()<deadline:
            if self.evaluate(expression):
                return
            time.sleep(.14)
        raise AssertionError(expression + " did not become true")

    def screenshot(self, filename):
        result = self.command("Page.captureScreenshot",format="png",captureBeyondViewport=False)
        (OUTPUT / filename).write_bytes(base64.b64decode(result["data"]))

    def size(self, width, height, mobile=False):
        self.command("Emulation.setDeviceMetricsOverride",width=width,height=height,deviceScaleFactor=1,mobile=mobile)

    def click(self, selector):
        self.evaluate("document.querySelector(" + json.dumps(selector) + ").click()")

    def go(self, route):
        self.evaluate("location.hash=" + json.dumps("#/" + route))

    def login(self, account):
        self.go("login")
        self.wait("!!document.querySelector('#auth-form')")
        assert self.evaluate("document.querySelector('#login-password').type === 'password'")
        self.click('#password-visibility')
        assert self.evaluate("document.querySelector('#login-password').type === 'text'")
        self.click('#password-visibility')
        assert self.evaluate("document.querySelector('#login-password').type === 'password'")
        self.evaluate("document.querySelector('[name=email]').value=" + json.dumps(account["email"]))
        self.evaluate("document.querySelector('[name=password]').value=" + json.dumps(account["password"]))
        self.click("#auth-form button[type=submit]")
        self.wait("location.hash==='#/dashboard' && !!document.querySelector('.dashboard-hero')")

    def logout(self):
        self.wait("!!document.querySelector('.workbar [data-action=logout]')")
        self.click(".workbar [data-action=logout]")
        self.wait("location.hash==='#/login' && !!document.querySelector('#auth-form')")
        assert not self.evaluate("!!document.querySelector('.workspace')")

def port_ready(directory):
    file = directory / "DevToolsActivePort"
    deadline = time.monotonic()+15
    while time.monotonic()<deadline:
        if file.exists() and file.stat().st_size:
            return int(file.read_text().splitlines()[0])
        time.sleep(.2)
    raise RuntimeError("Edge did not start its local debugging session.")

def run(browser):
    for domain in ("Runtime","Page","Network"):
        browser.command(domain+".enable")
    browser.command("Network.setBlockedURLs",urls=["https://tile.openstreetmap.org/*"])
    tile = base64.b64encode((ROOT/"frontend/vendor/images/marker-icon.png").read_bytes()).decode()
    browser.command("Page.addScriptToEvaluateOnNewDocument",source=f"""
        const networkFetch = window.fetch.bind(window);
        window.testTileStatus = 403;
        window.testTileSentOrigin = false;
        window.fetch = (url, options) => {{
          if (String(url).startsWith('https://tile.openstreetmap.org/')) {{
            window.testTileSentOrigin = options.referrerPolicy === 'strict-origin-when-cross-origin';
            const png = Uint8Array.from(atob({json.dumps(tile)}), char => char.charCodeAt(0));
            return Promise.resolve(new Response(png, {{status: window.testTileStatus, headers: {{'Content-Type':'image/png'}}}}));
          }}
          return networkFetch(url, options);
        }};
    """)
    browser.command("Emulation.setEmulatedMedia",features=[{"name":"prefers-reduced-motion","value":"reduce"}])
    browser.size(1440,1000)
    browser.command("Page.navigate",url=SERVER)
    browser.wait("!!document.querySelector('.hero-media img') && document.querySelector('.hero-media img').naturalWidth>0")
    browser.wait("typeof Chart==='function' && typeof L==='object' && !!document.querySelector('.logo svg')")
    assert browser.evaluate("document.querySelector('.hero h1').textContent.includes('Second Chance.')")
    assert browser.evaluate("document.documentElement.scrollWidth===document.documentElement.clientWidth")
    browser.screenshot("landing-desktop.png")
    browser.size(390,844,True)
    browser.wait("window.innerWidth===390")
    assert browser.evaluate("document.documentElement.scrollWidth===390")
    browser.screenshot("landing-mobile.png")
    browser.command("Emulation.setEmulatedMedia",features=[{"name":"prefers-reduced-motion","value":"reduce"}])
    browser.size(1440,1000)
    if not browser.evaluate("fetch('/api/v1/public').then(res => res.json()).then(data => data.recovery_email_available)"):
        browser.go("recovery")
        browser.wait("!!document.querySelector('#auth-form [name=email]')")
        browser.evaluate("document.querySelector('#auth-form [name=email]').value='recovery-test@example.test'")
        browser.click("#auth-form button[type=submit]")
        browser.wait("document.querySelector('#auth-form .error')?.textContent.includes('Recovery email is unavailable on this server.')")
        assert browser.evaluate("document.querySelector('#auth-form [name=email]').value === 'recovery-test@example.test'")
        assert browser.evaluate("!document.querySelector('#auth-form button[type=submit]').disabled")
    accounts = json.loads(subprocess.check_output([sys.executable,"-m","scripts.manage","demo-accounts","--json"],cwd=ROOT))
    for role in ("donor","ngo","volunteer","admin"):
        browser.login(accounts[role])
        assert browser.evaluate("!!document.querySelector('.workspace-label')")
        role_link = {"donor":"create","ngo":"discover","volunteer":"volunteers","admin":"users"}[role]
        assert browser.evaluate(f"!!document.querySelector('.sidebar a[href=\"#/{role_link}\"]')")
        if role == "donor":
            browser.screenshot("donor-dashboard.png")
            browser.go("create")
            browser.wait("!!document.querySelector('#donation-form')")
            browser.click('[data-action=step-next]')
            browser.wait("!document.querySelector('[data-step=\"1\"]').hidden")
            browser.click('[data-action=choose-map]')
            browser.wait("document.querySelector('#form-map .map-coordinate-tile') && !document.querySelector('#map-warning').hidden")
            assert browser.evaluate("window.testTileSentOrigin && !document.querySelector('#form-map .leaflet-tile-pane img')")
            browser.evaluate("""(() => {
                const map = document.querySelector('#form-map');
                const bounds = map.getBoundingClientRect();
                map.dispatchEvent(new MouseEvent('click', {bubbles:true, clientX:bounds.left + bounds.width/2, clientY:bounds.top + bounds.height/2}));
            })()""")
            browser.wait("document.querySelector('input[name=lat]').value && document.querySelector('input[name=lng]').value")
            browser.click('[data-action=choose-map]')
            browser.evaluate("window.testTileStatus = 200")
            browser.click('[data-action=choose-map]')
            browser.wait("document.querySelector('#form-map .leaflet-tile-pane img.leaflet-tile-loaded')")
            assert browser.evaluate("document.querySelector('#map-warning').hidden")
            browser.click('[data-action=choose-map]')
            browser.evaluate("window.testTileStatus = 403")
            for step in ("2","3"):
                browser.click('[data-action=step-next]')
                browser.wait("!document.querySelector('[data-step=\"" + step + "\"]').hidden")
            assert browser.evaluate("document.querySelector('#donor-safety-policy').textContent.includes('Donor food safety agreement')")
            assert not browser.evaluate("document.querySelector('[name=safety_policy_consent]').checked")
            browser.click('#final-submit button')
            browser.wait("document.activeElement.name==='safety_policy_consent' && location.hash==='#/create'")
            browser.go("analytics")
            browser.wait("!!document.querySelector('#month-chart')")
            assert browser.evaluate("!!Chart.getChart(document.querySelector('#month-chart'))")
            browser.go("settings")
            browser.wait("!!document.querySelector('#profile-form')")
            browser.evaluate("document.querySelector('[name=theme]').value='dark'")
            browser.click("#profile-form button[type=submit]")
            browser.wait("document.documentElement.dataset.theme==='dark'")
            browser.evaluate("document.querySelector('[name=theme]').value='light'")
            browser.click("#profile-form button[type=submit]")
            browser.wait("document.documentElement.dataset.theme==='light'")
        if role == "ngo":
            browser.go("map")
            browser.wait("!!document.querySelector('.leaflet-container') && !!document.querySelector('.listing-card')")
            browser.wait("!document.querySelector('#map-warning').hidden")
            browser.click('.listing-card a[href^="#/donation/"]')
            browser.wait("!!document.querySelector('[data-action=request]')")
            assert not browser.evaluate("!!document.querySelector('a[href^=\"tel:\"]')")
            browser.click('[data-action=request]')
            browser.wait("document.querySelector('#modal')?.open && document.querySelector('#modal').textContent.includes('The donor must approve')")
            browser.click('#modal [data-action=close-modal]')
            allocated = browser.evaluate("fetch('/api/v1/donations').then(r => r.json()).then(r => r.items.find(row => row.status === 'VOLUNTEER_ASSIGNED')?.id)")
            if allocated:
                browser.go(f"donation/{allocated}")
                browser.wait("!!document.querySelector('a[href^=\"tel:\"]') && !!document.querySelector('[data-action=copy-phone]')")
        if role == "volunteer":
            browser.go("volunteers")
            browser.wait("!!document.querySelector('#availability')")
            assert browser.evaluate("document.querySelector('[name=available]').checked")
        if role == "admin":
            browser.go("platform")
            browser.wait("!!document.querySelector('#platform-form')")
            assert browser.evaluate("document.body.textContent.includes('Database backups')")
        browser.logout()
    browser.go("")
    browser.wait("!!document.querySelector('#page-language')")
    for code, heading in [("kn","ಉತ್ತಮ ಆಹಾರಕ್ಕೆ"),("hi","अच्छे भोजन को"),("en","Good Food")]:
        browser.evaluate("(() => { const picker = document.querySelector('#page-language'); picker.value=" + json.dumps(code)
                         + "; picker.dispatchEvent(new Event('change',{bubbles:true})); })();")
        browser.wait("document.documentElement.lang===" + json.dumps(code) + " && document.querySelector('h1').textContent.includes(" + json.dumps(heading) + ")")
    assert not browser.errors, browser.errors
    print("Edge smoke passed: four logins, navigation, donation wizard, Chart.js, Leaflet fallback, light/dark and three locales.")

if __name__ == "__main__":
    OUTPUT.mkdir(exist_ok=True)
    profile = OUTPUT / ("edge-" + str(os.getpid()))
    process = subprocess.Popen([str(EDGE),"--headless=new","--disable-gpu","--no-first-run","--disable-background-networking",
        "--remote-debugging-port=0","--remote-allow-origins=*","--user-data-dir="+str(profile),"about:blank"],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    try:
        debugger=port_ready(profile)
        with urllib.request.urlopen(f"http://127.0.0.1:{debugger}/json/list",timeout=10) as response:
            targets=json.load(response)
        endpoint=next(target["webSocketDebuggerUrl"] for target in targets if target["type"]=="page")
        with connect(endpoint,max_size=12*1024*1024) as socket:
            run(Browser(socket))
    finally:
        process.terminate()
        process.wait(timeout=15)
