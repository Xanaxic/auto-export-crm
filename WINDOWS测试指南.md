# Windows 测试运行指南

## 一、环境准备

### 1. 确保已安装 Python 3.10+
打开 CMD 或 PowerShell，输入：
```
python --version
```
如果显示版本号（如 Python 3.11.x），说明已安装。

如果没有安装，去 https://www.python.org/downloads/ 下载安装，
**安装时务必勾选 "Add Python to PATH"**

### 2. 打开终端进入项目目录
```
D:
cd D:\auto-export-crm
```

### 3. 创建虚拟环境（推荐，避免污染系统环境）
```
python -m venv venv
venv\Scripts\activate
```
执行后命令行前面会出现 `(venv)` 字样。

### 4. 安装依赖
```
pip install -r requirements.txt
```
国内用户如果下载慢，可以用清华源：
```
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

---

## 二、运行程序

在 `D:\auto-export-crm` 目录下（且虚拟环境已激活）：

```
python main.py
```

正常应该会弹出一个深色界面的窗口：
- 左侧导航栏：获客采集 / 客户池 / 任务记录 / 系统设置
- 点击可切换页面

---

## 三、快速测试清单

请逐项测试，有问题把报错信息复制给我：

- [ ] 程序能正常打开，不闪退
- [ ] 左侧四个导航按钮能正常切换页面
- [ ] 【获客采集】页输入关键词点击"开始采集"，能看到日志滚动和进度条走动
- [ ] 【客户池】页能正常显示（目前是空的，显示"共 0 条记录"）
- [ ] 【任务记录】页能正常显示
- [ ] 【系统设置】页能看到配置项，修改后点击"保存设置"有成功提示
- [ ] 关闭窗口能正常退出

---

## 四、常见问题排查

### 问题1：提示 "No module named 'PyQt6'"
解决：确保你在项目目录下执行了 `pip install -r requirements.txt`

### 问题2：提示 "No module named 'yaml'"
解决：PyYAML 安装命令是 `pip install pyyaml`，如果 requirements.txt 没装成功，手动执行：
```
pip install PyQt6 pandas pyyaml openpyxl
```

### 问题3：界面打开后全是白色（没有深色主题）
可能是 PyQt6 版本问题，把报错信息发给我

### 问题4：点击"开始采集"后程序卡死/闪退
这是已知问题（因为目前采集逻辑还是模拟的），请把 CMD 里的报错信息复制给我

---

## 五、如果测试通过

回复我 "测试通过"，我立即进入第二阶段：实现真实的 Google/Instagram/WhatsApp 采集引擎。

## 六、如果报错

请把 CMD / PowerShell 里的完整报错信息复制粘贴给我（或截图），我会立即修复。
