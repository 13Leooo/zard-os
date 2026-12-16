# Zard OS

Androidをベースにした、カスタムホームアプリ／OS風UIの個人開発プロジェクトです。DJキャラクター「L-Nzard」の世界観を、スマートフォンのホーム画面として使える形にすることを目指しています。

## 構成

- `android/`：KotlinのホームActivityにWebView UIを表示するAndroid実装。アプリ一覧、音量、バッテリー表示、端末ロックなどを扱います。詳細は [android/README.md](android/README.md) を参照してください。
- `prototype-v1.0/`：HTML / CSS / JavaScriptによるWebプロトタイプ。
- `legacy/`：旧バージョンの実装。

## 使用技術

Kotlin / Android / WebView / HTML / CSS / JavaScript / GitHub Actions

## 工夫した点

- `INTERNET`や位置情報、カメラ、マイクなどの不要な権限を要求しない設計
- WebViewはローカルassetsのみを読み込み、外部リクエストやナビゲーションを遮断
- 固定署名によるデバッグAPKの更新に対応し、署名鍵はリポジトリに含めずGitHub Secretsで管理
- GitHub ActionsでAPKをビルドし、成果物として取得できるようにした

セットアップとAPKの取得方法は [android/README.md](android/README.md)、署名の手順は [android/SIGNING.md](android/SIGNING.md) を参照してください。
