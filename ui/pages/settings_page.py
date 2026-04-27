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
        self.tmpl_text = QTextEdit()
        self.tmpl_text.setPlaceholderText("可用变量: {name} {platform} {keyword} {country}")
        self.tmpl_text.setMinimumHeight(180)
        self.tmpl_text.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        tmpl_layout.addWidget(self.tmpl_text)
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
                    data = json.load(f)
                if data.get("templates"):
                    self.tmpl_text.setPlainText(data["templates"][0]["content"])
        except Exception as e:
            QMessageBox.warning(self, "警告", f"读取配置失败: {e}")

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
        QMessageBox.information(self, "测试", "代理测试功能将在阶段四实现\n当前配置: {}://{}:{}".format(
            self.proxy_type.currentText(),
            self.proxy_host.text(),
            self.proxy_port.value(),
        ))

    def refresh(self):
        pass
