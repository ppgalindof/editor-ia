"""Read the ordinary public SermonAudio page when HTTP alone cannot render it."""
import re
from pathlib import Path
import sys
import time


ROOT = Path(__file__).resolve().parents[1]


def browser_metadata(url, extract, timeout=120):
    dependencies = ROOT / '.local/browser-deps'
    if dependencies.is_dir():
        sys.path.insert(0, str(dependencies))
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError as exc:
        raise ValueError('Navegador auxiliar indisponível. Execute ./scr/instalar-navegador.ps1.') from exc

    # Dedicated profile. If the website displays a verification, the operator can
    # complete it normally in the visible browser and the worker continues.
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch_persistent_context(
                str(ROOT / '.local/sermonaudio-browser'), channel='msedge', headless=False,
                locale='en-US', accept_downloads=False)
            try:
                page = browser.pages[0] if browser.pages else browser.new_page()
                page.goto(url, wait_until='domcontentloaded', timeout=45000)
                deadline = time.monotonic() + timeout
                label = re.compile(r'^(Download|Baixar)(?:\s+(?:sermon|message|pregação))?$', re.I)
                download = page.get_by_role('button', name=label).or_(
                    page.get_by_role('link', name=label)).filter(visible=True)
                clicked = False
                verification = False
                while time.monotonic() < deadline:
                    try:
                        verification = page.get_by_role('heading', name=re.compile(r'Performing security verification|Verificação de segurança', re.I)).first.is_visible()
                        fields, link = extract(page.content(), url)
                        if not link or not all(fields.get(k) for k in ('title','preacher','church','preached')):
                            accessible, accessible_link = extract(page.locator('body').aria_snapshot(timeout=3000), url)
                            fields.update(accessible)
                            link = link or accessible_link
                    except Error:
                        # The page can reload while the public site finishes its verification.
                        if page.is_closed(): raise
                        page.wait_for_timeout(750)
                        continue
                    if link and all(fields.get(k) for k in ('title','preacher','church','preached')):
                        return fields, link
                    if not clicked and not link and download.first.is_visible():
                        download.first.click(timeout=5000)
                        clicked = True
                    page.wait_for_timeout(750)
                if verification:
                    raise ValueError('O SermonAudio manteve a verificação de segurança ativa. Retome a produção e conclua a verificação no Edge, se disponível.')
                raise ValueError('O SermonAudio não exibiu os créditos e o download oficial. Confira a página pública e retome a produção.')
            finally:
                browser.close()
    except Error as exc:
        raise ValueError('Não foi possível abrir a página pública no Microsoft Edge. Confira a conexão e retome a produção.') from exc
