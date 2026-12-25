# peas-agent-mcp

PEAS Agent 決定要使用哪一份 Vans MCP Portal 設定時的詞彙。

## Language

**Portal 設定**:
學生專案根目錄的 `peas-mcp.json`。它列出要使用的 MCP server。相對預設 Portal 設定，有這個檔就整份採用，不合併。
_Avoid_: 連線設定, MCP config

**預設 Portal 設定**:
沒有 `peas-mcp.json` 這個檔案時，在記憶體裡使用的 Portal 設定。內容固定為一個名為 vans-mcp 的 server，指向公開的 Vans Portal，並以環境變數 `VCR_API_KEY` 授權。不會寫入磁碟。
_Avoid_: 預設連線

**專案根**:
學生專案目錄。`peas-mcp.json` 只在這個目錄認得，父目錄的同名檔不算這份 Portal 設定。

**直接交付的連線**:
呼叫的程式直接交給這個套件的 MCP server 位址和 header。它只用在那一次呼叫和那次拿到的工具，不讀 Portal 設定，也不寫入磁碟。
_Avoid_: Portal 設定, 預設 Portal 設定
