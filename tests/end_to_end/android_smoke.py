"""Check an installed debug APK through its ADB-forwarded WebView debugger."""
import json
import subprocess
import sys
import urllib.request

from websockets.sync.client import connect

from browser_smoke import Browser, OUTPUT, ROOT

def run(port):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=10) as response:
        targets = json.load(response)
    endpoint = next(target["webSocketDebuggerUrl"] for target in targets if target["type"] == "page")
    accounts = json.loads(subprocess.check_output(
        [sys.executable, "-m", "scripts.manage", "demo-accounts", "--json"], cwd=ROOT))
    with connect(endpoint, max_size=12 * 1024 * 1024) as socket:
        browser = Browser(socket)
        for domain in ("Runtime", "Page", "Network"):
            browser.command(domain + ".enable")
        browser.command("Network.setCacheDisabled", cacheDisabled=True)
        browser.command("Page.reload", ignoreCache=True)
        try:
            browser.wait("!!document.querySelector('.hero h1') && typeof Chart==='function' && typeof L==='object'", seconds=20)
        except AssertionError:
            print(browser.evaluate("({url:location.href,text:document.body?.innerText.slice(0,250),scripts:[typeof Chart,typeof L],ready:document.readyState})"))
            print(browser.errors)
            raise
        assert browser.evaluate("location.hostname==='10.0.2.2'")
        browser.login(accounts["donor"])
        browser.go("create")
        browser.wait("!!document.querySelector('#donation-form')")
        browser.click("[data-action=step-next]")
        browser.wait("!document.querySelector('[data-step=\"1\"]').hidden")
        browser.go("analytics")
        browser.wait("!!document.querySelector('#month-chart') && !!Chart.getChart(document.querySelector('#month-chart'))")
        OUTPUT.mkdir(exist_ok=True)
        browser.screenshot("android-analytics.png")
        browser.logout()
        assert not browser.errors, browser.errors
    print("Android WebView smoke passed: emulator backend, assets, sign-in, donation wizard, charts and sign-out.")

if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 9227)
