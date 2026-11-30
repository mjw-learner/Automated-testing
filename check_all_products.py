"""
全量产品页面报错检测脚本
========================
复用登录逻辑（headed 手动扫码），遍历产品首页下所有产品卡片链接，
逐个访问每个产品详情页并检测页面**可见正文**中是否含报错字样。

报错关键字：报错啦、404、403、对不起您所访问的页面飞走了、系统繁忙、出错啦、Not Found、Forbidden

运行方式：
    C:/Users/lenovo/AppData/Local/Programs/Python/Python313/python.exe tests/check_all_products.py
"""

import sys
import io
import time
import json
from playwright.sync_api import sync_playwright

# 修复 Windows GBK 控制台编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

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

BASE = "https://open.unionpay.com"


def get_visible_text(page):
    """获取页面可见正文文本（排除 SCRIPT/STYLE 及隐藏元素）"""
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


def collect_product_links(page):
    """从产品首页收集所有产品卡片链接（桌面版可见卡片）"""
    page.goto(BASE + "/tjweb/productHome/index#mdProviderTabAll", wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(3000)
    links = page.evaluate("""() => {
        const set = new Map();
        // 桌面版产品卡片
        const cards = document.querySelectorAll('a.product-all-body-content-card-item, a[class*="product-all-body-content-card"]');
        cards.forEach(a => {
            const href = a.getAttribute('href') || '';
            if ((href.includes('apiSvcId=') || href.includes('acproduct') || href.includes('product/detail?proId=')) && href.startsWith('/')) {
                const full = 'https://open.unionpay.com' + href.split('#')[0];
                if (!set.has(full)) set.set(full, (a.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 40));
            }
        });
        return Array.from(set.entries()).map(([u, t]) => ({ url: u, text: t }));
    }""")
    return links


def check_page(page, name, url, wait_ms=3000):
    """访问单个页面并检测可见正文报错"""
    r = {"name": name, "url": url, "status": "OK", "errors": [], "final_url": url, "title": "", "preview": ""}
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(wait_ms)
        r["final_url"] = page.url
        r["title"] = page.title()
        body = get_visible_text(page)
        r["preview"] = body.replace("\n", " ")[:150]
        for pat in ERROR_PATTERNS:
            if pat in body:
                r["errors"].append(pat)
        if r["errors"]:
            r["status"] = "ERROR"
    except Exception as e:
        r["status"] = "EXCEPTION"
        r["errors"].append(f"访问异常: {type(e).__name__}: {str(e)[:100]}")
    return r


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        print("=" * 70)
        print("  全量产品页面报错检测 - open.unionpay.com")
        print("=" * 70)
        print(">>> 请在弹出的浏览器中扫码登录（云闪付/银联APP）...\n")

        # ===== 登录（复用测试登录逻辑） =====
        page.goto("https://open.unionpay.com/tjweb/index")
        page.get_by_role("link", name="我是服务商").first.click()
        page.get_by_role("link", name="登录").first.click()
        page.get_by_role("link", name="统一账号登录").first.click()
        page.locator("#content-frame").content_frame.locator("#headerSwitchIcon").click(force=True, timeout=50000)
        page.wait_for_url("https://open.unionpay.com/tjweb/user/index", timeout=600000)
        page.wait_for_load_state("networkidle")
        print(">>> 登录成功！收集产品链接...\n")

        # ===== 收集产品链接 =====
        links = collect_product_links(page)
        print(f">>> 收集到 {len(links)} 个产品链接\n")

        all_results = []
        for i, item in enumerate(links):
            name = f"[{i+1}] {item['text']}"
            r = check_page(page, name, item["url"])
            all_results.append(r)
            icon = "❌" if r["status"] in ("ERROR", "EXCEPTION") else "✅"
            print(f"  {icon} {name}")
            if r["status"] == "ERROR":
                print(f"      发现报错: {r['errors']} | URL: {r['final_url']}")
            if r["status"] == "EXCEPTION":
                print(f"      访问异常: {r['errors']} | URL: {r['final_url']}")
            # 快速滚动显示（避免每次等待过长）

        # ===== 汇总 =====
        print("\n" + "=" * 70)
        print("  检测结果汇总")
        print("=" * 70)
        error_pages = [r for r in all_results if r["status"] == "ERROR"]
        exception_pages = [r for r in all_results if r["status"] == "EXCEPTION"]
        ok_pages = [r for r in all_results if r["status"] == "OK"]
        print(f"  总检测产品: {len(all_results)}")
        print(f"  正常: {len(ok_pages)}")
        print(f"  报错(页面含报错字样): {len(error_pages)}")
        print(f"  访问异常: {len(exception_pages)}")
        print()

        if error_pages or exception_pages:
            print("  ⚠️ 需要关注的页面：")
            for r in error_pages + exception_pages:
                print(f"    - {r['name']}")
                print(f"      URL: {r['final_url']}")
                print(f"      状态: {r['status']} | {r['errors']}")
                print(f"      页面摘要: {r['preview']}")
        else:
            print("  ✅ 所有产品页面均未发现报错字样")
        print()

        # 保存结果供报告更新
        with open("product_check_results.json", "w", encoding="utf-8") as f:
            json.dump({
                "total": len(all_results),
                "ok": len(ok_pages),
                "errors": error_pages,
                "exceptions": exception_pages,
            }, f, ensure_ascii=False, indent=2)
        print(">>> 结果已保存至 product_check_results.json")

        browser.close()


if __name__ == "__main__":
    main()
