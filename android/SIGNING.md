# 固定署名によるデバッグAPKの更新

今後の配布は同じPKCS12秘密鍵で署名します。`applicationId` は `dev.zard.home` のままです。旧デバッグ鍵との互換性は引き継ぎません。旧アプリからの移行時だけ、元のホームアプリへ戻し、Zard OSの端末管理者権限を解除してからアンインストールし、新しい固定署名APKをインストールしてください。以後は鍵を変えず、より大きなversionCodeのAPKで上書き更新します。

## 1. 手元のPCで一度だけ鍵を作成

JDK 17以上（`keytool`）とPython 3を用意してください。Android StudioのJDKを使う場合はその場所を `JAVA_HOME` に設定します。

Windows PowerShellで、リポジトリ直下から実行します。

```powershell
py android/tools/signing.py create-key --directory "$env:USERPROFILE\ZardSigning\v1"
```

macOS/Linuxの場合：

```sh
python3 android/tools/signing.py create-key --directory "$HOME/ZardSigning/v1"
```

- 作成先は**リポジトリ外の新しいディレクトリ**が必須です。既存の鍵は上書きしません。
- パスワードは画面に表示されない入力欄で2回入力します。16文字以上の強い固有の値をパスワード管理ソフトに保存してください。スクリプトはパスワードをファイルやログへ保存しません。
- 暗号化PKCS12 `zard-dev.p12`、Secrets登録用の `keystore.base64`、公開情報の `certificate-sha256.txt` が作成されます。aliasは `zard-dev`、ストアと鍵のパスワードは共通です。
- キーはRSA 3072bit、証明書有効期間10000日。作成処理はオフラインで、外部へ送信しません。
- `.p12` とパスワードを、紛失しないよう暗号化バックアップ／パスワード管理ソフトで保管します。`keystore.base64` も秘密情報です。チャット、Git、Issue、PR、Artifactには貼り付けないでください。
- Unixではディレクトリ0700／鍵0600で作成します。Windowsでは自分だけがアクセスできるユーザーフォルダとディスク暗号化を使い、共有・同期フォルダを避けてください。

鍵を再作成すると証明書が変わり、既存APKへの更新に使えなくなります。作成コマンドを毎回実行しないでください。

## 2. GitHubへ登録（ユーザー操作）

`13Leooo/zard-os` → **Settings → Secrets and variables → Actions** を開きます。

**Secrets → New repository secret** で2件を登録します。

| 名前 | 値 |
| --- | --- |
| `ZARD_KEYSTORE_BASE64` | 手元の `keystore.base64` の中身。余計な改行を加えない |
| `ZARD_KEYSTORE_PASSWORD` | 作成時のパスワード |

**Variables → New repository variable** で1件を登録します（公開証明書の指紋であり、秘密ではありません）。

| 名前 | 値 |
| --- | --- |
| `ZARD_SIGNER_SHA256` | `certificate-sha256.txt` の64桁の値 |

値はGitHubの設定画面へ直接入力し、ターミナルやチャットへ表示しないでください。登録後も元の `.p12` とパスワードは手元で安全に保管します。GitHub Secretsは通常のバックアップから鍵を取り出す代わりにはなりません。

## 3. Actions実行とAPK取得

このワークフローはv1.1ブランチだけにあります。GitHubの「Run workflow」ボタンはデフォルトブランチにワークフローがないと表示されないため、mainを変更せず **pushで起動** します。今回の設定では、対象ブランチの空コミットも起動対象です。

変更がステージされておらず、作業ツリーにも変更がないことを確認して、次を実行します（秘密鍵の再作成・Secretsの再登録は不要）。

```sh
git switch feature/zard-os-v1.1-android
git pull --ff-only origin feature/zard-os-v1.1-android
git commit --allow-empty -m "ci: request fixed-signature APK"
git push origin feature/zard-os-v1.1-android
```

1. **Actions → Android debug APK** で、対象ブランチ・pushしたコミットの新しい実行を開きます。PR由来の実行も併記される場合は、pushの実行を選択します。
2. 成功した実行の **Artifacts → zard-os-v1.1-debug** をダウンロード。
3. ZIP内の `app-debug.apk` が固定署名APK、`signing-report.json` は公開証明書SHA-256・applicationId・versionCode・APKハッシュ・コミット・実行IDの検証記録です。秘密鍵は含みません。

鍵と期待する指紋はSDKインストール前に照合します。Gradle側も署名ファイル・パスワード・指紋・versionCodeを検証し、自動生成のデバッグ鍵へフォールバックしません。APK完成後に署名検証とID・versionCodeの確認が通った場合だけアップロードします。欠落・不一致の場合は失敗が正常であり、Secrets未登録のPR（forkを含む）から配布APKは作成しません。`pull_request_target` は使用しません。

鍵は `$RUNNER_TEMP/zard-signing` にのみ復元し、終了時に削除します。パスワードは該当ステップの環境変数から読み、コマンドラインの値・ログ・Gradle設定ファイルへ書きません。設定キャッシュは有効化しないでください。

## 4. versionCodeと異なる実行間の検証

Actionsでは **`1000 + github.run_number`** を使います。同じワークフローの新規実行ごとに増え、旧APKの1を上回ります。**Re-run jobsは同じ番号**なので、新しい番号が必要なら上記の**空コミットをpush**して新規実行します。ワークフローの作り直し・フォーク等でカウンタが変わる場合は、配布済み最大値より大きくなるよう基準値を調整してから配布してください。

1. 初回の成功後、もう一度上記の空コミットをpushして別の実行を作ります。
2. 両方のArtifactを別フォルダに展開し、`signing-report.json` の `runId` が異なること、`certificateSha256` が登録した指紋と一致すること、2回目の `versionCode` が大きいことを確認します。
3. APK実物同士の検証も可能です。`ZARD_SIGNER_SHA256` に公開指紋、`ANDROID_HOME` にSDKパスを設定して実行します。

```sh
python3 android/tools/signing.py compare-apks --first run1/app-debug.apk --second run2/app-debug.apk
```

Windowsでは `python3` を `py` に置き換えます。build-tools 35.0.0のapksignerで両APKの署名を実際に検証し、ID・証明書一致とversionCode増加を確認します。APKファイルのSHA-256自体は内容が変われば異なります。比較対象は**署名証明書のSHA-256**です。

## ローカルビルド

ローカルで配布用APKを作る場合も、同じ固定鍵と指紋が必要です。次の環境変数を設定して既存のGradleコマンドを実行します。パスワードはパスワード管理ソフト等から安全に環境へ供給し、シェル履歴へ直接書かないでください。

| 環境変数 | 内容 |
| --- | --- |
| `ZARD_KEYSTORE_PATH` | 手元の `zard-dev.p12` の絶対パス |
| `ZARD_KEYSTORE_PASSWORD` | キーストアのパスワード |
| `ZARD_SIGNER_SHA256` | 固定した公開証明書指紋 |
| `ZARD_VERSION_CODE` | 2～2100000000の整数。更新する端末の現在値より大きくする |

```sh
cd android
./gradlew --no-daemon assembleDebug lintDebug
```

Actionsとローカルを混用する場合、versionCodeの大小に注意してください。配布はActionsに統一する運用を推奨します。通常のIDE同期用既定値2は配布に使用できず、配布ビルドは明示的な値がなければ失敗します。

## 実装テスト

```sh
python3 android/tests/test_signing.py
```

一時ディレクトリに検証用鍵を作り、欠落・指紋不一致の拒否、別々の復元先での証明書一致、既存鍵を上書きしないことを確認して削除します。検証用の鍵とAPKは配布しません。ローカルでの独立ビルド成功と、GitHub上で実際に別実行した検証は区別して報告します。
