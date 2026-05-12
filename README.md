# 汽车出口获客系统 — 快速启动

## 启动方式

双击项目根目录下的 `start.bat` 即可一键启动。

## 首次使用

```cmd
D:
cd D:\auto-export-crm
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

之后每次双击 `start.bat` 启动。

## 平台说明

| 平台 | 采集方式 | 备注 |
|------|---------|------|
| Google | Scrapling Spider | 自动通过代理访问 |
| Alibaba | Scrapling Spider | 无需登录，秒级响应 |
| 1688 | CDP Chrome | 需 Chrome 已登录 1688 |
| Instagram | CDP Chrome | 需 Chrome 已登录 Instagram |
| WhatsApp | CDP Chrome | 需 Chrome 已登录 WhatsApp |

## 项目结构

```
auto-export-crm/
├── start.bat              ← 一键启动
├── main.py
├── config/                ← 配置
├── core/                  ← 数据库/代理/CDP引擎
├── platforms/             ← Instagram/WWP/1688 (CDP)
├── spiders/               ← Google/Alibaba (Scrapling)
└── ui/                    ← PyQt6 界面
```
