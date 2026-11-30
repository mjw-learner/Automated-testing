# -*- coding: utf-8 -*-
"""
独立检测脚本（不改动 test_unionpay.py）：
复现 test_业务专区 中「机构用户」与「所有用户」两个 Tab 的弹窗打开逻辑，
并捕获每个弹窗的 URL 与标题，用于准确报告成功打开了哪些子模块。

用法：
    python tests/check_tabs_popup.py

说明：
- 以 headed 模式启动浏览器，需要手动扫码登录（登录页会显示二维码）。
- 「机构用户」Tab：遍历所有「查看详情」，打开弹窗并捕获信息后关闭（与原代码一致）。
- 「所有用户」Tab：按原代码的 7 个定位器打开弹窗并捕获信息（原代码不关闭，这里捕获后关闭以免遗留大量窗口）。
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
    """复现 logged_context fixture 的扫码登录流程。"""
    page = context.new_page()
    page.goto(LOGIN_URL)
    page.get_by_role("link", name="我是服务商").first.click()
    page.get_by_role("link", name="登录").first.click()
    page.get_by_role("link", name="统一账号登录").first.click()
    page.locator("#content-frame").content_frame.locator("#headerSwitchIcon").click(force=True, timeout=50000)
    print("[登录] 二维码已显示，请在浏览器窗口中扫码登录……")
    page.wait_for_url(USER_INDEX_URL, timeout=1200000)
    page.wait_for_load_state("networkidle")
    print("[登录] 登录成功")
    page.close()


def capture(popup, tag):
    """等待弹窗加载，捕获 URL / 标题 / 主标题，随后关闭。返回信息 dict。"""
    info = {"ok": False, "title": "", "heading": "", "url": ""}
    try:
        popup.wait_for_load_state("domcontentloaded", timeout=20000)
        info["url"] = popup.url
        try:
            info["title"] = popup.title()
        except Exception:
            info["title"] = "(无法读取标题)"
        try:
            heading = popup.locator("h1, h2, h3").first.text_content(timeout=3000)
            info["heading"] = (heading or "").strip()
        except Exception:
            info["heading"] = ""
        info["ok"] = True
        print(f"[{tag}] 打开成功 | 标题: {info['title']} | 主标题: {info['heading']} | URL: {info['url']}")
    except Exception as e:
        print(f"[{tag}] 打开失败: {type(e).__name__}: {e}")
    finally:
        try:
            popup.close()
        except Exception:
            pass
    return info


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        login(context)

        page = context.new_page()
        page.goto(TOPIC_URL)
        page.wait_for_load_state("domcontentloaded")

        # ========== 机构用户 Tab ==========
        print("\n===== 机构用户 Tab =====")
        page.get_by_text("机构用户").first.click()
        page.wait_for_timeout(2000)
        _count = page.get_by_role("link", name="查看详情").count()
        print(f"[机构用户] 共发现 {_count} 个「查看详情」链接")
        jg_opened = []
        for _i in range(_count):
            tag = f"机构用户/查看详情#{_i}"
            try:
                with page.expect_popup(timeout=10000) as _popup_info:
                    page.get_by_role("link", name="查看详情").nth(_i).click(force=True, timeout=5000)
                _popup = _popup_info.value
            except Exception as e:
                print(f"[{tag}] 打开失败: {type(e).__name__}: {e}")
                continue
            info = capture(_popup, tag)
            jg_opened.append((_i, info))

        # ========== 所有用户 Tab ==========
        print("\n===== 所有用户 Tab =====")
        page.get_by_text("所有用户").click()
        page.wait_for_timeout(1500)

        sy_actions = [
            ("所有用户/查看详情#4", lambda pg: pg.get_by_role("link", name="查看详情").nth(4).click()),
            ("所有用户/查看详情#5", lambda pg: pg.get_by_role("link", name="查看详情").nth(5).click()),
            ("所有用户/li#11", lambda pg: pg.locator("ul:nth-child(4) > li:nth-child(11) > .coll-pro-itme-right > .coll-pro-itme-top > .more").click()),
            ("所有用户/li#15", lambda pg: pg.locator("li:nth-child(15) > .coll-pro-itme-right > .coll-pro-itme-top > .more").click()),
            ("所有用户/li#16", lambda pg: pg.locator("li:nth-child(16) > .coll-pro-itme-right > .coll-pro-itme-top > .more").click()),
            ("所有用户/li#18", lambda pg: pg.locator("li:nth-child(18) > .coll-pro-itme-right > .coll-pro-itme-top > .more").click()),
            ("所有用户/li#19", lambda pg: pg.locator("li:nth-child(19) > .coll-pro-itme-right > .coll-pro-itme-top > .more").click()),
        ]
        sy_opened = []
        for tag, action in sy_actions:
            try:
                with page.expect_popup(timeout=10000) as _popup_info:
                    action(page)
                _popup = _popup_info.value
            except Exception as e:
                print(f"[{tag}] 打开失败: {type(e).__name__}: {e}")
                continue
            info = capture(_popup, tag)
            sy_opened.append((tag, info))

        context.close()
        browser.close()

        # ========== 汇总 ==========
        print("\n===== 汇总 =====")
        print("【机构用户】成功打开并关闭的子模块：")
        ok_jg = [x for x in jg_opened if x[1]["ok"]]
        for _i, info in ok_jg:
            print(f"  #{_i}: 标题={info['title']} | 主标题={info['heading']} | {info['url']}")
        print(f"  合计成功 {len(ok_jg)}/{_count}")

        print("【所有用户】成功打开的子模块（原代码未关闭）：")
        ok_sy = [x for x in sy_opened if x[1]["ok"]]
        for tag, info in ok_sy:
            print(f"  {tag}: 标题={info['title']} | 主标题={info['heading']} | {info['url']}")
        print(f"  合计成功 {len(ok_sy)}/{len(sy_actions)}")


if __name__ == "__main__":
    main()
