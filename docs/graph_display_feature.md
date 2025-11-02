# Code Interpreterグラフ表示機能

このドキュメントでは、Azure AI FoundryのCode Interpreterが生成したグラフや画像をフロントエンドで表示する機能について説明します。

## 概要

Code Interpreterを使用してPythonコードでグラフを作成すると、生成された画像ファイルがBase64エンコードされてフロントエンドに送信され、ユーザーに表示されます。

## アーキテクチャ

### バックエンド

#### 1. FoundryAgent (`src/backend/v3/magentic_agents/foundry_agent.py`)

**新規追加メソッド:**

- `extract_generated_files_from_message(thread_id, message_id)` - Code Interpreterが生成したファイルをメッセージから抽出してBase64エンコード
- `download_generated_file_to_disk(file_id, output_dir)` - オプション: ファイルをディスクに保存

**処理フロー:**
1. メッセージのコンテンツをチェック
2. `image_file`属性または`text.annotations`からファイル参照を抽出
3. Azure AI ClientのAPIを使用してファイルコンテンツを取得
4. Base64エンコードして返す

#### 2. メッセージモデル

**更新されたファイル:**
- `src/backend/v3/models/messages.py`
- `src/backend/common/models/messages_kernel.py`

**追加フィールド:**
```python
attachments: Optional[List[Dict[str, Any]]] = None
```

各添付ファイルの構造:
```python
{
    "file_id": "file-xyz123",
    "content_base64": "iVBORw0KGgoAAAANS...",
    "filename": "generated_image_0.png",
    "content_type": "image/png"
}
```

### フロントエンド

#### 1. モデル定義 (`src/frontend/src/models/agentMessage.tsx`)

**新しいインターフェース:**

```typescript
export interface Attachment {
    file_id: string;
    content_base64: string;
    filename: string;
    content_type: string;
}
```

**更新されたインターフェース:**
- `AgentMessage`
- `AgentMessageData`
- `AgentMessageResponse`

すべてに`attachments?: Attachment[]`フィールドを追加

#### 2. AttachmentViewerコンポーネント

**場所:** `src/frontend/src/components/AttachmentViewer.tsx`

**機能:**
- 画像のプレビュー表示
- ダウンロード機能
- レスポンシブデザイン
- ダークモード対応

**使用例:**
```tsx
{msg.attachments && msg.attachments.length > 0 && (
    <AttachmentViewer attachments={msg.attachments} />
)}
```

#### 3. StreamingAgentMessage統合

**場所:** `src/frontend/src/components/content/streaming/StreamingAgentMessage.tsx`

メッセージ表示の下に添付ファイルビューアーを追加

## 使用方法

### Code Interpreterでグラフを生成

エージェント設定で`coding_tools: true`を設定:

```json
{
    "name": "DataAnalystAgent",
    "coding_tools": true,
    "description": "データ分析とグラフ作成を行うエージェント"
}
```

### Pythonコード例

```python
import matplotlib.pyplot as plt
import numpy as np

# データを作成
x = np.linspace(0, 10, 100)
y = np.sin(x)

# グラフを作成
plt.figure(figsize=(10, 6))
plt.plot(x, y)
plt.title('Sine Wave')
plt.xlabel('X')
plt.ylabel('Y')
plt.grid(True)

# 画像を保存 (サンドボックス内)
plt.savefig('/mnt/data/sine_wave.png')
plt.show()
```

### ユーザーインタラクション

1. ユーザーが「売上データのグラフを作成してください」とリクエスト
2. Code Interpreterエージェントがグラフを生成
3. 生成された画像が自動的にメッセージに添付される
4. フロントエンドで画像がインラインプレビューされる
5. ユーザーはダウンロードボタンで画像を保存可能

## ファイルの保存場所

### サンドボックス環境
- Code Interpreterは隔離されたサンドボックス環境で実行されます
- `/mnt/data/`ディレクトリに保存されたファイルは一時的なものです
- コンテナは20分のアイドルタイムアウト、最大1時間で期限切れになります

### ファイル取得方法
1. **Base64エンコード (推奨)** - フロントエンドで直接表示
2. **ディスク保存 (オプション)** - バックエンドサーバーにファイルを保存

## 制限事項

### Azure AI Foundryの制限
- 同時実行されるCode Interpreterセッションは別途課金されます
- ファイルサイズの上限があります
- サポートされているファイル形式: PNG, JPEG, CSV, JSON等

### 現在の実装の制限
- 画像ファイルのみサポート (PNG, JPEG)
- 他のファイルタイプはダウンロードのみ可能
- 大きなファイルはBase64エンコードによりサイズが増加

## トラブルシューティング

### グラフが表示されない場合

1. **エージェント設定を確認**
   - `coding_tools: true`が設定されているか
   - FoundryAgentを使用しているか（ReasoningAgentはCode Interpreterをサポートしていません）

2. **ログを確認**
   ```python
   # バックエンドログ
   logging.info(f"Extracted {len(attachments)} attachments")
   ```

3. **ブラウザの開発者ツールを確認**
   - Console タブでJavaScriptエラーを確認
   - Network タブでWebSocket接続を確認

### よくあるエラー

**エラー:** `ReasoningAgentTemplate cannot use coding tools`
**解決策:** Reasoningモデル（o3, o4-mini）ではなく、FoundryAgentを使用してください

**エラー:** `Failed to get content for file`
**解決策:** ファイルIDが正しいか、コンテナが期限切れになっていないか確認

## 今後の拡張

- [ ] PDFファイルのサポート
- [ ] CSVファイルのインラインプレビュー
- [ ] 複数画像のギャラリー表示
- [ ] 画像編集機能（クロップ、回転）
- [ ] ファイルサイズの最適化

## 参考資料

- [Azure AI Foundry Code Interpreter ドキュメント](https://learn.microsoft.com/azure/ai-foundry/agents/how-to/tools/code-interpreter)
- [Azure AI Agents SDK](https://learn.microsoft.com/azure/ai-foundry/agents/)
- [React Base64 Image Display](https://developer.mozilla.org/en-US/docs/Web/API/FileReader/readAsDataURL)
