# peas-agent-mcp

PEAS Agent 的 Vans MCP Portal 客戶端：讀取專案根的 `peas-mcp.json`，把遠端 Portal 工具包成 LangChain tools。

## 安裝

```powershell
uv add git+https://github.com/mz038197/peas-agent-mcp.git --tag v0.1.0
```

## 學生專案快速開始

```powershell
uv run peas-mcp-init
# 編輯 peas-mcp.json：確認 url / type / headers
$env:VCR_API_KEY = "vcr_sk_...."   # 與 Portal / Router 同一把 key
```

`peas-mcp-init` 產生的設定（對齊 Cursor／VS Code MCP 風格）：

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

## Google Calendar / Gmail

先讓 Agent 呼叫 `google_get_connect_url`，在瀏覽器打開回傳的 `connect_url` 完成授權，再使用 `calendar_*` / `gmail_*`。

`gmail_send_email`、`gmail_trash_message` 需 `confirm=true`。

## 本機對老師 server

把 `peas-mcp.json` 的 `url` 改成 `http://127.0.0.1:8080/mcp/`，並設定對應的 `VCR_API_KEY`。

## 開發

```powershell
cd peas-agent-mcp
uv sync --group dev
uv run pytest
```
