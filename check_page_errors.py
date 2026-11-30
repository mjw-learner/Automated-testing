"""
页面内容报错检测脚本
====================
复用登录逻辑（headed 手动扫码），遍历 test_unionpay.py 测试访问的主要页面，
检测每个页面 body 内容中是否包含报错字样：
    "报错啦"、"404"、"403"、"对不起，您所访问的页面飞走了"、"系统繁忙"、"出错啦"、"Not Found"、"Forbidden"

重点检测：
- 646-648 行：跨境电商海关申报服务（acproduct）→ "我要测试" 跳转的页面
- 1362-1364 行：区块链电子发票（api/detail）→ "业务申请" 跳转的页面

运行方式：
    C:/Users/lenovo/AppData/Local/Programs/Python/Python313/python.exe tests/check_page_errors.py
（会弹出浏览器，需要扫码登录）
"""

import sys
import io
import time
import re
from playwright.sync_api import sync_playwright

# 修复 Windows GBK 控制台编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# 报错关键字（页面内容中出现的报错特征）
ERROR_PATTERNS = [
    "报错啦",
    "404",
    "403",
    "对不起，您所访问的页面飞走了",
    "对不起，您访问的页面不存在",
    "系统繁忙",
    "出错啦",
    "Not Found",
    "Forbidden",
    "页面不存在",
    "访问异常",
]

# 需要检测的页面清单（与 test_unionpay.py 访问的页面对应）
PAGES_TO_CHECK = [
    # 首页
    ("首页", "https://open.unionpay.com/tjweb/index"),
    # 产品首页
    ("产品首页(全部产品)", "https://open.unionpay.com/tjweb/productHome/index#mdProviderTabAll"),
    # 客户案例列表
    ("客户案例列表", "https://open.unionpay.com/tjweb/productHome/customerCaseList"),
    # acproduct 页面（跨境电商海关申报服务 等）
    ("acproduct-支付工具(apiSvcId=3301)", "https://open.unionpay.com/tjweb/acproduct/list?apiSvcId=3301&skipRelativeId=3531"),
    # api/detail 页面（数字藏品）
    ("api/detail-数字藏品(apiSvcId=3501)", "https://open.unionpay.com/tjweb/api/detail?apiSvcId=3501"),
    # product/detail 页面（隐私计算平台）
    ("product/detail-隐私计算平台(proId=123)", "https://open.unionpay.com/tjweb/product/detail?proId=123"),
    # 重点：区块链电子发票 (api/detail)
    ("区块链电子发票(apiSvcId=572)", "https://open.unionpay.com/tjweb/api/detail?apiSvcId=572"),
]


def get_visible_text(page):
    """获取页面可见正文文本（排除 SCRIPT/STYLE 及隐藏元素，避免 JS 代码文本误报）"""
    return page.evaluate("""() => {
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        const parts = [];
        while (walker.nextNode()) {
            const n = walker.currentNode;
            const el = n.parentElement;
            if (!el || el.tagName === 'SCRIPT' || el.tagName === 'STYLE') continue;
            const r = el.getBoundingClientRect();
            const cs = getComputedStyle(el);
            if (r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden') {
                const t = n.textContent.trim();
                if (t) parts.push(t);
            }
        }
        return parts.join('\\n');
    }""")


def check_page_content(page, name, url, wait_ms=2500):
    """访问页面并检测可见内容是否含报错字样"""
    result = {
        "name": name,
        "url": url,
        "status": "OK",
        "errors": [],
        "final_url": url,
        "title": "",
        "body_preview": "",
    }
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(wait_ms)
        result["final_url"] = page.url
        result["title"] = page.title()

        # 仅检测可见正文（排除 SCRIPT/STYLE 文本，避免误报）
        body_text = get_visible_text(page)
        result["body_preview"] = body_text.replace("\n", " ")[:200]

        for pat in ERROR_PATTERNS:
            if pat in body_text:
                result["errors"].append(pat)

        # 判断是否有报错
        if result["errors"]:
            result["status"] = "ERROR"
    except Exception as e:
        result["status"] = "EXCEPTION"
        result["errors"].append(f"访问异常: {type(e).__name__}: {str(e)[:120]}")

    return result


def check_focus_646(page):
    """重点检测 646-648 行：跨境电商海关申报服务 → 我要测试"""
    result = []
    # 进入跨境电商海关申报服务 acproduct 页面
    url = "https://open.unionpay.com/tjweb/acproduct/list?apiSvcId=3301&skipRelativeId=3531"
    r1 = check_page_content(page, "跨境电商海关申报服务(acproduct 页面)", url)
    result.append(r1)

    # 点击"我要测试"（646-648 行对应操作）
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2000)
        link = page.get_by_role("link", name="我要测试")
        cnt = link.count()
        if cnt > 0:
            link.nth(1).click(timeout=10000) if cnt > 1 else link.first.click(timeout=10000)
            page.wait_for_timeout(8000)
            # 检测跳转后的页面（仅可见文本）
            final_url = page.url
            body_text = get_visible_text(page)
            errors = [p for p in ERROR_PATTERNS if p in body_text]
            result.append({
                "name": "【重点】跨境电商海关申报服务→我要测试(646-648行)",
                "url": url,
                "final_url": final_url,
                "title": page.title(),
                "status": "ERROR" if errors else "OK",
                "errors": errors,
                "body_preview": body_text.replace("\n", " ")[:200],
            })
            page.go_back()
            page.wait_for_timeout(1500)
        else:
            result.append({
                "name": "【重点】跨境电商海关申报服务→我要测试(646-648行)",
                "url": url,
                "final_url": page.url,
                "title": page.title(),
                "status": "NO_LINK",
                "errors": ["页面中未找到'我要测试'链接"],
            })
    except Exception as e:
        result.append({
            "name": "【重点】跨境电商海关申报服务→我要测试(646-648行)",
            "url": url,
            "final_url": page.url,
            "title": page.title(),
            "status": "EXCEPTION",
            "errors": [f"操作异常: {type(e).__name__}: {str(e)[:120]}"],
        })
    return result


def check_focus_1362(page):
    """重点检测 1362-1364 行：区块链电子发票 → 业务申请"""
    result = []
    url = "https://open.unionpay.com/tjweb/api/detail?apiSvcId=572"
    r1 = check_page_content(page, "区块链电子发票(api/detail 页面)", url)
    result.append(r1)

    # 点击"业务申请"（1362-1364 行对应操作）
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2000)
        link = page.get_by_role("link", name="业务申请")
        if link.count() > 0:
            link.first.click(timeout=10000)
            page.wait_for_timeout(8000)
            final_url = page.url
            body_text = get_visible_text(page)
            errors = [p for p in ERROR_PATTERNS if p in body_text]
            result.append({
                "name": "【重点】区块链电子发票→业务申请(1362-1364行)",
                "url": url,
                "final_url": final_url,
                "title": page.title(),
                "status": "ERROR" if errors else "OK",
                "errors": errors,
                "body_preview": body_text.replace("\n", " ")[:200],
            })
            page.go_back()
            page.wait_for_timeout(1500)
        else:
            result.append({
                "name": "【重点】区块链电子发票→业务申请(1362-1364行)",
                "url": url,
                "final_url": page.url,
                "title": page.title(),
                "status": "NO_LINK",
                "errors": ["页面中未找到'业务申请'链接"],
            })
    except Exception as e:
        result.append({
            "name": "【重点】区块链电子发票→业务申请(1362-1364行)",
            "url": url,
            "final_url": page.url,
            "title": page.title(),
            "status": "EXCEPTION",
            "errors": [f"操作异常: {type(e).__name__}: {str(e)[:120]}"],
        })
    return result


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        print("=" * 70)
        print("  页面内容报错检测 - open.unionpay.com")
        print("=" * 70)
        print(">>> 请在弹出的浏览器中扫码登录（云闪付/银联APP）...\n")

        # ===== 登录（复用测试登录逻辑） =====
        page.goto("https://open.unionpay.com/tjweb/index")
        page.get_by_role("link", name="我是服务商").first.click()
        page.get_by_role("link", name="登录").first.click()
        page.get_by_role("link", name="统一账号登录").first.click()
        page.locator("#content-frame").content_frame.locator("#headerSwitchIcon").click(force=True, timeout=50000)
        # 扫码登录默认激活
        page.wait_for_url("https://open.unionpay.com/tjweb/user/index", timeout=600000)
        page.wait_for_load_state("networkidle")
        print(">>> 登录成功！开始检测页面内容...\n")

        all_results = []

        # ===== 1. 常规页面检测 =====
        print("--- 1. 常规页面内容检测 ---")
        for name, url in PAGES_TO_CHECK:
            r = check_page_content(page, name, url)
            all_results.append(r)
            status_icon = "❌" if r["status"] in ("ERROR", "EXCEPTION") else "✅"
            print(f"  {status_icon} {name}")
            print(f"     URL: {r['final_url']}")
            if r["errors"]:
                print(f"     发现报错字样: {r['errors']}")
            print()

        # ===== 2. 重点检测 646-648 行 =====
        print("--- 2. 重点检测：跨境电商海关申报服务→我要测试 (646-648行) ---")
        for r in check_focus_646(page):
            all_results.append(r)
            status_icon = "❌" if r["status"] in ("ERROR", "EXCEPTION") else "✅"
            print(f"  {status_icon} {r['name']}")
            print(f"     URL: {r['final_url']}")
            if r["errors"]:
                print(f"     发现报错字样: {r['errors']}")
            print()

        # ===== 3. 重点检测 1362-1364 行 =====
        print("--- 3. 重点检测：区块链电子发票→业务申请 (1362-1364行) ---")
        for r in check_focus_1362(page):
            all_results.append(r)
            status_icon = "❌" if r["status"] in ("ERROR", "EXCEPTION") else "✅"
            print(f"  {status_icon} {r['name']}")
            print(f"     URL: {r['final_url']}")
            if r["errors"]:
                print(f"     发现报错字样: {r['errors']}")
            print()

        # ===== 汇总 =====
        print("=" * 70)
        print("  检测结果汇总")
        print("=" * 70)
        error_pages = [r for r in all_results if r["status"] in ("ERROR", "EXCEPTION")]
        ok_pages = [r for r in all_results if r["status"] not in ("ERROR", "EXCEPTION")]
        print(f"  总检测页面: {len(all_results)}")
        print(f"  正常页面: {len(ok_pages)}")
        print(f"  报错页面: {len(error_pages)}")
        print()
        if error_pages:
            print("  ❌ 发现报错的页面：")
            for r in error_pages:
                print(f"    - {r['name']}")
                print(f"      URL: {r['final_url']}")
                print(f"      报错字样: {r['errors']}")
        else:
            print("  ✅ 所有检测页面均未发现报错字样")
        print()

        browser.close()


if __name__ == "__main__":
    main()
