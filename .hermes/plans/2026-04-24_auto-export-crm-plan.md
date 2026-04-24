# 汽车出口获客自动化软件 开发计划

> 用户：超  
> 日期：2026-04-24  
> 版本：v1.0  
> 性质：个人学习/工具  
> 平台：Windows 10/11

---

## 1. 项目目标

开发一款中文界面的 Windows 桌面应用，帮助汽车出口从业者自动化获取海外客户并触达，支持全自动/半自动两种模式以降低封号风险。

---

## 2. 技术架构选型

| 层级 | 技术选型 | 理由 |
|------|----------|------|
| **UI 框架** | PyQt6 (PySide6) | 官方支持好、中文显示完美、组件丰富、打包体积小 |
| **浏览器自动化** | Playwright + stealth 插件 | 反检测能力强、支持 Chrome/Firefox/Edge、可配置代理 |
| **数据库** | SQLite3 | 无需额外安装、单文件存储、足够支撑个人使用 |
| **打包工具** | PyInstaller + NSIS | 生成单一 .exe，支持制作 Windows 安装包 |
| **配置文件** | YAML/JSON | 存储用户设置、代理配置、话术模板 |

### 目录结构

```
auto-export-crm/
├── main.py                 # 程序入口
├── requirements.txt        # Python 依赖
├── config/
│   ├── settings.yaml       # 全局配置
│   └── templates.json      # 私信话术模板
├── ui/
│   ├── main_window.py      # 主窗口
│   ├── widgets.py          # 自定义组件
│   ├── styles.py           # QSS 样式表
│   └── resources/          # 图标、图片
├── core/
│   ├── database.py         # SQLite 封装
│   ├── scraper.py          # 采集引擎
│   ├── messenger.py        # 私信发送引擎
│   ├── proxy_manager.py    # 代理管理
│   └── anti_detect.py      # 反检测配置
├── platforms/              # 各平台适配器
│   ├── google.py
│   ├── instagram.py
│   └── whatsapp.py
├── data/
│   ├── leads.db            # 客户数据库
│   └── logs/               # 日志文件
└── build/
    ├── build.py            # 打包脚本
    └── installer.nsi       # NSIS 安装包配置
```

---

## 3. 功能模块详细设计

### 3.1 UI 界面（中文简体）

  **设计风格**：现代极简风，浅色卡片式（参考 Clash Verge），左侧导航栏，右侧卡片内容区。

**主界面布局**：
```
+------------------------------------------+
|  汽车出口获客系统          [设置] [最小化] [X] |
+----------+-------------------------------+
| 菜单     |                               |
| ┌──────┐|  标签页切换                     |
| │ 客户池 │|  [获客] [客户池] [任务] [设置] |
| │ 获客   │|                               |
| │ 任务   │|  内容区域                     |
| │ 设置   │|                               |
| └──────┘|                               |
+----------+-------------------------------+
| 状态栏: 代理已连接 | 当前任务: 0 | v1.0  |
+------------------------------------------+
```

**各页面说明**：

| 页面 | 内容 |
|------|------|
| **获客** | 平台选择、关键词输入、采集参数（地区/语言/数量）、开始/停止按钮、实时日志 |
| **客户池** | 客户列表（表格）、筛选/排序、批量操作、导出 CSV/Excel、点击查看详情 |
| **任务** | 任务队列、历史记录、执行统计（成功率/发送数） |
| **设置** | 代理配置、话术模板管理、模式切换（全自动/半自动）、浏览器配置、随机延迟参数 |

---

### 3.2 客户采集模块

**支持平台**：

| 平台 | 采集方式 | 可获取字段 |
|------|----------|------------|
| **Google** | 搜索结果爬取 | 名称、网址、电话、邮箱（如果有）、地址、来源链接 |
| **Instagram** | 搜索结果 + 主页解析 | 用户名、展示名、粉丝数、简介、外部链接、是否商业账号 |
| **WhatsApp** | Google 搜索 + WA.me 链接 | 手机号、商家名称、地区代码 |

**采集流程**：
1. 用户输入关键词（如 "car exporter Dubai", "auto dealer Russia"）
2. 选择平台和采集数量
3. Playwright 启动浏览器（stealth 模式）
4. 执行搜索并解析页面
5. 实时展示采集进度
6. 自动去重存入 SQLite

**反检测策略**（核心）：
- 启用 Playwright-stealth 插件
- 随机 User-Agent
- 随机滚动、随机延迟（2-8秒）
- 使用普通用户行为模式（不用 headless）
- 支持代理切换（可选）

---

### 3.3 私信/触达模块

**运作模式**：

| 模式 | 说明 | 适用场景 |
|------|------|----------|
| **全自动** | 软件自动打开对话框、填写消息、发送 | 新小号测试、低频率触达 |
| **半自动** | 软件生成消息并复制到剪贴板，手动点击发送 | 主号保号、高价值客户精准触达 |

**消息生成**：
- 支持变量替换：`{name}`, `{platform}`, `{keyword}`
- 内置多语言模板（英文/俄语/阿拉伯语等）
- 随机句式变体（同一意思多种表达，降低重复率）

**频率控制**（防封号）：
- 可调节每日发送上限
- 随机间隔（默认 30-120 秒）
- 每发送 N 条后自动休息

---

### 3.4 代理兼容模块

**需求**：兼容 Windows localhost 代理（如 Clash/V2Ray/Shadowsocks 系统代理）

**实现方案**：
1. 自动检测系统代理设置（通过读取 Windows 注册表 `Internet Settings`）
2. 提供手动配置入口（HTTP/HTTPS/SOCKS5）
3. Playwright 启动时传入 `proxy` 参数
4. 支持代理测试功能（验证 IP 地区）

---

## 4. 数据库设计

**表结构**（SQLite）：

```sql
-- 客户表
CREATE TABLE leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    platform TEXT,          -- google/instagram/whatsapp
    source_url TEXT,        -- 来源链接
    contact TEXT,           -- 联系方式（邮箱/手机号/用户名）
    country TEXT,
    keyword TEXT,           -- 采集关键词
    tags TEXT,              -- 标签 JSON
    status TEXT DEFAULT 'new', -- new/contacted/quoted/dead
    note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 触达记录表
CREATE TABLE outreach_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id INTEGER,
    platform TEXT,
    message TEXT,
    mode TEXT,              -- auto/semi
    status TEXT,            -- success/failed/pending
    error_msg TEXT,
    sent_at TIMESTAMP
);

-- 采集任务表
CREATE TABLE scrape_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT,
    platform TEXT,
    target_count INTEGER,
    found_count INTEGER DEFAULT 0,
    status TEXT,            -- running/done/failed
    started_at TIMESTAMP,
    finished_at TIMESTAMP
);
```

---

## 5. 开发阶段计划

### 阶段一：基础框架（第 1 周）
- [ ] 搭建项目目录结构
- [ ] 配置 PyQt6 主窗口和页面切换
- [ ] 实现深色主题 QSS 样式
- [ ] 搭建 SQLite 数据库和封装类
- [ ] 实现日志系统

### 阶段二：采集引擎（第 2 周）
- [ ] 集成 Playwright + stealth
- [ ] 实现 Google 搜索采集器
- [ ] 实现 Instagram 搜索/主页解析
- [ ] 实现 WhatsApp 号码提取（通过 Google 间接搜索）
- [ ] 实现采集任务队列和进度显示
- [ ] 实现自动去重逻辑

### 阶段三：触达功能（第 3 周）
- [ ] 消息模板管理系统
- [ ] 半自动模式：一键复制消息并打开对话页面
- [ ] 全自动模式：自动化发送流程
- [ ] 频率控制和休息机制
- [ ] 触达记录和统计

### 阶段四：代理与稳定性（第 4 周）
- [ ] 实现代理检测和配置
- [ ] 实现 Playwright 代理传入
- [ ] 错误重试机制（网络超时、验证码检测）
- [ ] 账户养号提示（登录状态监测）

### 阶段五：打包与部署（第 5 周）
- [ ] PyInstaller 打包为单文件 exe
- [ ] 制作 NSIS 安装程序
- [ ] Windows 兼容性测试（Win10/Win11）
- [ ] 本地测试代理通过

---

## 6. 风险与应对

| 风险 | 概率 | 影响 | 应对措施 |
|------|------|------|----------|
| 社交平台封号 | 中 | 高 | 半自动模式为主、频率限制、随机行为 |
| 页面结构变化 | 高 | 中 | 模块化设计方便维护、日志记录失败位点 |
| 验证码阻抦 | 中 | 中 | 人工干预提示、降低请求频率 |
| 法律合规 | 低 | 中 | 明确个人学习用途、不大规模批量发送 |

---

## 7. 开发环境

- **OS**: Windows 10/11
- **Python**: 3.10+
- **IDE**: VS Code / PyCharm
- **浏览器**: Chrome/Edge（已安装）
- **代理**: Clash/V2Ray 等（如需访问外网）

---

## 8. 依赖清单

```text
PyQt6>=6.5.0
playwright>=1.40.0
playwright-stealth>=1.0.6
requests>=2.31.0
PyYAML>=6.0.1
openpyxl>=3.1.2
pyinstaller>=6.0.0
```

---

## 9. 后续可拓展功能（非必要）

- [ ] Telegram/TikTok/Facebook 平台扩展
- [ ] AI 智能话术生成（接入 OpenAI API）
- [ ] 客户图谱关系映射
- [ ] 邮件自动发送（SMTP）
- [ ] 数据看板统计

---

## 10. 验证标准

- [ ] 能够根据关键词正常采集客户信息
- [ ] 半自动模式下消息正确复制并打开目标页面
- [ ] 全自动模式能够顺利发送并记录状态
- [ ] 代理配置后正常访问外网
- [ ] 打包后的 exe 在干净 Windows 环境正常运行
