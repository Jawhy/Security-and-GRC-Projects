from playwright.sync_api import sync_playwright

APPS = [
    "https://ddvalid.streamlit.app/",
    "https://tprmdemo.streamlit.app/",
    "https://incidenttracker.streamlit.app/",
    "https://compliancedashboard.streamlit.app/",
    "https://riskappetite.streamlit.app/",
]


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        for url in APPS:
            try:
                page.goto(url, wait_until="networkidle", timeout=60000)
                btn = page.get_by_text("Yes, get this app back up!")
                if btn.is_visible():
                    print(f"Waking {url}")
                    btn.click()
                    page.wait_for_timeout(20000)
                else:
                    print(f"OK: {url}")
            except Exception as err:
                print(f"Failed {url}: {err}")

        browser.close()


if __name__ == "__main__":
    main()
