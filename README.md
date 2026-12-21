# rom-zh-playbook — 用 AI 代理做復古遊戲中文化的作業手冊

讓本機小模型（或任何 AI 代理、或人）照固定流程，把復古遊戲 ROM 的對話做成中文補丁，並由較強的模型審查。
這個 repo 公開的是**方法**：流程、完成條件、工具介面規格、範本、踩坑紀錄。**大部分工具要你自己寫**（照 `docs/02-tool-spec.md` 的規格），只附兩個最基本的：補丁工具與字形檢視器。

## 適合誰
- 想用本機模型（例：Qwen 系列 35B 級）做 ROM 中文化、但模型容易打轉的人。
- 想讓小模型負責大量試跑、由高階模型（Claude、Gemini…）只做審查，省 token 的人。

## 內容
| 路徑 | 內容 |
|---|---|
| `skills/game-zh/SKILL.md` | 技能入口（Agent Skills 格式；Antigravity、Claude Code 等可直接用，Strata 等可手動建立） |
| `docs/01-workflow.md` | 新遊戲到第一句中文：五步、每步完成條件 |
| `docs/02-tool-spec.md` | **工具介面規格**：你的工具要符合這些，流程才接得上 |
| `docs/03-review-rules.md` | 審查者規則（高階模型怎麼審查小模型的階段回報） |
| `docs/04-work-modes.md` | 只有本機模型／本機＋高階模型／自動送審／沒有 AI 時怎麼做 |
| `docs/05-pitfalls.md` | 實際踩過的坑（方法層） |
| `docs/templates/` | 遊戲卡片、階段回報單、求援單範本 |
| `acceptance/` | 驗收題：檢查你自己寫的工具是否符合規格 |
| `tools/mkpatch.py` | IPS／BPS 產生（自動套回驗證）、套用 IPS／UPS／BPS、SNES 標頭檢查碼 |
| `tools/tileview.py` | 把資料畫成字形／圖塊圖（1bpp、左右半 1bpp、2bpp、4bpp），找字型用 |

兩個工具只用 Python 3 標準函式庫。

## 核心想法
1. **進度只存在檔案裡**（遊戲卡片），不靠對話記憶；小模型的上下文被總結也不會遺失。
2. **對錯由規則式檢查判斷**：每個檢查只印「通過／不通過＋下一步」，小模型不用推理就知道怎麼走。
3. **卡住就停、寫求援單或送審**：同一小目標 3 次沒進展就停，不要硬猜。
4. **審查者不信回報**：自己重跑檢查，找根本原因，把工具與流程修好，再寫下一步指令。

## 法律
本手冊不含任何 ROM、遊戲文字、字型或截圖。只對你自己合法擁有的遊戲操作；發佈補丁時只發佈補丁檔，不發佈 ROM。

## 授權
- 文件（README、`docs/`、`skills/`、`acceptance/README.md`）：CC BY 4.0，見 `LICENSE-docs.md`。轉用請標示出處。
- 程式（`tools/`、`acceptance/*.py`）：MIT，見 `LICENSE`。
