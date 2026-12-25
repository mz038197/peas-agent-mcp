# peas-agent-mcp

PEAS Agent 的 Vans MCP Portal 客戶端。依專案根的 `peas-mcp.json` 把遠端 Portal 工具包成 LangChain tools。沒有那個檔時，用記憶體裡的預設 Portal 設定。

## 安裝

```powershell
uv add git+https://github.com/mz038197/peas-agent-mcp.git --tag v0.4.0
```

## 學生專案快速開始

沒有 `peas-mcp.json` 時，`get_vans_mcp_tools()` 用記憶體裡的預設 Portal 設定，連 `https://mcp.vanscoding.com/mcp/`。不寫檔，也不印警告。設好 key 就能用：

```powershell
$env:VCR_API_KEY = "vcr_sk_...."   # 與 Portal / Router 同一把 key
```

要改 URL（例如本機老師 server）才需要檔案。`uv run peas-mcp-init` 會在專案根產生這份，檔案已存在則跳過：

```json
{
  "servers": {
    "vans-mcp": {
      "type": "http",
      "url": "https://mcp.vanscoding.com/mcp/",
      "headers": {
        "Authorization": "Bearer ${env:VCR_API_KEY}"
      }
    }
  }
}
```

`${env:VCR_API_KEY}` 會在連線時展開成環境變數的值。含真實 key 的檔案勿 commit。

## 用法

```python
from peas_agent_tools import get_builtin_tools
from peas_agent_mcp import get_vans_mcp_tools

tools = [*get_builtin_tools(), *get_vans_mcp_tools()]
llm.bind_tools(tools)
```

預設載入 MCP server 回傳的**全部**工具。分階段可縮小：

```python
tools = get_vans_mcp_tools(include=["notion_search_pages", "notion_read_page"])
```

## 直接交付的連線

程式自己有 MCP server 的位址和 header 時，直接交給 `load_tools_from_connections()`。它不讀 `peas-mcp.json`，不展開 `${env:...}`，也不寫檔案。

```python
from peas_agent_mcp import load_tools_from_connections

loaded = await load_tools_from_connections(
    {"my-tools": {"url": "http://127.0.0.1:8765/mcp", "headers": {"X-VCStage-Code": code}}},
    timeout=10,
)
loaded.tools   # 接得上的 server 的 LangChain tools，用 await tool.ainvoke(...) 呼叫
loaded.failed  # 接不上的 server：{"名稱": "原因"}，原因裡沒有 header 的值
```

`url` 和 `headers` 照原樣送出，不要求 `Authorization`。`timeout` 是每個 server 交出工具的秒數，預設 30。

## Google Calendar / Gmail

先讓 Agent 呼叫 `google_get_connect_url`，在瀏覽器打開回傳的 `connect_url` 完成授權，再使用 `calendar_*` 和 `gmail_send_email`。

Gmail 只有 `gmail_send_email` 一個工具，它只能寄信。`gmail_send_email` 需 `confirm=true`。

## Discord 課堂群組

先讓 Agent 呼叫 `discord_get_connect_url`，在瀏覽器貼上自己的 Bot Token（勿貼進聊天），再 invite 進課堂伺服器，然後使用 `discord_list_channels` / `discord_read_messages` / `discord_send_message`。

`discord_send_message` 需 `confirm=true`。

## 本機對老師 server

把 `peas-mcp.json` 的 `url` 改成 `http://127.0.0.1:8080/mcp/`，並設定對應的 `VCR_API_KEY`。

## 開發

```powershell
cd peas-agent-mcp
uv sync --group dev
uv run pytest
```

## 課堂 VS Code MCP（`add-vans-mcp`）

獨立零依賴套件，路徑 `vans-mcp/`。在專案根執行。全部工具：

```powershell
uvx --from "git+https://github.com/mz038197/peas-agent-mcp.git#subdirectory=vans-mcp" add-vans-mcp
```

只要指定的工具，用 `--tools` 寫一個或多個名字：

```powershell
uvx --from "git+https://github.com/mz038197/peas-agent-mcp.git#subdirectory=vans-mcp" add-vans-mcp --tools generate_image
```

- 它會 upsert 專案根 `.mcp.json` 的 `vans-mcp`，檔案裡的其他設定會保留。每次執行都用這次的工具清單取代上次的。
- 檔內不含 API key。VS Code 連線時會打開瀏覽器，輸入邀請碼登入。
- 舊版寫在 `.vscode/mcp.json` 的 `vans-mcp` 會移除。那個檔案有註解或多餘的逗號時，指令會停下，不改任何檔案。
- 工具名字寫錯時，它會列出可以用的名字，不改任何檔案。學生自己的 `my_` 工具不能用 `--tools` 指定。
- VS Code 要先信任專案資料夾，才會讀 `.mcp.json`。
- `--tools` 只對 VS Code 預設的 Copilot harness 有效。已棄用的 Local harness 會出現全部工具。
- `--tools` 是為了方便和省額度，不是權限控制。

開發：

```powershell
cd vans-mcp
uv sync --group dev
uv run pytest
```
