from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QSpinBox, QComboBox, QPushButton,
    QCheckBox, QGroupBox, QMessageBox, QTextEdit, QRadioButton, QButtonGroup,
    QSizePolicy
)
from pathlib import Path
import json
import yaml

CONFIG_DIR = Path(__file__).parent.parent.parent / "config"


class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setup_ui()
        self.load_settings()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # ===== 模式设置 =====
        mode_group = QGroupBox("触达模式")
        mode_layout = QVBoxLayout(mode_group)
        self.mode_group = QButtonGroup(self)
        self.semi_radio = QRadioButton("半自动模式（推荐：复制消息，手动发送，保护账号）")
        self.auto_radio = QRadioButton("全自动模式（自动填写并发送）")
        self.mode_group.addButton(self.semi_radio, 0)
        self.mode_group.addButton(self.auto_radio, 1)
        mode_layout.addWidget(self.semi_radio)
        mode_layout.addWidget(self.auto_radio)
        layout.addWidget(mode_group)

        # ===== 代理设置 =====
        proxy_group = QGroupBox("代理配置（兼容 Windows localhost 代理）")
        proxy_layout = QVBoxLayout(proxy_group)

        self.proxy_auto = QCheckBox("自动检测系统代理")
        proxy_layout.addWidget(self.proxy_auto)

        manual_proxy = QHBoxLayout()
        manual_proxy.addWidget(QLabel("代理类型:"))
        self.proxy_type = QComboBox()
        self.proxy_type.addItems(["http", "https", "socks5"])
        manual_proxy.addWidget(self.proxy_type)
        manual_proxy.addWidget(QLabel("主机:"))
        self.proxy_host = QLineEdit("127.0.0.1")
        manual_proxy.addWidget(self.proxy_host)
        manual_proxy.addWidget(QLabel("端口:"))
        self.proxy_port = QSpinBox()
        self.proxy_port.setRange(1, 65535)
        self.proxy_port.setValue(7890)
        manual_proxy.addWidget(self.proxy_port)
        proxy_layout.addLayout(manual_proxy)

        auth_row = QHBoxLayout()
        auth_row.addWidget(QLabel("用户名:"))
        self.proxy_user = QLineEdit()
        self.proxy_user.setPlaceholderText("可选")
        auth_row.addWidget(self.proxy_user)
        auth_row.addWidget(QLabel("密码:"))
        self.proxy_pass = QLineEdit()
        self.proxy_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.proxy_pass.setPlaceholderText("可选")
        auth_row.addWidget(self.proxy_pass)
        proxy_layout.addLayout(auth_row)

        btn_row = QHBoxLayout()
        self.test_proxy_btn = QPushButton("测试代理连通性")
        self.test_proxy_btn.setObjectName("primary_btn")
        self.test_proxy_btn.clicked.connect(self.test_proxy)
        btn_row.addWidget(self.test_proxy_btn)
        btn_row.addStretch()
        proxy_layout.addLayout(btn_row)
        layout.addWidget(proxy_group)

        # ===== 频率控制 =====
        freq_group = QGroupBox("触达频率控制（防封号）")
        freq_layout = QHBoxLayout(freq_group)
        freq_layout.addWidget(QLabel("每日上限:"))
        self.daily_limit = QSpinBox()
        self.daily_limit.setRange(1, 500)
        self.daily_limit.setValue(50)
        freq_layout.addWidget(self.daily_limit)
        freq_layout.addWidget(QLabel("间隔最小(s):"))
        self.interval_min = QSpinBox()
        self.interval_min.setRange(5, 600)
        self.interval_min.setValue(30)
        freq_layout.addWidget(self.interval_min)
        freq_layout.addWidget(QLabel("间隔最大(s):"))
        self.interval_max = QSpinBox()
        self.interval_max.setRange(5, 600)
        self.interval_max.setValue(120)
        freq_layout.addWidget(self.interval_max)
        freq_layout.addStretch()
        layout.addWidget(freq_group)

        # ===== 话术模板 =====
        tmpl_group = QGroupBox("私信话术模板")
        tmpl_layout = QVBoxLayout(tmpl_group)
        tmpl_layout.setSpacing(8)

        # 模板选择 + 增删按钮
        sel_row = QHBoxLayout()
        sel_row.addWidget(QLabel("选择模板:"))
        self.tmpl_combo = QComboBox()
        self.tmpl_combo.setMinimumWidth(200)
        self.tmpl_combo.currentIndexChanged.connect(self._on_template_selected)
        sel_row.addWidget(self.tmpl_combo, stretch=1)
        self.add_tmpl_btn = QPushButton("+ 新增")
        self.add_tmpl_btn.clicked.connect(self._add_template)
        sel_row.addWidget(self.add_tmpl_btn)
        self.del_tmpl_btn = QPushButton("删除")
        self.del_tmpl_btn.clicked.connect(self._delete_template)
        sel_row.addWidget(self.del_tmpl_btn)
        tmpl_layout.addLayout(sel_row)

        # 模板名称
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("名称:"))
        self.tmpl_name = QLineEdit()
        self.tmpl_name.setPlaceholderText("如：英文标准问候")
        name_row.addWidget(self.tmpl_name)
        tmpl_layout.addLayout(name_row)

        # 模板内容
        self.tmpl_text = QTextEdit()
        self.tmpl_text.setPlaceholderText("可用变量: {name} {platform} {keyword} {country}")
        self.tmpl_text.setMinimumHeight(150)
        tmpl_layout.addWidget(self.tmpl_text)

        # 变量提示
        var_hint = QLabel("变量：{name}=客户名称  {platform}=平台  {keyword}=关键词  {country}=国家")
        var_hint.setStyleSheet("color: #888; font-size: 12px;")
        tmpl_layout.addWidget(var_hint)

        # 保存模板按钮
        save_tmpl_row = QHBoxLayout()
        self.save_tmpl_btn = QPushButton("保存此模板")
        self.save_tmpl_btn.setObjectName("primary_btn")
        self.save_tmpl_btn.clicked.connect(self._save_template)
        save_tmpl_row.addStretch()
        save_tmpl_row.addWidget(self.save_tmpl_btn)
        tmpl_layout.addLayout(save_tmpl_row)

        layout.addWidget(tmpl_group)

        # 保存按钮
        save_row = QHBoxLayout()
        self.save_btn = QPushButton("保存设置")
        self.save_btn.setObjectName("success_btn")
        self.save_btn.setMinimumWidth(120)
        self.save_btn.clicked.connect(self.save_settings)
        save_row.addStretch()
        save_row.addWidget(self.save_btn)
        layout.addLayout(save_row)

        layout.addStretch()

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

    # ── 模板管理方法 ──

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
        tmpl_path = CONFIG_DIR / "templates.json"
        with open(tmpl_path, "w", encoding="utf-8") as f:
            json.dump({
                "templates": self._templates,
                "variables": ["{name}", "{platform}", "{keyword}", "{country}"]
            }, f, ensure_ascii=False, indent=2)

    def save_settings(self):
        try:
            cfg = {
                "proxy": {
                    "enabled": True,
                    "auto_detect": self.proxy_auto.isChecked(),
                    "type": self.proxy_type.currentText(),
                    "host": self.proxy_host.text(),
                    "port": self.proxy_port.value(),
                    "username": self.proxy_user.text(),
                    "password": self.proxy_pass.text(),
                },
                "messenger": {
                    "mode": "auto" if self.auto_radio.isChecked() else "semi",
                    "daily_limit": self.daily_limit.value(),
                    "interval_min": self.interval_min.value(),
                    "interval_max": self.interval_max.value(),
                },
            }
            settings_path = CONFIG_DIR / "settings.yaml"
            with open(settings_path, "w", encoding="utf-8") as f:
                yaml.dump(cfg, f, allow_unicode=True, sort_keys=False)

            QMessageBox.information(self, "成功", "设置已保存")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存失败: {e}")

    def test_proxy(self):
        """测试代理连通性：检测所有可用代理 + 实际验证"""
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

            # 构建结果展示
            lines = ["代理检测结果：\n"]
            for i, r in enumerate(results[:5], 1):
                status = "✓ 可用" if r["ok"] else "✗ 不可用"
                latency = f" ({r['latency_ms']}ms)" if r["ok"] else ""
                error = f" — {r['error']}" if r["error"] and not r["ok"] else ""
                lines.append(f"{i}. {status}{latency}  {r['server']}")
                lines.append(f"   来源: {r['source']}{error}")

            if any(r["ok"] for r in results):
                lines.append(f"\n点击「保存设置」即可使用第一个可用代理。")
            else:
                lines.append(f"\n所有代理不可用，请检查代理软件是否正常运行。")

            QMessageBox.information(self, "代理检测", "\n".join(lines))
        except Exception as e:
            QMessageBox.critical(self, "错误", f"检测失败: {e}")
        finally:
            self.test_proxy_btn.setEnabled(True)
            self.test_proxy_btn.setText("测试代理连通性")

    def refresh(self):
        pass
