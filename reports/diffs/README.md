# 差分ファイル一覧

このディレクトリには、mainブランチと比較したmain-fujitsu-graphブランチの完全な差分ファイルが含まれています。

## 📋 グラフ表示機能の主要な差分ファイル

### バックエンド - コア実装

| # | ファイル名 | サイズ | 説明 |
|---|-----------|--------|------|
| 01 | [`01_foundry_agent.py.diff`](./01_foundry_agent.py.diff) | 14KB | Code Interpreterファイル抽出・Base64エンコード処理（約260行追加） |
| 02 | [`02_messages.py.diff`](./02_messages.py.diff) | 1.4KB | メッセージモデルに`attachments`フィールド追加 |
| 03 | [`03_messages_kernel.py.diff`](./03_messages_kernel.py.diff) | 1.1KB | Semantic Kernelメッセージに`attachments`追加 |
| 04 | [`04_response_handlers.py.diff`](./04_response_handlers.py.diff) | 8.3KB | エージェントレジストリと添付ファイル抽出ロジック（約90行追加） |

### フロントエンド - UI実装

| # | ファイル名 | サイズ | 説明 |
|---|-----------|--------|------|
| 05 | [`05_AttachmentViewer.tsx.diff`](./05_AttachmentViewer.tsx.diff) | 4.8KB | 添付ファイル表示コンポーネント（新規、105行） |
| 06 | [`06_AttachmentViewer.css.diff`](./06_AttachmentViewer.css.diff) | 3.8KB | AttachmentViewerスタイル定義（新規、189行） |
| 07 | [`07_agentMessage.tsx.diff`](./07_agentMessage.tsx.diff) | 1.1KB | TypeScript型定義に`Attachment`インターフェース追加 |
| 08 | [`08_StreamingAgentMessage.tsx.diff`](./08_StreamingAgentMessage.tsx.diff) | 1.4KB | AttachmentViewerコンポーネント統合 |

## 📦 その他の関連ファイル

### バックエンド - サポート機能

| # | ファイル名 | サイズ | 説明 |
|---|-----------|--------|------|
| 09 | [`09_app_kernel.py.diff`](./09_app_kernel.py.diff) | 3.1KB | WebSocketメッセージング統合 |
| 10 | [`10_app_config.py.diff`](./10_app_config.py.diff) | 1.6KB | 設定管理の更新 |
| 11 | [`11_utils_kernel.py.diff`](./11_utils_kernel.py.diff) | 676B | ユーティリティ関数の更新 |
| 12 | [`12_router.py.diff`](./12_router.py.diff) | 3.1KB | APIルーティングの更新 |
| 13 | [`13_file_service.py.diff`](./13_file_service.py.diff) | 153B | ファイル管理サービス（新規） |
| 14 | [`14_team_service.py.diff`](./14_team_service.py.diff) | 820B | チームサービスの更新 |

### バックエンド - エージェント関連

| # | ファイル名 | サイズ | 説明 |
|---|-----------|--------|------|
| 15 | [`15_magentic_agent_factory.py.diff`](./15_magentic_agent_factory.py.diff) | 1.7KB | エージェントファクトリの更新 |
| 16 | [`16_proxy_agent.py.diff`](./16_proxy_agent.py.diff) | 7.4KB | プロキシエージェントの更新 |
| 17 | [`17_reasoning_agent.py.diff`](./17_reasoning_agent.py.diff) | 877B | Reasoningエージェントの更新 |
| 18 | [`18_reasoning_search.py.diff`](./18_reasoning_search.py.diff) | 1.1KB | Reasoning検索機能の更新 |

### バックエンド - オーケストレーション

| # | ファイル名 | サイズ | 説明 |
|---|-----------|--------|------|
| 19 | [`19_orchestration_manager.py.diff`](./19_orchestration_manager.py.diff) | 18KB | オーケストレーションマネージャー（エージェント登録機能） |
| 20 | [`20_human_approval_manager.py.diff`](./20_human_approval_manager.py.diff) | 1.3KB | ヒューマン承認マネージャーの更新 |

### フロントエンド - サービス・設定

| # | ファイル名 | サイズ | 説明 |
|---|-----------|--------|------|
| 21 | [`21_PlanDataService.tsx.diff`](./21_PlanDataService.tsx.diff) | 5.8KB | プランデータサービス（添付ファイル処理） |
| 22 | [`22_config.tsx.diff`](./22_config.tsx.diff) | 875B | API設定の更新 |
| 23 | [`23_vite.config.ts.diff`](./23_vite.config.ts.diff) | 753B | Vite設定の更新 |

## 📊 統計情報

- **総ファイル数**: 23ファイル
- **総サイズ**: 約140KB
- **主要な追加行数**: 約450行以上
- **新規作成**: 2ファイル（AttachmentViewer.tsx, AttachmentViewer.css）

## 🔍 差分の確認方法

### コマンドラインで確認

```bash
# 差分ファイルの内容を表示
cat 01_foundry_agent.py.diff

# ページャーで確認（カラー表示）
less -R 01_foundry_agent.py.diff

# 特定の変更を検索
grep "^+" 01_foundry_agent.py.diff | head -20
```

### Gitコマンドで確認

```bash
# 直接Gitで差分を確認
cd /workspaces/Multi-Agent-Custom-Automation-Engine-Solution-Accelerator-For-Fujitsu
git diff origin/main...HEAD -- src/backend/v3/magentic_agents/foundry_agent.py

# すべての差分をまとめて表示
git diff origin/main...HEAD
```

### VSCodeで確認

1. 差分ファイルを開く
2. 元のファイルと並べて表示（Split Editor）
3. Git差分ビューで視覚的に確認

### 差分の適用（参考）

```bash
# 差分ファイルからパッチを適用（通常は不要）
patch -p1 < 01_foundry_agent.py.diff
```

## 📝 差分形式について

すべての差分ファイルは **Unified Diff形式** で保存されています。

**形式の見方**:
- `---`: 変更前のファイル（mainブランチ）
- `+++`: 変更後のファイル（main-fujitsu-graphブランチ）
- `@@`: 行番号の範囲
- `-`: 削除された行（赤色）
- `+`: 追加された行（緑色）
- ` `: 変更なし（コンテキスト）

**例**:
```diff
@@ -10,6 +10,7 @@ import logging
 from typing import List
 
 # 既存のimport
+from new_module import new_function  # 追加された行
```

## 🔗 関連ドキュメント

- [メインレポート](../graph_display_feature_report.md) - グラフ表示機能の詳細レポート
- [実装ガイド](../../docs/graph_display_feature.md) - 機能の実装ガイド

---

**作成日**: 2025年11月4日  
**対象ブランチ**: main-fujitsu-graph  
**比較対象**: main
