# Stock Pet

一个 Windows 桌面股票小动物。它会在桌面上自己走动，头顶气泡显示 A 股行情，涨跌时改变颜色和表情。

当前默认监控 `sh600114`。

## 功能

- 桌面透明窗口，不是固定面板。
- 小猫会自己横向移动，碰到屏幕边缘会掉头。
- 摆尾、迈腿、表情变化。
- 气泡显示股票名称、价格、涨跌额、涨跌幅。
- 红色表示上涨，绿色表示下跌，黄色表示平盘。
- 支持价格上破/下破提醒。
- 支持本地 HTTP 代理，也支持完全直连。
- 只依赖 Python 标准库，不需要安装第三方包。

## 运行环境

- Windows
- Python 3.9 或更高版本

## 启动

双击 `run.bat`，或者在 PowerShell/CMD 中运行：

```powershell
cd /d F:\工作室\stock-pet
python stock_pet.py
```

## 操作

- 拖动小猫：移动位置。
- 双击小猫：立即刷新行情。
- 右键小猫：打开菜单，可以刷新、切换股票、退出。
- 按 `Esc`：退出。

## 配置

编辑 `config.json`：

```json
{
  "symbols": ["sh600114"],
  "refresh_seconds": 8,
  "always_on_top": true,
  "proxy": "",
  "pet_speed": 2,
  "alerts": {
    "sh600114": {
      "above": null,
      "below": null
    }
  }
}
```

字段说明：

- `symbols`：监控股票列表。
- `refresh_seconds`：行情刷新间隔，单位秒。
- `always_on_top`：是否窗口置顶。
- `proxy`：代理地址。留空时强制直连，不读取系统代理。
- `pet_speed`：小猫移动速度。
- `alerts.above`：价格大于等于该值时提醒。
- `alerts.below`：价格小于等于该值时提醒。

股票代码示例：

- 上海：`sh600114`、`sh600519`、`sh000001`
- 深圳：`sz000001`、`sz399001`

代理示例：

```json
"proxy": "http://127.0.0.1:7890"
```

注意：Python 标准库不支持 SOCKS 代理。如果本地代理同时提供 HTTP 和 SOCKS 端口，请填写 HTTP 端口。

## 日志

程序会把行情获取结果写到 `stock_pet.log`。这个文件只用于本地排障，不会提交到仓库。

## 行情来源

行情来源为新浪财经公开行情接口：

```text
https://hq.sinajs.cn/list=股票代码
```

接口可用性取决于本机网络环境和数据源服务状态。

## 开源协议

MIT License
