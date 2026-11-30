"""
重点页面登录态验证脚本
======================
登录后精确复现 test_unionpay.py 中的两个重点操作：
1. 646-648 行：跨境电商海关申报服务（acproduct）→ 点击"我要测试" → 检查跳转页面内容
2. 1362-1364 行：区块链电子发票（api/detail）→ 点击"业务申请" → 检查页面内容

检测页面可见正文中是否含报错字样：报错啦、404、403、对不起、飞走了、系统繁忙、出错啦、Not Found、Forbidden

运行方式：
    C:/Users/lenovo/AppData/Local/Programs/Python/Python313/python.exe -X utf8 tests/check_focus_pages.py
"""

import sys
import io
import time
import json
from playwright.sync_api import sync_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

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


def analyze(page, label, wait_ms=3000):
    """分析当前页面内容"""
    body = get_visible_text(page)
    errors = [p for p in ERROR_PATTERNS if p in body]
    return {
        "label": label,
        "url": page.url,
        "title": page.title(),
        "errors": errors,
        "has_error": len(errors) > 0,
        "preview": body.replace("\n", " ")[:300],
    }


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        print("=" * 70)
        print("  重点页面登录态验证 - 646-648 / 1362-1364")
        print("=" * 70)
        print(">>> 请在弹出的浏览器中扫码登录（云闪付/银联APP）...\n")

        # ===== 登录 =====
        page.goto(BASE + "/tjweb/index")
        page.get_by_role("link", name="我是服务商").first.click()
        page.get_by_role("link", name="登录").first.click()
        page.get_by_role("link", name="统一账号登录").first.click()
        page.locator("#content-frame").content_frame.locator("#headerSwitchIcon").click(force=True, timeout=50000)
        page.wait_for_url("https://open.unionpay.com/tjweb/user/index", timeout=600000)
        page.wait_for_load_state("networkidle")
        print(">>> 登录成功！开始重点页面验证...\n")

        results = []

        # =========================================================
        # 重点1：646-648 行 跨境电商海关申报服务 → 我要测试
        # =========================================================
        print("--- 重点1：跨境电商海关申报服务 → 我要测试 (646-648行) ---")
        # 进入产品首页，找到跨境电商海关申报服务 acproduct 链接
        page.goto(BASE + "/tjweb/productHome/index#mdProviderTabAll", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)
        # 收集跨境电商海关申报服务链接
        links = page.evaluate("""() => {
            const out = [];
            document.querySelectorAll('a').forEach(a => {
                const href = a.getAttribute('href') || '';
                const text = (a.textContent || '').trim().replace(/\\s+/g, ' ');
                if (text.includes('跨境电商海关申报服务') && (href.includes('acproduct') || href.includes('apiSvcId'))) {
                    out.push({ href: href, text: text.slice(0, 50) });
                }
            });
            return out;
        }""")
        # 去重并取 acproduct 链接（第一个）
        seen = set()
        ac_url = None
        for l in links:
            full = BASE + l["href"].split("#")[0]
            if full not in seen and "acproduct" in l["href"]:
                seen.add(full)
                ac_url = full
                break
        if not ac_url:
            # 兜底：用银联签约支付 acproduct
            ac_url = BASE + "/tjweb/acproduct/list?apiSvcId=3301&skipRelativeId=3531"
        print(f"  使用 acproduct URL: {ac_url}")

        # 访问 acproduct 页面
        page.goto(ac_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)
        results.append(analyze(page, "跨境电商海关申报服务 acproduct 页面"))

        # 点击"我要测试"
        try:
            link = page.get_by_role("link", name="我要测试")
            cnt = link.count()
            print(f"  找到'我要测试'链接数: {cnt}")
            if cnt > 0:
                idx = 1 if cnt > 1 else 0
                # 记录链接 href
                href = link.nth(idx).get_attribute("href") or ""
                print(f"  '我要测试' href: {href}")
                link.nth(idx).click(timeout=10000)
                page.wait_for_timeout(8000)
                results.append(analyze(page, "【646-648】跨境电商海关申报服务→我要测试(跳转后)"))
            else:
                results.append({"label": "【646-648】我要测试", "url": page.url, "title": page.title(),
                                "errors": ["未找到'我要测试'链接"], "has_error": True, "preview": ""})
        except Exception as e:
            results.append({"label": "【646-648】我要测试", "url": page.url, "title": page.title(),
                            "errors": [f"操作异常: {type(e).__name__}: {str(e)[:100]}"], "has_error": True, "preview": ""})

        # 返回产品页
        try:
            page.go_back()
            page.wait_for_timeout(2000)
        except Exception:
            pass

        # =========================================================
        # 重点2：1362-1364 行 区块链电子发票 → 业务申请
        # =========================================================
        print("\n--- 重点2：区块链电子发票 → 业务申请 (1362-1364行) ---")
        # 找到区块链电子发票 apiSvcId（从科技分类产品列表找）
        page.goto(BASE + "/tjweb/productHome/index#mdProviderTabAll", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)
        page.get_by_role("link", name="科技", exact=True).click(timeout=15000)
        page.wait_for_timeout(2000)
        block_url = None
        try:
            blk = page.get_by_role("link", name="区块链电子发票")
            if blk.count() > 0:
                href = blk.first.get_attribute("href") or ""
                block_url = BASE + href if href.startswith("/") else href
                print(f"  区块链电子发票 href: {href}")
            else:
                print("  未在产品列表找到'区块链电子发票'，使用 apiSvcId=572")
        except Exception as e:
            print(f"  查找异常: {type(e).__name__}")
        if not block_url:
            block_url = BASE + "/tjweb/api/detail?apiSvcId=572"

        page.goto(block_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)
        results.append(analyze(page, "区块链电子发票 api/detail 页面"))

        # 点击"业务申请"
        try:
            link = page.get_by_role("link", name="业务申请")
            if link.count() > 0:
                href = link.first.get_attribute("href") or ""
                onclick = link.first.get_attribute("onclick") or ""
                print(f"  '业务申请' href: {href} | onclick: {onclick[:60]}")
                link.first.click(timeout=10000)
                page.wait_for_timeout(8000)
                results.append(analyze(page, "【1362-1364】区块链电子发票→业务申请(点击后)"))
            else:
                results.append({"label": "【1362-1364】业务申请", "url": page.url, "title": page.title(),
                                "errors": ["未找到'业务申请'链接"], "has_error": True, "preview": ""})
        except Exception as e:
            results.append({"label": "【1362-1364】业务申请", "url": page.url, "title": page.title(),
                            "errors": [f"操作异常: {type(e).__name__}: {str(e)[:100]}"], "has_error": True, "preview": ""})

        # ===== 汇总输出 =====
        print("\n" + "=" * 70)
        print("  重点页面验证结果")
        print("=" * 70)
        for r in results:
            icon = "❌" if r["has_error"] else "✅"
            print(f"\n  {icon} {r['label']}")
            print(f"     URL: {r['url']}")
            print(f"     标题: {r['title']}")
            if r["errors"]:
                print(f"     报错字样: {r['errors']}")
            if r.get("preview"):
                print(f"     内容: {r['preview'][:150]}")

        error_items = [r for r in results if r["has_error"]]
        print("\n" + "-" * 70)
        if error_items:
            print(f"  ❌ 发现 {len(error_items)} 个页面含报错字样")
        else:
            print("  ✅ 重点页面均未发现报错字样")
        print()

        # 保存结果
        with open("focus_check_results.json", "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(">>> 结果已保存至 focus_check_results.json")

        browser.close()


if __name__ == "__main__":
    main()
