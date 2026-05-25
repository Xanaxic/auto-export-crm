from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QSpinBox, QComboBox, QPushButton,
    QCheckBox, QGroupBox, QMessageBox, QTextEdit, QRadioButton, QButtonGroup,
    QSizePolicy, QLabel,
)
from PyQt6.QtCore import Qt
from pathlib import Path
import json
import yaml

from ui.widgets import hint_label, page_scroll

CONFIG_DIR = Path(__file__).parent.parent.parent / "config"

_LABEL_W = 88


def _field_row(*widgets, stretch_index: int | None = None) -> QWidget:
    """表单右侧控件行：水平排列，避免与标签列重叠。"""
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    for i, w in enumerate(widgets):
        if w is None:
            lay.addStretch(1)
        elif isinstance(w, QLabel) and w.minimumWidth() == 0:
            lay.addWidget(w)
        else:
            lay.addWidget(w, 1 if stretch_index == i else 0)
    return box


class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()
        self._templates: list = []
        self.setup_ui()
        self.load_settings()

    def setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        content = QWidget()
        content.setMinimumWidth(720)
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(4, 0, 12, 20)

        # ===== 触达模式 =====
        mode_group = QGroupBox("触达模式")
        mode_layout = QVBoxLayout(mode_group)
        mode_layout.setSpacing(10)
        mode_layout.setContentsMargins(16, 22, 16, 16)
        self.mode_group = QButtonGroup(self)
        self.semi_radio = QRadioButton("半自动模式（推荐：复制消息，手动发送，保护账号）")
        self.auto_radio = QRadioButton("全自动模式（自动填写并发送）")
        self.mode_group.addButton(self.semi_radio, 0)
        self.mode_group.addButton(self.auto_radio, 1)
        mode_layout.addWidget(self.semi_radio)
        mode_layout.addWidget(self.auto_radio)
        layout.addWidget(mode_group)

        # ===== 代理配置 =====
        proxy_group = QGroupBox("代理配置")
        proxy_outer = QVBoxLayout(proxy_group)
        proxy_outer.setSpacing(12)
        proxy_outer.setContentsMargins(16, 22, 16, 16)

        self.proxy_auto = QCheckBox("自动检测系统代理")
        proxy_outer.addWidget(self.proxy_auto)

        proxy_form = QFormLayout()
        proxy_form.setSpacing(12)
        proxy_form.setContentsMargins(0, 0, 0, 0)
        proxy_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        proxy_form.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        proxy_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        proxy_form.setHorizontalSpacing(16)
        proxy_form.setVerticalSpacing(12)

        self.proxy_type = QComboBox()
        self.proxy_type.addItems(["http", "https", "socks5"])
        self.proxy_type.setFixedWidth(140)

        self.proxy_host = QLineEdit("127.0.0.1")
        self.proxy_port = QSpinBox()
        self.proxy_port.setRange(1, 65535)
        self.proxy_port.setValue(7890)
        self.proxy_port.setFixedWidth(110)

        port_lbl = QLabel("端口")
        port_lbl.setFixedWidth(40)
        host_row = _field_row(self.proxy_host, port_lbl, self.proxy_port, stretch_index=0)

        self.proxy_user = QLineEdit()
        self.proxy_user.setPlaceholderText("可选，留空表示无需认证")
        self.proxy_pass = QLineEdit()
        self.proxy_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.proxy_pass.setPlaceholderText("可选")

        proxy_form.addRow(self._form_label("代理类型"), self.proxy_type)
        proxy_form.addRow(self._form_label("主机"), host_row)
        proxy_form.addRow(self._form_label("用户名"), self.proxy_user)
        proxy_form.addRow(self._form_label("密码"), self.proxy_pass)
        proxy_outer.addLayout(proxy_form)

        self.test_proxy_btn = QPushButton("测试代理连通性")
        self.test_proxy_btn.setObjectName("primary_btn")
        self.test_proxy_btn.setFixedWidth(160)
        self.test_proxy_btn.clicked.connect(self.test_proxy)
        test_row = QHBoxLayout()
        test_row.addWidget(self.test_proxy_btn)
        test_row.addStretch()
        proxy_outer.addLayout(test_row)
        layout.addWidget(proxy_group)

        # ===== 频率控制 =====
        freq_group = QGroupBox("触达频率控制")
        freq_form = QFormLayout(freq_group)
        freq_form.setSpacing(12)
        freq_form.setContentsMargins(16, 22, 16, 16)
        freq_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        freq_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        freq_form.setHorizontalSpacing(16)
        freq_form.setVerticalSpacing(12)

        self.daily_limit = QSpinBox()
        self.daily_limit.setRange(1, 500)
        self.daily_limit.setValue(50)
        self.daily_limit.setFixedWidth(110)

        self.interval_min = QSpinBox()
        self.interval_min.setRange(5, 600)
        self.interval_min.setValue(30)
        self.interval_min.setFixedWidth(110)

        self.interval_max = QSpinBox()
        self.interval_max.setRange(5, 600)
        self.interval_max.setValue(120)
        self.interval_max.setFixedWidth(110)

        freq_form.addRow(self._form_label("每日上限"), self.daily_limit)
        freq_form.addRow(self._form_label("间隔最小"), self.interval_min)
        freq_form.addRow(self._form_label("间隔最大"), self.interval_max)
        layout.addWidget(freq_group)

        # ===== 话术模板 =====
        tmpl_group = QGroupBox("私信话术模板")
        tmpl_outer = QVBoxLayout(tmpl_group)
        tmpl_outer.setSpacing(12)
        tmpl_outer.setContentsMargins(16, 22, 16, 16)

        tmpl_form = QFormLayout()
        tmpl_form.setSpacing(12)
        tmpl_form.setContentsMargins(0, 0, 0, 0)
        tmpl_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        tmpl_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        tmpl_form.setHorizontalSpacing(16)
        tmpl_form.setVerticalSpacing(12)

        self.tmpl_combo = QComboBox()
        self.tmpl_combo.currentIndexChanged.connect(self._on_template_selected)
        self.add_tmpl_btn = QPushButton("新增")
        self.add_tmpl_btn.setFixedWidth(72)
        self.add_tmpl_btn.clicked.connect(self._add_template)
        self.del_tmpl_btn = QPushButton("删除")
        self.del_tmpl_btn.setObjectName("danger_btn")
        self.del_tmpl_btn.setFixedWidth(72)
        self.del_tmpl_btn.clicked.connect(self._delete_template)
        select_row = _field_row(self.tmpl_combo, self.add_tmpl_btn, self.del_tmpl_btn, stretch_index=0)

        self.tmpl_name = QLineEdit()
        self.tmpl_name.setPlaceholderText("如：英文标准问候")

        tmpl_form.addRow(self._form_label("选择模板"), select_row)
        tmpl_form.addRow(self._form_label("名称"), self.tmpl_name)
        tmpl_outer.addLayout(tmpl_form)

        tmpl_outer.addWidget(hint_label(
            "可用变量：{name} 客户名称 · {platform} 平台 · {keyword} 关键词 · {country} 国家"
        ))

        self.tmpl_text = QTextEdit()
        self.tmpl_text.setPlaceholderText(
            "在此输入私信内容，例如：\n"
            "Hi {name}, we are a professional car export company from China..."
        )
        self.tmpl_text.setMinimumHeight(150)
        self.tmpl_text.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.MinimumExpanding
        )
        tmpl_outer.addWidget(self.tmpl_text)

        save_tmpl_row = QHBoxLayout()
        save_tmpl_row.addStretch()
        self.save_tmpl_btn = QPushButton("保存此模板")
        self.save_tmpl_btn.setObjectName("primary_btn")
        self.save_tmpl_btn.clicked.connect(self._save_template)
        save_tmpl_row.addWidget(self.save_tmpl_btn)
        tmpl_outer.addLayout(save_tmpl_row)
        layout.addWidget(tmpl_group)

        save_row = QHBoxLayout()
        save_row.addStretch()
        self.save_btn = QPushButton("保存设置")
        self.save_btn.setObjectName("success_btn")
        self.save_btn.setMinimumWidth(120)
        self.save_btn.clicked.connect(self.save_settings)
        save_row.addWidget(self.save_btn)
        layout.addLayout(save_row)

        scroll = page_scroll(content)
        scroll.setMinimumWidth(740)
        outer.addWidget(scroll)

    @staticmethod
    def _form_label(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("form_label")
        lbl.setFixedWidth(_LABEL_W)
        lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        return lbl

    def load_settings(self):
        try:
            settings_path = CONFIG_DIR / "settings.yaml"
            if settings_path.exists():
                with open(settings_path, "r", encoding="utf-8") as f:
                    cfg = yaml.safe_load(f)
                proxy = cfg.get("proxy", {})
                self.proxy_auto.setChecked(proxy.get("auto_detect", True))
                self.proxy_type.setCurrentText(proxy.get("type", "http"))
                self.proxy_host.setText(proxy.get("host", "127.0.0.1"))
                self.proxy_port.setValue(proxy.get("port", 7890))
                self.proxy_user.setText(proxy.get("username", ""))
                self.proxy_pass.setText(proxy.get("password", ""))

                msg = cfg.get("messenger", {})
                mode = msg.get("mode", "semi")
                if mode == "auto":
                    self.auto_radio.setChecked(True)
                else:
                    self.semi_radio.setChecked(True)
                self.daily_limit.setValue(msg.get("daily_limit", 50))
                self.interval_min.setValue(msg.get("interval_min", 30))
                self.interval_max.setValue(msg.get("interval_max", 120))

            tmpl_path = CONFIG_DIR / "templates.json"
            if tmpl_path.exists():
                with open(tmpl_path, "r", encoding="utf-8") as f:
                    self._templates_data = json.load(f)
                self._templates = self._templates_data.get("templates", [])
            else:
                self._templates = []
            self._refresh_template_combo()
        except Exception as e:
            QMessageBox.warning(self, "警告", f"读取配置失败: {e}")

    def _refresh_template_combo(self):
        self.tmpl_combo.blockSignals(True)
        self.tmpl_combo.clear()
        for t in self._templates:
            self.tmpl_combo.addItem(t["name"], t)
        self.tmpl_combo.blockSignals(False)
        if self._templates:
            self.tmpl_combo.setCurrentIndex(0)
            self._on_template_selected(0)
        else:
            self.tmpl_name.clear()
            self.tmpl_text.clear()

    def _on_template_selected(self, idx):
        if idx < 0 or idx >= len(self._templates):
            return
        t = self._templates[idx]
        self.tmpl_name.setText(t.get("name", ""))
        self.tmpl_text.setPlainText(t.get("content", ""))

    def _add_template(self):
        new_id = f"custom_{len(self._templates) + 1}"
        self._templates.append({
            "id": new_id,
            "name": "新模板",
            "lang": "en",
            "content": "Hi {name}, we are a car export company from China.",
        })
        self._refresh_template_combo()
        self.tmpl_combo.setCurrentIndex(len(self._templates) - 1)
        self.tmpl_name.setFocus()
        self.tmpl_name.selectAll()

    def _delete_template(self):
        idx = self.tmpl_combo.currentIndex()
        if idx < 0:
            return
        name = self._templates[idx]["name"]
        reply = QMessageBox.question(
            self, "确认删除", f'确定删除模板 "{name}" 吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            del self._templates[idx]
            self._save_templates_to_file()
            self._refresh_template_combo()

    def _save_template(self):
        idx = self.tmpl_combo.currentIndex()
        if idx < 0:
            return
        name = self.tmpl_name.text().strip()
        content = self.tmpl_text.toPlainText().strip()
        if not name:
            QMessageBox.warning(self, "提示", "请输入模板名称")
            return
        if not content:
            QMessageBox.warning(self, "提示", "请输入模板内容")
            return
        self._templates[idx]["name"] = name
        self._templates[idx]["content"] = content
        self._save_templates_to_file()
        self._refresh_template_combo()
        QMessageBox.information(self, "已保存", f'模板 "{name}" 已保存')

    def _save_templates_to_file(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        tmpl_path = CONFIG_DIR / "templates.json"
        with open(tmpl_path, "w", encoding="utf-8") as f:
            json.dump({
                "templates": self._templates,
                "variables": ["{name}", "{platform}", "{keyword}", "{country}"]
            }, f, ensure_ascii=False, indent=2)

    def save_settings(self):
        interval_min = self.interval_min.value()
        interval_max = self.interval_max.value()
        if interval_min > interval_max:
            QMessageBox.warning(self, "提示", "间隔最小值不能大于最大值，已自动修正。")
            self.interval_max.setValue(interval_min)
            interval_max = interval_min

        host = self.proxy_host.text().strip()
        if not self.proxy_auto.isChecked() and not host:
            QMessageBox.warning(self, "提示", "未勾选自动检测时，请填写代理主机地址。")
            return

        try:
            settings_path = CONFIG_DIR / "settings.yaml"
            cfg = {}
            if settings_path.exists():
                with open(settings_path, "r", encoding="utf-8") as f:
                    cfg = yaml.safe_load(f) or {}

            cfg["proxy"] = {
                "enabled": True,
                "auto_detect": self.proxy_auto.isChecked(),
                "type": self.proxy_type.currentText(),
                "host": host,
                "port": self.proxy_port.value(),
                "username": self.proxy_user.text(),
                "password": self.proxy_pass.text(),
            }
            cfg["messenger"] = {
                "mode": "auto" if self.auto_radio.isChecked() else "semi",
                "daily_limit": self.daily_limit.value(),
                "interval_min": interval_min,
                "interval_max": interval_max,
            }

            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            with open(settings_path, "w", encoding="utf-8") as f:
                yaml.dump(cfg, f, allow_unicode=True, sort_keys=False)

            QMessageBox.information(self, "成功", "设置已保存")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存失败: {e}")

    def test_proxy(self):
        from core.proxy import test_and_rank_proxies

        self.test_proxy_btn.setEnabled(False)
        self.test_proxy_btn.setText("检测中...")

        try:
            results = test_and_rank_proxies()

            if not results:
                QMessageBox.information(self, "代理检测",
                    "未检测到任何本地代理。\n\n"
                    "请确认 Clash/V2Ray 已开启「系统代理」或「允许局域网连接」。")
                return

            lines = ["代理检测结果：\n"]
            for i, r in enumerate(results[:5], 1):
                status = "✓ 可用" if r["ok"] else "✗ 不可用"
                latency = f" ({r['latency_ms']}ms)" if r["ok"] else ""
                error = f" — {r['error']}" if r["error"] and not r["ok"] else ""
                lines.append(f"{i}. {status}{latency}  {r['server']}")
                lines.append(f"   来源: {r['source']}{error}")

            if any(r["ok"] for r in results):
                best = next(r for r in results if r["ok"])
                self._apply_detected_proxy(best["server"])
                lines.append("\n已填入第一个可用代理，点击「保存设置」后生效。")
            else:
                lines.append("\n所有代理不可用，请检查代理软件是否正常运行。")

            QMessageBox.information(self, "代理检测", "\n".join(lines))
        except Exception as e:
            QMessageBox.critical(self, "错误", f"检测失败: {e}")
        finally:
            self.test_proxy_btn.setEnabled(True)
            self.test_proxy_btn.setText("测试代理连通性")

    def _apply_detected_proxy(self, server: str):
        from urllib.parse import urlparse

        if "://" not in server:
            server = f"http://{server}"
        parsed = urlparse(server)
        if parsed.scheme in ("http", "https", "socks5"):
            self.proxy_type.setCurrentText(parsed.scheme)
        if parsed.hostname:
            self.proxy_host.setText(parsed.hostname)
        if parsed.port:
            self.proxy_port.setValue(parsed.port)
        if parsed.username:
            self.proxy_user.setText(parsed.username)
        if parsed.password:
            self.proxy_pass.setText(parsed.password)
        self.proxy_auto.setChecked(False)

    def refresh(self):
        pass
