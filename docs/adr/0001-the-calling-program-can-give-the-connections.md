# 呼叫的程式可以直接交付連線

狀態：已接受（VC-553）。

VCStage 的「我的工具」是這台電腦上的一個 MCP server。它每次啟動都有新的連接埠和驗證碼，驗證碼放在 `X-VCStage-Code`，不是 `Authorization`。現在的 `get_vans_mcp_tools()` 只用一份全域的 Portal 設定，而且每個 server 都一定要有 `Authorization`。所以我們讓呼叫的程式直接把連線交給這個套件。

## 決定

- **直接交付的連線不經過 Portal 設定。** 它不讀 `peas-mcp.json`，不展開環境變數，也不寫檔案。金鑰只來自呼叫的程式，所以不會用到環境變數 `VCR_API_KEY`。每次呼叫都用自己的連線，所以同一個程式可以用不同的金鑰和 server。
- **header 由呼叫的程式決定。** 這時不要求 `Authorization`。Portal 設定的檢查不變。
- **一個 server 連不上，不影響其他 server。** 呼叫的程式會知道是哪一個連不上。
- **載入時的錯誤訊息和這個套件的連線記錄不寫出 header 的值。** 之後呼叫工具時，server 自己寫的錯誤或結果會照原樣交給呼叫的程式，由它去掉 header 的值。
- **現在的 `get_vans_mcp_tools()` 不變。**

## 考慮過的做法

- **把驗證碼寫進 `peas-mcp.json`。** 不採用：那個檔案在專案根，可能進 git，而且驗證碼每次啟動都會換。
- **讓 VCStage 的工具連接埠也接受 `Authorization`。** 不採用：VansPod 已經使用 `X-VCStage-Code`，兩種寫法只會多一條要檢查的路。
