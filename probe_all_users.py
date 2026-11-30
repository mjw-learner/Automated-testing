# -*- coding: utf-8 -*-
"""
独立探测脚本（不改动 test_unionpay.py）：
登录后进入 topic/detail/9 业务专区，点击「所有用户」Tab，
统计“查看详情”链接的真实数量与可访问文本，并探测现有 CSS 定位
（li#11/15/16/18/19 的 .more）对应的 DOM 角色/文本，
用于后续用 role/text 定位改写“所有用户”Tab 代码。

用法： python tests/probe_all_users.py   （headed，需扫码登录）
"""
import sys

from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

LOGIN_URL = "https://open.unionpay.com/tjweb/index"
USER_INDEX_URL = "https://open.unionpay.com/tjweb/user/index"
TOPIC_URL = "https://open.unionpay.com/tjweb/topic/detail/9"


def login(context):
    page = context.new_page()
    page.goto(LOGIN_URL)
    page.get_by_role("link", name="我是服务商").first.click()
    page.get_by_role("link", name="登录").first.click()
    page.get_by_role("link", name="统一账号登录").first.click()
    try:
        page.locator("#content-frame").content_frame.locator("#headerSwitchIcon").click(
            force=True, timeout=5000
        )
    except Exception:
        print("[登录] 未找到 #headerSwitchIcon（默认即为扫码登录），继续……", flush=True)
    print("[登录] 二维码已显示，请在浏览器窗口中扫码登录……", flush=True)
    page.wait_for_url(USER_INDEX_URL, timeout=1200000)
    page.wait_for_load_state("networkidle")
    print("[登录] 登录成功", flush=True)
    page.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        login(context)

        page = context.new_page()
        page.goto(TOPIC_URL)
        page.wait_for_load_state("domcontentloaded")

        page.get_by_text("所有用户").click()
        page.wait_for_timeout(2000)

        # 1) 查看详情 link 数量
        view_detail = page.get_by_role("link", name="查看详情")
        vd_count = view_detail.count()
        print("\n== get_by_role('link', name='查看详情') 数量:", vd_count)
        for i in range(vd_count):
            try:
                print(f"   link#{i}: {view_detail.nth(i).inner_text().strip()!r}")
            except Exception as e:
                print(f"   link#{i}: ERR {e}")

        # 2) 所有 link 总数 + 前 25 个文本（观察是否还有“查看详情”之外的入口）
        all_links = page.get_by_role("link")
        print("\n== 所有 link 数量:", all_links.count())
        for i in range(min(25, all_links.count())):
            try:
                t = all_links.nth(i).inner_text().strip()
                if t:
                    print(f"   ALLlink#{i}: {t[:40]!r}")
            except Exception:
                pass

        # 3) 探测 .more 元素（仅探测用）：标签/class/role/文本/是否在 <a> 内
        more = page.locator(".more")
        print("\n== .more 数量:", more.count())
        for i in range(more.count()):
            try:
                info = more.nth(i).evaluate("""el => {
                    const a = el.closest('a');
                    return JSON.stringify({
                        tag: el.tagName,
                        cls: String(el.className),
                        role: el.getAttribute('role'),
                        text: (el.textContent||'').trim().slice(0,30),
                        insideLink: a ? ('<a href='+(a.getAttribute('href')||'')+'>') : null
                    });
                }""")
                print(f"   more#{i}: {info}")
            except Exception as e:
                print(f"   more#{i}: ERR {e}")

        # 4) 现有 CSS 定位对应的 li 文本（用于找 role/text 替代）
        css_sels = [
            ("li#11", "ul:nth-child(4) > li:nth-child(11)"),
            ("li#15", "li:nth-child(15)"),
            ("li#16", "li:nth-child(16)"),
            ("li#18", "li:nth-child(18)"),
            ("li#19", "li:nth-child(19)"),
        ]
        for name, sel in css_sels:
            try:
                txt = page.locator(sel).first.inner_text().strip()
                print(f"\n== {name} ({sel}) 文本前 300 字:\n{txt[:300]}")
            except Exception as e:
                print(f"\n== {name}: ERR {e}")

        context.close()
        browser.close()


if __name__ == "__main__":
    main()
