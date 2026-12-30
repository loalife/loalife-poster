# LOALIFE ビルド・テスト・デプロイ手順

2026-12-30 監査対応で整備。方針：機能は減らさず摩擦を減らす。

## ビルド

```sh
npm run build        # = python3 build-src/build.py
```

- `build.py` が esbuild（`build-src/node_modules/.bin/esbuild`）を実行し、
  `build-src/app.bundle.js` を作って `index.html` にインライン注入する。
- esbuild が失敗したら止まる。古いバンドルを黙って出荷しない。
- `LOALIFE_SKIP_ESBUILD=1 python3 build-src/build.py` で esbuild を省略できるが、
  バンドルがソース（app.jsx / schema.js / firebase.js）より古ければ中止する。
- esbuild は `--charset=utf8`（日本語を `\uXXXX` にしない。約182KB軽い）。
- CSS は `index.html` の head 側にあり、ビルドでは保持される。
  CSS を直すときは `index.html` の head を直接編集する（bundle 側ではない）。

## テスト

```sh
npm test             # = node ../loalife-tests/run-all.js（50スイート、TZ=UTC、並列3）
npm run test:rules   # loalife-tests 側。Firestoreルールのエミュレータテスト含む
```

- テスト実体は `~/workspace/loalife-tests/`（test1, test4〜test52 の50ファイル）。
  各スイートはビルド済み `index.html` を jsdom で読み込む。
  **テスト前に必ず `npm run build` すること**（古い index.html を検証してしまう）。
- ルールテストは Firebase エミュレータが必要。`firestore.rules` を変更したら必ず回す。

## デプロイ

- 本番：https://loalife-poster.vercel.app/（Vercel、GitHub連携）
- 手順：変更をコミットして GitHub（github.com/loalife/loalife-poster）に push／アップロード
  → Vercel が自動デプロイ。デプロイ前に `npm run build` と `npm test` を通すこと。
- Service Worker は HTML network-first なので、デプロイ後の更新は次回アクセスで反映される。
  静的資産（アイコン等）を差し替えたら `sw.js` の `CACHE` 名（現在 `loalife-v6`）を上げる。

## ネイティブ版

- 本線は **Capacitor**（`capacitor.config.json`、`scripts/assemble-www.js` が
  ビルド済み `index.html` を `www/` に同梱する）。手順は `CAPACITOR-SETUP.md`。
- `loalife-app/`（Expo）は使わない雛形。削除して構わない（CAPACITOR-SETUP.md にも明記）。

## app.jsx 分割計画（2026-12-30に1を実施）

`build-src/app.jsx` は約12,400行の単一ファイル。壊すリスクが高いため一括分割はせず、
触るついでに少しずつ切り出す。優先順位：

1. ✅ `MESSAGES` 辞書 → `build-src/messages.js`（2026-12-30実施。app.jsxは約12,489行→約12,087行）
   （将来の言語別遅延読み込みの前提にもなる）
2. 純粋関数群（日付・距離・整形など冒頭のユーティリティ）→ `build-src/util.js`
3. 大きな定数表（犬種リスト、詩、毒物リスト等）→ `build-src/data.js`
4. 独立コンポーネント（CountUp, Confetti, DailyPoemCard 等）→ `build-src/components/`
5. 最後に App 本体（状態管理が絡むため最も慎重に）

各ステップで `npm run build && npm test` を通してから次へ進むこと。

## プッシュ通知の現状と必要な構成（2026-12-31確認）

現状できること：
- アプリを開いている間のローカル通知（`Notification` API、許可制）。設定の「毎日／通知」に
  正直な説明文（`notif.honest`）と、予定をスマホのカレンダーに出すワンタップ導線がある。
- Service Worker（`sw.js`）はキャッシュ専用で、`push` イベントハンドラはない。

できないこと：アプリを閉じている間の確実な配信（お薬・病院予定の時刻通知）。
理由は、静的構成（Vercel静的配信＋端末内保存）には「時刻に合わせて送る側」がいないため。

実装に必要なもの：
1. VAPID鍵ペアの生成と、公開鍵のクライアント配布・秘密鍵のサーバー保管（環境変数）。
2. 購読情報（endpoint・鍵）を保存するサーバー側ストア（Firestore等）と、
   `pushManager.subscribe` の購読登録・解除UI。
3. 送信ジョブ：予定時刻に合わせて Web Push を送るスケジューラ
   （Vercel Cron＋API Route、または Firebase Cloud Functions＋FCM）。
   端末内だけにある予定をサーバーが知る必要があるため、予定データの同期設計も要る。
4. `sw.js` への `push`／`notificationclick` ハンドラ追加と、CACHE名の更新。
5. iOSはホーム画面追加済みPWA（16.4+）でのみ Web Push 可。未追加ユーザーには届かない前提の案内が要る。

代替として当面はカレンダー連携（.ics出力・購読）を維持する。ネイティブ版（Capacitor）では
APNs/FCM のプッシュが使えるが、証明書・Firebaseプロジェクト設定が別途必要。

## Stripe・問い合わせ先：Kaoが用意するもの（2026-12-31確認）

コード側の差し込み口は用意済み。接続はまだしていない（販売前表示のまま）。

- 問い合わせ先：`build-src/app.jsx` 冒頭の `const CONTACT_EMAIL = "";` に
  メールアドレスを1行入れるだけ。入れると規約・設定内に mailto リンクが表示される。
  用意するもの：公開してよい問い合わせ用メールアドレス（個人用とは別推奨）。
- Stripe：`const PLAN = { connected:false, monthlyJpy:300, yearlyJpy:3000, trialDays:7 };`
  の `connected` が接続スイッチ。用意するもの：
  1. Stripeアカウント（本人確認・振込先口座の登録を含む）
  2. 商品と価格の作成：月額300円／年額3,000円（税込表記に合わせる）、7日間無料トライアル設定
  3. Price ID（月額・年額の2つ）と、公開可能キー／シークレットキー
     （シークレットキーはコードに書かず、Vercelの環境変数に置く）
  4. チェックアウト導線と Webhook（支払い成功・解約・失敗の受け取り）用の
     サーバー側エンドポイント（Vercel API Route等）。静的配信だけでは完結しない
  5. 特定商取引法に基づく表記（販売者名・所在地・連絡先等）と、利用規約・
     プライバシーポリシーの確定版。問い合わせ先メールもここで公開する
  6. 課金状態の保存先（Firestore等）と、無料／有料の機能境界の最終決定

上記が揃ったら、Price IDと鍵（環境変数経由）を渡してもらい、`connected:true` 化と
チェックアウト接続を実装する。それまではボタン無効＋「まだ販売前です」表示を維持する。
