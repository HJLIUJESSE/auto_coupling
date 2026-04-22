# Auto Coupling 架構與維護說明

## 1. 專案目的

此專案用於多軸平台的自動耦合流程控制。

目前程式已改成以 **設定檔驅動** 的方式運作：

- 軸參數放在 `axis_config.json`
- 動作流程放在 `actions.json`
- 主程式 `main.py` 啟動時讀取上述兩個檔案後依序執行

這樣後續若要調整流程、換軸參數、增加某個軸的搜尋條件，原則上只需要修改 JSON，不需要直接改 Python 程式。

## 2. 主要檔案職責

### `main.py`

主控制流程，負責：

- 啟動時建立/讀取設定檔
- 連線 OPM
- 連線 Stage
- 啟動功率監測執行緒
- 依照 `actions.json` 逐步執行 action
- 將結果輸出到時間戳資料夾

### `config.py`

設定模型與設定檔載入器，負責：

- 定義 `AxisConfig`
- 定義 `AppConfig`
- 載入 `axis_config.json`
- 載入 `actions.json`
- 若設定檔不存在則建立預設檔

### `stage.py`

Stage 控制器，負責透過 serial 指令控制平台：

- `origin_all()`：全部軸歸零
- `origin_axis(axis_index)`：單軸歸零
- `set_speed(axis_index, slow, fast, rate)`：設定單軸 S/F/R
- `move_abs(axis_index, value)`：絕對位置移動

目前使用的指令格式如下：

- 歸零：`H:...`
- 絕對移動：`A:...`
- 速度設定：`D:axis,S,F,R`

### `opm.py`

OPM 通訊與背景監測，負責：

- TCP 連線到光功率計
- 讀取 power
- 透過背景 thread 持續更新最新 power 值

### `axis_config.json`

所有軸的參數設定檔。

你可以在這裡修改：

- 軸名稱
- 軸 index
- 各軸 0 點位置
- 各軸速度 S/F/R
- 峰值搜尋相關參數

### `actions.json`

動作流程設定檔。

你可以在這裡決定：

- 執行順序
- 每一步要做什麼
- 哪個軸要做該動作
- 該動作附帶的參數

## 3. 程式運作流程

執行 `main.py` 後，流程如下：

1. 先確認 `axis_config.json` 與 `actions.json` 是否存在
2. 載入 app 設定與所有軸設定
3. 載入 action 流程
4. 連線 OPM
5. 連線 Stage
6. 啟動 power monitor 背景監測
7. 若 `origin_all_on_startup` 為 `true`，則先做全軸歸零
8. 讀取初始 power
9. 建立本次執行輸出資料夾
10. 備份本次使用的 `axis_config.json` 與 `actions.json`
11. 依序執行 `actions.json` 內每個 action
12. 執行結束後讀取最終 power
13. 輸出 `results.json`
14. 關閉 monitor、OPM、Stage

## 4. Action 執行概念

`actions.json` 中每一筆資料就是一個動作。

目前支援的 action code：

### `home_axis`

用途：

- 讓指定軸先執行歸零
- 歸零完成後再移動到該軸在 config 內設定的 `zero_point`

必要欄位：

- `axis`

可選欄位：

- `delay_s`

範例：

```json
{
  "name": "X軸歸零",
  "action_code": "home_axis",
  "axis": "X軸",
  "delay_s": 3
}
```

執行行為：

1. 先套用該軸 `speed_s` / `speed_f` / `speed_r`
2. 單軸歸零
3. 等待 `delay_s`
4. 移動到 `zero_point`

### `search_peak`

用途：

- 對指定軸進行一維峰值搜尋
- 使用 `main.py` 中的 `search_peak_1d` 演算法

必要欄位：

- `axis`

範例：

```json
{
  "name": "X軸找峰值",
  "action_code": "search_peak",
  "axis": "X軸"
}
```

執行行為：

1. 先套用該軸 `speed_s` / `speed_f` / `speed_r`
2. 使用該軸 config 內的搜尋參數做 peak search
3. 將最佳位置移回 best position
4. 儲存該軸搜尋曲線圖

### `move_axis_once`

用途：

- 將指定軸直接移到某個值

必要欄位：

- `axis`
- `value`

範例：

```json
{
  "name": "X軸移動到5000",
  "action_code": "move_axis_once",
  "axis": "X軸",
  "value": 5000
}
```

執行行為：

1. 先套用該軸 `speed_s` / `speed_f` / `speed_r`
2. 絕對移動到 `value`

## 5. `axis_config.json` 參數說明

### `app`

全域設備設定。

- `opm_ip`：OPM IP
- `opm_port`：OPM port
- `opm_device`：OPM device 編號
- `stage_port`：Stage 的 COM port
- `stage_baud`：serial baud rate
- `power_timeout_s`：等 power 資料的 timeout 秒數
- `monitor_interval_s`：背景監測取樣間隔
- `origin_all_on_startup`：程式一開始是否全軸歸零
- `startup_origin_delay_s`：全軸歸零後等待秒數

### `axes`

每個軸一筆設定。

欄位說明：

- `axis_index`：控制器使用的軸 index
- `name`：軸名稱，必須與 `actions.json` 的 `axis` 一致
- `zero_point`：此軸歸零完成後要移動到的邏輯 0 點
- `step`：峰值搜尋初始步距
- `min_step`：峰值搜尋最小步距
- `unit_nm`：每個 controller 單位對應多少 nm
- `settle_s`：每次動作後等待平台穩定的秒數
- `max_iters`：峰值搜尋最大迴圈次數
- `delta_threshold`：判定 power 明顯下降的門檻
- `bad_count_threshold`：連續幾次變差後縮步距
- `speed_s`：slow speed
- `speed_f`：fast speed
- `speed_r`：rate

範例：

```json
{
  "axis_index": 1,
  "name": "X軸",
  "zero_point": 2500,
  "step": 1000,
  "min_step": 10,
  "unit_nm": 9.15,
  "settle_s": 1.0,
  "max_iters": 100,
  "delta_threshold": 2.0,
  "bad_count_threshold": 2,
  "speed_s": 2000,
  "speed_f": 20000,
  "speed_r": 200
}
```

## 6. `actions.json` 修改方法

### 原則

- `actions` 是一個陣列
- 陣列順序就是執行順序
- 可以自由新增、刪除、調整順序

### 例如：只做歸零再找 X / Y 峰值

```json
{
  "actions": [
    {
      "name": "X軸歸零",
      "action_code": "home_axis",
      "axis": "X軸",
      "delay_s": 2
    },
    {
      "name": "Y軸歸零",
      "action_code": "home_axis",
      "axis": "Y軸",
      "delay_s": 2
    },
    {
      "name": "X軸找峰值",
      "action_code": "search_peak",
      "axis": "X軸"
    },
    {
      "name": "Y軸找峰值",
      "action_code": "search_peak",
      "axis": "Y軸"
    }
  ]
}
```

### 例如：先把某軸移到指定位置

```json
{
  "name": "前頃軸移動到1000",
  "action_code": "move_axis_once",
  "axis": "前頃軸",
  "value": 1000
}
```

## 7. 日常維護方式

### 調整某個軸的 0 點

修改 `axis_config.json` 中該軸的：

- `zero_point`

### 調整某個軸的速度

修改 `axis_config.json` 中該軸的：

- `speed_s`
- `speed_f`
- `speed_r`

### 調整某個軸的搜尋靈敏度

修改 `axis_config.json` 中該軸的：

- `step`
- `min_step`
- `delta_threshold`
- `bad_count_threshold`
- `max_iters`
- `settle_s`

### 更改整體執行順序

修改 `actions.json` 中 `actions` 陣列的順序。

### 暫時移除某一步

直接刪除 `actions.json` 中該 action 即可。

### 增加某一步

在 `actions.json` 內新增一筆 action。

## 8. 擴充方式

目前程式已經適合做後續擴充。

若之後要新增動作類型，建議流程如下：

1. 在 `main.py` 新增一個 handler function
2. 將 handler 註冊到 `ACTION_HANDLERS`
3. 在 `actions.json` 中新增對應 `action_code`

目前 `main.py` 採用 action handler 註冊方式，這樣新增功能時不需要改整個主流程，只要增加新的 action handler 即可。

## 9. 維護注意事項

### 軸名稱必須一致

`actions.json` 內的 `axis` 名稱，必須與 `axis_config.json` 內 `name` 完全一致。

例如：

- `axis_config.json` 用 `前頃軸`
- `actions.json` 就也必須用 `前頃軸`

否則程式會找不到對應軸。

### `axis_index` 要對應正確

目前軸對應如下：

- 大轉軸：`0`
- X軸：`1`
- Y軸：`2`
- Z軸：`3`
- 前頃軸：`4`
- 側頃軸：`5`
- 小轉軸：`6`

若硬體接線或控制器定義改變，要同步修改 `axis_config.json`。

### 速度參數會在每次單軸動作前套用

目前以下 action 在執行前都會先設定該軸 S/F/R：

- `home_axis`
- `search_peak`
- `move_axis_once`

這代表你只要在 `axis_config.json` 維護各軸速度，不必在 `actions.json` 每一步重複填寫。

### 程式輸出結果

每次執行都會建立一個時間戳資料夾，內含：

- `axis_config.json`：本次執行使用的軸設定快照
- `actions.json`：本次執行使用的流程快照
- `results.json`：本次執行結果
- 各搜尋軸的 power curve 圖

這樣方便追蹤當時使用的參數與執行結果。

## 10. 建議的使用方式

日後操作建議依照以下原則：

1. 改流程時只改 `actions.json`
2. 改軸參數時只改 `axis_config.json`
3. 除非要新增新的 action code，否則不要改 `main.py`
4. 每次改完 JSON 後再執行程式
5. 觀察輸出的 `results.json` 與曲線圖確認結果

這樣可以把「流程」與「程式邏輯」分開，讓系統更容易維護與擴充。
