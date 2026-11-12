# Zard OS v1.1 Android（初期実装）

KotlinのホームActivityに、Web Prototype v1.0からコピーしたUIをWebViewで表示します。コピー元は `b5ffa86`。`prototype-v1.0/` と `legacy/lizard-os/` は変更しません。

## APK取得・インストール

1. GitHubの **Actions → Android debug APK** を開き、`feature/zard-os-v1.1-android` の成功した実行を選びます。新しくビルドしたい場合は [空コミットのpushによる起動手順](SIGNING.md#3-actions実行とapk取得) を使います。デフォルトブランチにワークフローがない間は「Run workflow」ボタンは表示されません。
2. **Artifacts → zard-os-v1.1-debug** をダウンロードしてZIPを展開し、`app-debug.apk` をAndroidへ転送します。Privateリポジトリの成果物はGitHubへのログインが必要です。保存期間は14日です。
3. Android 8.0以上で、インストールに使うファイル管理アプリ等に必要な「不明なアプリのインストール」を許可してAPKを開きます。Android System WebViewは新しいバージョンを使用してください。
4. アプリを開いて表示確認後、Androidの **設定 → アプリ → デフォルトのアプリ → ホームアプリ → Zard OS** を選びます。表示名や場所は端末によって異なります。

最初は元のホームアプリを残してください。同じ設定画面から元のホームへ戻せます。Zard OS内の設定画面はAndroid本体の設定アプリの代わりではありません。

固定署名のデバッグAPKです。初回の鍵作成・GitHub Secrets登録・移行・異なるActions実行間の検証は [SIGNING.md](SIGNING.md) を参照してください。旧自動生成署名からの移行時だけ再インストールが必要で、その後は同じ鍵と増加したversionCodeで更新します。署名設定がなければ配布ビルドは失敗します。

## 実装範囲

- ホームボタンから起動できるHOME/DEFAULTのActivityと、通常起動用LAUNCHERエントリ。
- ローカルassetsのHTML/CSS/JS。Zard Flowの `style.css` は元とバイト単位で同一。Android用の追加CSSで半透明設定背景とアプリ一覧のみを補います。
- アプリ一覧はMAIN/LAUNCHERに一致する公開Activityのみ。自分自身と重複を除き、選んだActivityを起動します。起動入口のないサービスや全パッケージの一覧ではありません。`QUERY_ALL_PACKAGES` は要求しません。
- 音量±はAudioManagerのメディア音量。初期値も実際の端末値です。段階数は端末依存で、約10%相当の段階を上下します。0～最大に制限し、音量固定端末は変更しません。
- バッテリーはAndroidのBatteryManagerで取得できた値のみ表示し、不明なら `--%`。
- サイドのロックは **端末のロック**。未許可時は設定とボタンのラベルに利用不可を明記し、押してもロックせず理由を表示します。
- 設定の「端末ロック → 権限設定」は説明後にAndroid標準の端末管理者の確認画面を開きます。自動要求・自動有効化はしません。ポリシーはforce-lockのみです。許可後はDevicePolicyManager.lockNowを使用し、未許可・拒否・権限解除時は利用不可です。ロック後はPIN等が必要になる場合があります。
- アンインストール前にAndroid設定の **セキュリティ → 端末管理アプリ** 等からZard OSの管理者権限を解除してください。権限なしでもホームとアプリ一覧は使用できます。
- 電源OFF／再起動は説明表示のみ。電源メニューの「ロック画面へ戻る」はUIの画面遷移だけで、端末のロックとは別です。

## 権限・通信

通常権限はメディア音量に必要な `MODIFY_AUDIO_SETTINGS` のみ。`BIND_DEVICE_ADMIN` は端末管理receiverを保護する権限であり、アプリが自由に取得する権限ではありません。強制ロックの有効化には上記の本人操作が必要です。

`INTERNET`、ストレージ、位置情報、カメラ、マイク、通知、アクセシビリティサービス、全パッケージ照会等は要求しません。Dockに選んだActivityの識別子と順序だけをアプリ専用SharedPreferencesへ保存します。アプリ一覧全体・アイコン・音量・電池情報は保存せず、外部送信もしません。WebViewはWebViewAssetLoaderのローカルHTTPS originのみを読み込み、外部リクエスト・ナビゲーション・iframe・file/contentアクセスを遮断します。外部URLを開く機能はありません。

## ローカルビルド

JDK 17以上、Android SDK platform 35 / build-tools 35.0.0を用意します。Android Studioでも開けます。[固定署名用の環境変数](SIGNING.md#ローカルビルド)の設定も必要です。

```sh
cd android
# SDKが自動検出されない場合、ANDROID_HOMEを設定するか、未追跡のlocal.propertiesにsdk.dirを指定
./gradlew --no-daemon assembleDebug lintDebug
```

Windowsでは `gradlew.bat` を使用します。APKは `app/build/outputs/apk/debug/app-debug.apk`。Gradle 8.11.1の配布ZIPはwrapperのSHA-256で検証します。リリース署名鍵の設定はありません。

## 検証

```sh
# リポジトリルート。テスト用Python PlaywrightとChromiumが必要
python3 android/tests/test_web_bridge.py
```

これはWeb UIとブリッジ契約のテストで、ネイティブ呼び出しをテスト用に置き換えます。Android実機テストではありません。アプリ一覧・起動要求、ラベルの安全な表示、音量連携要求、ロック権限状態、電源操作がUIのみであること、Flowの元CSSとの一致を確認します。

実機ではHOMEの選択・復帰、インストール済みアプリ起動、ハードウェア/仮想ボタンの音量、権限拒否/許可/解除、端末ロック、画面回転・バックグラウンド復帰、WebViewの表示を確認してください。仕事用プロファイル・メーカー独自制限のある端末は初期対応範囲外です。Android ROM、システム設定制御、実電源OFF・再起動は実装していません。


## v1.2 PHASE 1 — Edge Dock

Dockはホーム左上のセーフエリア直下から下方向に並びます。ホーム下部の大きなショートカットは表示せず、Dock編集画面の「設定を開く」「全アプリ一覧を開く」から既存画面へアクセスできます。

ホーム左端の「＋」からDock専用の編集画面を開き、起動可能なアプリを追加します。登録直後から自動保存され、上下ボタンで並べ替え、削除ボタンで解除できます。ホーム上の丸い実アイコンをタップすると、既存の検証付き `launchApp` ブリッジで起動します。初期状態は空で、未登録アプリを自動追加しません。多数登録した場合はDock内を縦スクロールします。

選択したActivityの識別子と順序はAndroidのSharedPreferencesに保存します。プロセス終了・画面回転後も復元し、アンインストールされたアプリは表示から除外します。アプリデータ消去・Zard OSのアンインストールでは登録内容が失われます。保存失敗時はエラーを表示し、表示上だけ変更済みにしません。

アイコンはPackageManagerからPNG化し、小さな32pxの丸い表示と44pxのタップ領域を使用します。Androidが処理するシステムバー・カットアウト余白に加え、左端から10px以上内側に配置します。S22 Ultra相当の縦横WebViewサイズを検証対象とし、NEX 3等の実際の曲面での操作性は実機確認が必要です。Zard Flowの元CSSと右端の仮想サイドボタンは維持しています。

```sh
python3 android/tests/test_edge_dock.py
python3 android/tests/test_web_bridge.py
python3 -m unittest discover -s android/tests -p test_signing.py
```

Dockテストはブリッジをモックし、追加・削除・上下移動・空状態を含む再読み込み後の復元・起動要求・保存失敗・削除済みActivity・ラベルの安全な表示・縦横表示・多数登録時のスクロールを検証します。実際のSharedPreferencesやPackageManagerを動かすテストではありません。

実機レビュー項目：S22 Ultraで実アイコンとアプリ起動を確認し、追加・削除・順序変更後にアプリの強制終了と再起動、画面回転で登録内容が残ることを確認してください。アプリのアンインストール後のホーム復帰、長いDockのスクロール、画面端での誤タップ、Zard Flow、音量・ロック・電源UIも確認してください。NEX 3の曲面・カットアウトは将来の実機確認項目です。新しいドロワー・検索・設定拡張・OS機能は追加していません。
