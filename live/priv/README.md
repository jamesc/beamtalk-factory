# The scripts for the browser

| File | From | Licence |
|---|---|---|
| `phoenix-1.8.19.min.js` | npm package `phoenix` 1.8.19, `priv/static/phoenix.min.js` | MIT, `phoenix.LICENSE.md` |
| `phoenix_live_view-1.2.18.min.js` | npm package `phoenix_live_view` 1.2.18, `priv/static/phoenix_live_view.min.js` | MIT, `phoenix_live_view.LICENSE.md` |
| `again-1.js` | this repository: loads a page again only once the server answers | Apache-2.0 |
| `start-7.js` | this repository | Apache-2.0 |

The first two are unchanged. `SHA256SUMS` has their checksums, as has `LiveAssets`, which sends no other file.

**To take a newer version**, get the two files and licences with `npm pack <name>@<version>`, put the version into the file names, change `names`, `sums` and `clientVersion` in `src/live_assets.bt` and `SHA256SUMS`, and run `just check-live`: the messages between client and server are internal to Phoenix, so any version can change them.
