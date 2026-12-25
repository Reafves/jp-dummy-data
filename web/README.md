# ブラウザー版

`src/jpsynth` を Pyodide（ブラウザーで動く Python）で動かす画面です。サーバーは要りません。

| ファイル | 役割 |
|---|---|
| `index.html` / `style.css` | 画面。日本語の文は `index.html` に書く |
| `app.js` | 入力の確認と表示。英語の文もここ |
| `worker.js` | Pyodide を jsDelivr から読み込み、画面とは別に動かす。版を上げるときは `PYODIDE` を直す |
| `bridge.py` | 画面と `jpsynth` のつなぎ |

手元で確かめるときは、リポジトリのフォルダーで `python scripts/build_web.py --serve` を実行し、http://localhost:8000 を開きます。
`main` に入ると、`.github/workflows/pages.yml` が GitHub Pages に公開します。
