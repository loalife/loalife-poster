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
