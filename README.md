# Auto Coupling

此專案用於三軸 (X/Y/R) 的自動耦合搜尋，透過光功率監測器 (OPM) 回授，逐軸尋找峰值並輸出結果與曲線。

## 結構
- `main.py`：主流程（連線、搜尋、輸出、畫圖）
- `config.py`：各軸搜尋參數
- `stage.py`：平台控制（序列埠）
- `opm.py`：OPM 通訊與功率監測

## 執行方式
1. 依設備修改 `main.py` 內的 OPM 與 Stage 連線參數：
   - `opm_ip`, `opm_port`, `opm_device`
   - `stage_port`, `stage_baud`
2. 依平台與需求調整 `config.py` 內的搜尋參數。
3. 執行：
   ```bash
   python main.py
   ```

## 輸出結果
每次執行會建立時間戳記資料夾，例如 `20260203_125709/`，內含：
- `config.py`：當次使用的參數快照
- `results.txt`：起始/結束功率、各軸最佳位置與功率
- `power_vs_displacement.png`：三軸功率曲線

## `config.py` 參數說明
`AxisSearchConfig` 用於單一軸的搜尋設定：
- `axis_index`：該軸在控制器的索引 (0-based)。
- `name`：顯示用名稱。
- `step`：初始搜尋步距（以控制器單位）。
- `min_step`：最小步距（縮小步距的下限）。
- `unit_nm`：控制器單位對應的 nm/step，用於輸出位移。
- `settle_s`：移動後的等待時間（秒）。
- `max_iters`：最大迭代次數，避免無限迴圈。
- `delta_threshold`：判定功率「變差」的門檻（dB）。
- `bad_count_threshold`：連續變差次數達此值就縮小步距。

### 軸別設定
- `X_AXIS`：X 軸 (Axis2)
- `Y_AXIS`：Y 軸 (Axis3)
- `R_AXIS`：R 軸 (Axis1)

## 搜尋流程說明
- 依序搜尋 X → Y → R。
- 每一軸搜尋完成後會回到該軸最佳位置，再進行下一軸搜尋，確保已找到的最佳值被維持。
