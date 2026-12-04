"""Read-only diagnostic: prints page structure, never credentials or names."""
import os
import sys
from urllib.parse import quote, unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from playwright.sync_api import sync_playwright

from src import config
from src.scraper import create_browser

STRUCT = """() => ({
  selects: Array.from(document.querySelectorAll('select')).map(s => ({
    id: s.id, name: s.name, options: s.options.length,
    firstValue: s.options[0] ? s.options[0].value : null,
    selectedValue: s.options[s.selectedIndex] ? s.options[s.selectedIndex].value : null,
  })),
  tables: Array.from(document.querySelectorAll('table')).map(t => ({
    cls: t.className, rows: t.rows.length,
    headers: Array.from(t.querySelectorAll('th')).map(h => h.innerText.trim()),
  })),
  lmsLinks: Array.from(document.querySelectorAll('a'))
    .filter(a => /lms|go to/i.test(a.innerText))
    .map(a => ({ text: a.innerText.trim().slice(0, 40), href: (a.getAttribute('href') || '').slice(0, 120) })),
})"""


def dump(page, label):
    print(f"\n--- {label} ---")
    print("URL:", page.url)
    print("TITLE:", page.title())
    try:
        data = page.evaluate(STRUCT)
        print("SELECTS:", data["selects"])
        print("TABLES:", data["tables"])
        if data["lmsLinks"]:
            print("LMS_LINKS:", data["lmsLinks"])
    except Exception as exc:
        print("STRUCT_ERROR:", exc)


def main():
    with sync_playwright() as p:
        context = create_browser(p)
        page = context.new_page()
        page.set_default_timeout(30000)

        page.goto(config.CMS_URL, wait_until="networkidle")
        page.fill("#BodyPH_tbEnrollment", config.ENROLLMENT_NUMBER)
        page.fill("#BodyPH_tbPassword", config.PASSWORD)
        page.select_option("#BodyPH_ddlInstituteID", "1")
        page.select_option("#BodyPH_ddlSubUserType", "None")
        page.click("#BodyPH_btnLogin")
        try:
            page.wait_for_selector("#sideMenuList", timeout=30000)
        except Exception as exc:
            print("LOGIN_WAIT_ERROR:", exc)
            dump(page, "after CMS login (no sidebar)")
            return
        page.wait_for_load_state("networkidle")
        dump(page, "after CMS login")

        # Menu links near the LMS entry, without personal text.
        menu = page.evaluate("""() => {
          const root = document.querySelector('#sideMenuList') || document.querySelector('.sidebar-menu') || document.querySelector('aside');
          return root ? Array.from(root.querySelectorAll('a')).map((a, i) => ({i: i + 1, text: a.innerText.trim().slice(0, 40), href: (a.getAttribute('href') || '').slice(0, 80), target: a.getAttribute('target')})) : [];
        }""")
        print("MENU:", menu)

        page.goto("https://cms.bahria.edu.pk/Sys/Common/GoToLMS.aspx", wait_until="networkidle")
        dump(page, "after GoToLMS gateway")

        page.goto(config.LMS_ASSIGNMENTS_URL, wait_until="networkidle")
        dump(page, "assignments bare")

        semesters = page.evaluate("""() => Array.from(document.querySelectorAll('#semesterId option')).map(o => ({value: o.value, selected: o.selected}))""")
        print("SEMESTERS:", semesters)
        for sem in semesters[:3]:
            if not sem["value"]:
                continue
            url = f"{config.LMS_ASSIGNMENTS_URL}?s={quote(unquote(sem['value']))}"
            page.goto(url, wait_until="networkidle")
            dump(page, f"assignments semester selected={sem['selected']}")

            course = page.evaluate("""() => { const s = document.querySelector('#courseId'); if (!s) return null; const o = Array.from(s.options).find(x => x.value); return o ? o.value : null; }""")
            print("FIRST_COURSE_VALUE_LENGTH:", len(course) if course else 0)
            if course:
                course_url = f"{url}&oc={quote(unquote(course))}"
                page.goto(course_url, wait_until="networkidle")
                dump(page, "assignments course selected")
                rows = page.evaluate("""() => Array.from(document.querySelectorAll('table.table-hover tbody tr')).slice(1).map(r => { const c = r.querySelectorAll('td'); return {cells: c.length, action: c[6] ? c[6].innerText.trim().slice(0, 40) : '', smalls: c[7] ? Array.from(c[7].querySelectorAll('small')).map(s => ({cls: s.className, title: s.getAttribute('title'), text: s.innerText.trim()})) : []}; })""")
                print("ROWS:", rows[:5])
            break

        context.close()


if __name__ == "__main__":
    main()
