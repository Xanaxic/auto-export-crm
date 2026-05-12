"""
WhatsApp 采集引擎
通过 Google 搜索发现公开的 WhatsApp 号码和群邀请链接
"""
import re
import random
import time
from pathlib import Path
from typing import List, Dict, Callable, Optional

from core.scraper import ScraperBase
from core.google_search import GoogleSearchMixin
from core.database import LeadManager


# ── 正则模式 ─────────────────────────────────────────
PHONE_PATTERNS = [
    # wa.me 短链接: https://wa.me/1234567890 或 wa.me/1234567890
    r'(?:https?://)?wa\.me/(\+?\d{7,15})',
    # chat.whatsapp.com 群邀请: https://chat.whatsapp.com/ABC123xyz
    r'(?:https?://)?chat\.whatsapp\.com/([A-Za-z0-9+/=]{16,})',
    # 国际电话格式: +1 234 567 8900, +12345678900, +1-234-567-8900
    r'\+\d{1,4}[\s\-\.]?\(?\d{1,4}\)?[\s\-\.]?\d{1,4}[\s\-\.]?\d{1,4}[\s\-\.]?\d{1,4}[\s\-\.]?\d{0,4}',
    # "WhatsApp: +1234567890" 上下文
    r'(?:whatsapp|wa|WhatsApp|WA)[:：\s]+(\+?\d[\d\s\-\.\(\)]{7,18})',
    # api.whatsapp.com/send?phone= 格式
    r'(?:https?://)?api\.whatsapp\.com/send\?phone=(\+?\d{7,15})',
]

# 群邀请链接的邀请码模式
GROUP_INVITE_PATTERN = re.compile(
    r'(?:https?://)?chat\.whatsapp\.com/([A-Za-z0-9+/=]{16,})',
    re.IGNORECASE,
)

# wa.me 链接模式
WA_ME_PATTERN = re.compile(
    r'(?:https?://)?wa\.me/(\+?\d{7,15})',
    re.IGNORECASE,
)

# 从文本中提取国际电话
PHONE_REGEX = re.compile(
    r'\+\d{1,4}[\s\-\.]?\(?\d{1,4}\)?[\s\-\.]?\d{1,4}[\s\-\.]?\d{1,4}[\s\-\.]?\d{1,4}[\s\-\.]?\d{0,4}',
)

# WhatsApp 行内电话上下文
WA_CONTEXT_PHONE = re.compile(
    r'(?:whatsapp|wa|WhatsApp|WA)[:：\s]+(\+?\d[\d\s\-\.\(\)]{7,18})',
    re.IGNORECASE,
)


class WhatsAppScraper(ScraperBase, GoogleSearchMixin):
    """
    WhatsApp 采集器
    通过 Google 搜索发现公开的 WhatsApp 号码和群邀请链接。
    继承 ScraperBase（CDP 浏览器） + GoogleSearchMixin（Google 搜索交互）。
    """

    def __init__(self, headless: bool = True):
        ScraperBase.__init__(self, headless=headless)
        self._init_google_mixin()

    # ── 查询生成 ───────────────────────────────────────
    def _generate_whatsapp_queries(
        self, keyword: str, region: str = ""
    ) -> List[str]:
        """
        根据关键词和地区生成 WhatsApp 专用的 Google 搜索查询。
        优先找群链接（命中率高），再找号码。
        """
        base = f"{keyword} {region}".strip()

        queries = [
            # 1. WhatsApp 群链接（最优先 — 直接可加群）
            f'"{base}" "chat.whatsapp.com"',
            # 2. wa.me 链接
            f'"{keyword}" "wa.me" {region}'.strip(),
            # 3. WhatsApp 联系方式
            f'"{keyword}" whatsapp contact {region}'.strip(),
            # 4. WhatsApp 群组
            f'"{keyword}" whatsapp group {region}'.strip(),
            # 5. 直接搜索 WhatsApp + 关键词
            f'"{keyword}" whatsapp {region}'.strip(),
        ]

        return queries

    # ── 主入口 ─────────────────────────────────────────
    def search(
        self,
        keyword: str,
        target_count: int = 20,
        region: str = "",
        log_callback: Optional[Callable[[str], None]] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> List[Dict]:
        """
        执行 WhatsApp 采集
        """

        def log(msg: str):
            if log_callback:
                log_callback(msg)

        def progress(current: int, total: int):
            if progress_callback:
                progress_callback(current, total)

        def should_stop() -> bool:
            if stop_check:
                return stop_check()
            return False

        results: List[Dict] = []
        queries = self._generate_whatsapp_queries(keyword, region)

        log(f"[WhatsApp] 关键词: {keyword} | 地区: {region or '不限'} | 目标: {target_count}")
        log(f"[WhatsApp] 生成 {len(queries)} 个搜索查询")

        self.start()

        try:
            for qi, query in enumerate(queries):
                if should_stop():
                    log("[停止] 用户取消任务")
                    break
                if len(results) >= target_count:
                    break

                log(f"\n[查询 {qi+1}/{len(queries)}] {query}")

                # 执行 Google 搜索（复用父类方法）
                log("[搜索] 执行 Google 搜索...")
                search_ok = self._perform_search(query, log)

                # 检查验证
                if not search_ok or self._check_security_challenge():
                    self._handle_challenge(query, log, should_stop, f"查询{qi+1}")
                    # 验证通过后重新搜索
                    if not self._check_security_challenge():
                        self._perform_search(query, log)

                # 解析当前页结果
                page_results = self._parse_results()
                log(f"[解析] 第 1 页提取到 {len(page_results)} 条结果")

                page_idx = 1
                visited_urls = set()

                while len(results) < target_count:
                    if should_stop():
                        break

                    # 验证检查
                    if self._check_security_challenge():
                        self._handle_challenge(query, log, should_stop, f"查询{qi+1}/第{page_idx}页")
                        continue

                    if not page_results:
                        log("[结束] 没有更多结果")
                        break

                    for item in page_results:
                        if should_stop():
                            break
                        if len(results) >= target_count:
                            break

                        url = item.get("source_url", "")
                        if url in visited_urls:
                            continue
                        visited_urls.add(url)

                        # 从搜索摘要提取 WhatsApp 数据
                        snippet = item.get("snippet", "")
                        whatsapp_data = self._extract_whatsapp_from_text(
                            snippet + " " + item.get("name", "")
                        )

                        if not whatsapp_data:
                            # 摘要没有 → 访问落地页
                            log(f"  [访问] {item['name'][:35]}...")
                            whatsapp_data = self._extract_from_page(item["source_url"])

                        if whatsapp_data.get("phone"):
                            item["contact"] = whatsapp_data["phone"]
                            # 清理手机号用于展示
                            clean_phone = re.sub(r'[^\d+]', '', whatsapp_data["phone"])
                            log(f"    ✓ WhatsApp: {clean_phone[:20]}")
                        elif whatsapp_data.get("group_link"):
                            item["contact"] = whatsapp_data["group_link"]
                            log(f"    ✓ 群链接: {whatsapp_data['group_link'][:50]}")
                        elif whatsapp_data.get("wa_link"):
                            phone = re.sub(r'[^\d+]', '', whatsapp_data["wa_link"].split("/")[-1])
                            item["contact"] = f"wa.me/{phone}"
                            log(f"    ✓ wa.me: {phone}")
                        else:
                            item["contact"] = item.get("source_url", "")
                            log(f"    - 未找到 WhatsApp 数据")

                        # 存入数据库
                        note_parts = []
                        if whatsapp_data.get("group_link"):
                            note_parts.append(f"群链接: {whatsapp_data['group_link']}")
                        if whatsapp_data.get("group_name"):
                            note_parts.append(f"群名: {whatsapp_data['group_name']}")
                        note = "; ".join(note_parts)[:200] if note_parts else snippet[:200]

                        lead_id = LeadManager.add(
                            name=item.get("name", ""),
                            platform="WhatsApp",
                            source_url=item.get("source_url", ""),
                            contact=item.get("contact", ""),
                            country=region or "",
                            keyword=keyword,
                            note=note,
                        )

                        if lead_id:
                            results.append(item)
                            progress(len(results), target_count)
                            log(f"  ✓ {len(results)}. {item.get('name', '')[:40]}")

                        self.random_delay(2.0, 5.0)

                    if len(results) >= target_count:
                        break

                    # 翻页
                    if not self._go_to_next_page():
                        log("[结束] 无法翻页或到达末尾")
                        break
                    page_idx += 1
                    self.random_delay(4, 8)

                    # 重新解析当前页
                    page_results = self._parse_results()
                    log(f"[解析] 第 {page_idx} 页提取到 {len(page_results)} 条结果")

                # 查询间延迟
                if qi < len(queries) - 1 and len(results) < target_count:
                    log("[延迟] 查询间冷却 8-15s...")
                    self.random_delay(8, 15)

        except Exception as e:
            log(f"[异常] {e}")
        finally:
            self.close()

        log(f"[完成] 共采集 {len(results)} 条 WhatsApp 记录")
        return results

    # ── WhatsApp 数据提取 ───────────────────────────────
    def _extract_whatsapp_from_text(self, text: str) -> Dict:
        """
        从文本中提取 WhatsApp 相关数据
        返回 {'phone': ..., 'group_link': ..., 'wa_link': ..., 'group_name': ...}
        """
        result = {}

        # 1. 群邀请链接
        group_match = GROUP_INVITE_PATTERN.search(text)
        if group_match:
            result["group_link"] = f"https://chat.whatsapp.com/{group_match.group(1)}"

        # 2. wa.me 链接
        wa_match = WA_ME_PATTERN.search(text)
        if wa_match:
            result["wa_link"] = f"https://wa.me/{wa_match.group(1)}"

        # 3. 电话号码（WhatsApp 上下文优先）
        wa_ctx = WA_CONTEXT_PHONE.search(text)
        if wa_ctx:
            phone = self._normalize_phone(wa_ctx.group(1))
            if phone:
                result["phone"] = phone
        else:
            # 普通国际电话
            for match in PHONE_REGEX.finditer(text):
                phone = self._normalize_phone(match.group(0))
                if phone:
                    result["phone"] = phone
                    break

        return result

    def _extract_from_page(self, url: str) -> Dict:
        """
        访问目标页面，提取 WhatsApp 数据。
        覆写父类方法，改为提取 WhatsApp 特定内容。
        """
        result = {}
        try:
            page = self.context.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=15000)
                self.random_delay(1, 3)
                text = page.inner_text("body")
                result = self._extract_whatsapp_from_text(text)
            finally:
                page.close()
        except Exception:
            pass

        return result

    def _normalize_phone(self, phone: str) -> Optional[str]:
        """
        规范化电话号码
        返回纯数字格式如 +1234567890，或 None（无效号码）
        """
        if not phone:
            return None

        # 去掉所有非数字字符（保留 +）
        digits = re.sub(r'[^\d+]', '', phone)

        # 确保以 + 开头
        if not digits.startswith('+'):
            digits = '+' + digits

        # 至少 7 位数字
        digit_count = len(re.sub(r'[^\d]', '', digits))
        if digit_count < 7 or digit_count > 15:
            return None

        # 排除年份
        if re.match(r'^\+\d{4}$', digits):
            return None

        # 排除明显假阳性
        if digits.count('0') > digit_count * 0.7:
            return None

        return digits
